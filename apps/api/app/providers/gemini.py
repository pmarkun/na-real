from __future__ import annotations

import asyncio
import json
from typing import Any

import httpx

from app.config import Settings
from app.schemas import (
    CitationRepairBatch,
    CitationRepairRequest,
    ExtractionBatch,
    ExtractionRequest,
    ExtractionResult,
    TopicAlignmentBatch,
    TopicAlignmentRequest,
    TopicCatalog,
    TopicCatalogRequest,
)
from app.taxonomy import AREAS

PROMPT_VERSION = "2026-08-15.v9-single-action"


def response_schema() -> dict[str, object]:
    string_array = {"type": "array", "items": {"type": "string"}}
    single_action_array = {
        "type": "array",
        "items": {"type": "string"},
        "minItems": 1,
        "maxItems": 1,
    }
    return {
        "type": "object",
        "properties": {
            "commitments": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "area": {"type": "string", "enum": [a["slug"] for a in AREAS]},
                        "suggested_topic": {"type": "string"},
                        "topic_label": {"type": "string"},
                        "plain_language": {"type": "string"},
                        "faithful_summary": {"type": "string"},
                        "source_excerpt": {"type": "string"},
                        "source_page_start": {"type": "integer"},
                        "source_page_end": {"type": "integer"},
                        "specificity": {
                            "type": "string",
                            "enum": ["detailed", "general_mention", "principle"],
                        },
                        "temporal_basis": {
                            "type": "string",
                            "enum": ["future", "ongoing", "past_only", "unclear"],
                        },
                        "temporal_signal": {"type": "string"},
                        "explicit_actions": single_action_array,
                        "explicit_targets": string_array,
                        "explicit_deadlines": string_array,
                        "explicit_costs": string_array,
                        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                    },
                    "required": [
                        "area",
                        "suggested_topic",
                        "topic_label",
                        "plain_language",
                        "faithful_summary",
                        "source_excerpt",
                        "source_page_start",
                        "source_page_end",
                        "specificity",
                        "temporal_basis",
                        "temporal_signal",
                        "explicit_actions",
                        "explicit_targets",
                        "explicit_deadlines",
                        "explicit_costs",
                        "confidence",
                    ],
                },
            }
        },
        "required": ["commitments"],
    }


def build_prompt(request: ExtractionRequest) -> str:
    area_lines = "\n".join(f"- {a['slug']}: {a['label']}" for a in AREAS)
    return f"""Você é um extrator editorial neutro de planos de governo brasileiros.

Analise as páginas focais {request.focal_page_start} a {request.focal_page_end}
do plano oficial de {request.candidate_name}. As páginas vizinhas, quando incluídas,
servem apenas como contexto. Extraia somente compromissos cujo trecho de sustentação
começa em uma página focal.

Retorne TODOS os compromissos concretos e objetivos encontrados nas páginas focais.
Uma página pode conter zero, um ou muitos compromissos. Não limite itens por página,
área ou plano e não escolha apenas os mais representativos.

Áreas permitidas:
{area_lines}

Regras inegociáveis:
1. Não opine, não avalie viabilidade e não compare com outras candidaturas.
2. Não invente metas, prazos, custos, beneficiários ou mecanismos.
3. "plain_language" deve explicar somente a ação atômica deste item em português claro,
em uma frase, preservando agente, ação, objeto, condição, intensidade e prazo.
Não repita ações irmãs que estejam no mesmo trecho-fonte.
4. "faithful_summary" deve ser uma paráfrase curta e fiel somente desta ação atômica.
5. "source_excerpt" deve ser copiado literalmente do texto fornecido,
sem reticências adicionadas, ter no máximo duas frases ou 600 caracteres
e ficar nas páginas indicadas.
6. Use o número exibido em [PÁGINA N].
7. Use slug snake_case curto em "suggested_topic" e um rótulo humano em "topic_label".
8. Classifique "specificity" com rigor. Use "detailed" somente quando houver uma ação
operacional identificável e um objeto concreto, como instrumento, programa nomeado, regra,
serviço, obra, público beneficiário, meta, prazo, orçamento ou mecanismo de execução.
Use "general_mention" para direções amplas sem mecanismo (por exemplo: fortalecer a economia,
reafirmar a soberania, melhorar serviços ou reduzir desigualdades sem dizer como) e
"principle" para valores, diagnósticos e declarações de princípio. Inclua as formulações
encontradas para que a classificação seja auditável; somente "detailed" será publicada.
São "detailed", por exemplo: regular uma plataforma ou setor; criar, manter ou ampliar um
programa, serviço, conselho, fundo ou infraestrutura; investir em um objeto identificado;
alterar imposto, regra ou orçamento; executar obra; atender um público definido. Não exija
número, custo ou prazo quando a ação e o objeto já forem concretos e verificáveis.
Classifique "temporal_basis" como "future" quando o plano promete uma ação futura,
"ongoing" apenas quando promete explicitamente manter, continuar ou ampliar uma ação,
"past_only" quando o trecho apenas relata algo já realizado e "unclear" quando não for
possível distinguir. Retorne somente itens "future" ou "ongoing". Uma realização passada
usada como contexto não vira compromisso por si só, mesmo que seja concreta ou verificável.
"temporal_signal" deve copiar literalmente o menor fragmento do "source_excerpt" que
demonstra promessa futura (por exemplo, "será criado") ou continuidade explicitamente
prometida (por exemplo, "terá continuidade", "continuará", "será ampliado"). Expressões
como "vem fazendo", "está em execução" ou "foi criado" não prometem continuidade sozinhas.
9. Listas explícitas só podem repetir informação presente no trecho; use [] quando ausente.
"explicit_actions" é a exceção: deve conter exatamente uma ação, correspondente somente
a este item. Se houver outras ações independentes, crie outros objetos na lista.
10. Cada item deve ser atômico. Se uma frase ou parágrafo prometer três ações independentes,
retorne três itens, cada um com a menor citação contínua que o sustente. A citação pode
ser compartilhada, mas "plain_language", "faithful_summary" e "explicit_actions" devem
conter apenas a ação correspondente ao item.
11. Não duplique a mesma ação porque ela aparece como contexto em outra página.
12. Se não houver formulação de ação nas páginas focais, retorne {{"commitments": []}}.

PLANO POR PÁGINA:
{request.pages_text}
"""


class GeminiProvider:
    def __init__(self, settings: Settings) -> None:
        if not settings.gemini_api_key:
            raise ValueError("GEMINI_API_KEY não configurada")
        self.settings = settings

    async def extract(self, request: ExtractionRequest) -> ExtractionResult:
        payload = {
            "contents": [{"role": "user", "parts": [{"text": build_prompt(request)}]}],
            "generationConfig": {
                "responseMimeType": "application/json",
                "responseJsonSchema": response_schema(),
                "temperature": 0.1,
                "maxOutputTokens": 32768,
                "thinkingConfig": {"thinkingBudget": 2048},
            },
        }
        data = await self._request_json(payload)
        usage = data.get("usageMetadata", {})
        try:
            candidate = data["candidates"][0]
            raw_json = candidate["content"]["parts"][0]["text"]
            batch = ExtractionBatch.model_validate_json(raw_json)
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            finish_reason = data.get("candidates", [{}])[0].get("finishReason", "unknown")
            raw_length = len(locals().get("raw_json", ""))
            safe_usage = json.dumps(usage, ensure_ascii=False)[:300]
            raise ValueError(
                "Resposta Gemini inválida: "
                f"finish_reason={finish_reason}, chars={raw_length}, usage={safe_usage}"
            ) from exc
        return ExtractionResult(
            batch=batch,
            input_tokens=usage.get("promptTokenCount"),
            output_tokens=usage.get("candidatesTokenCount"),
            raw_json=raw_json,
        )

    async def repair_citations(self, request: CitationRepairRequest) -> CitationRepairBatch:
        items = "\n\n".join(
            (
                f"ID: {item.commitment_id}\n"
                f"EXPLICAÇÃO: {item.plain_language}\n"
                f"RESUMO: {item.faithful_summary}\n"
                f"PÁGINA {item.page_number}: {item.page_text}"
            )
            for item in request.items
        )
        prompt = f"""Localize citações literais no plano de {request.candidate_name}.
Para cada ID, copie da página fornecida uma ou duas frases consecutivas que sustentem
a explicação. Não reescreva, não corrija e não use reticências. Se a página não sustentar
a explicação, marque supported=false e use source_excerpt vazio. Preserve o ID.

{items}
"""
        schema: dict[str, object] = {
            "type": "object",
            "properties": {
                "repairs": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "commitment_id": {"type": "string"},
                            "supported": {"type": "boolean"},
                            "source_excerpt": {"type": "string"},
                            "source_page": {"type": "integer"},
                        },
                        "required": [
                            "commitment_id",
                            "supported",
                            "source_excerpt",
                            "source_page",
                        ],
                    },
                }
            },
            "required": ["repairs"],
        }
        data = await self._generate_json(prompt, schema, max_output_tokens=32768)
        return CitationRepairBatch.model_validate(data)

    async def align_topics(self, request: TopicAlignmentRequest) -> TopicAlignmentBatch:
        catalog = "\n".join(
            f"- {topic.slug}: {topic.label}" for topic in request.canonical_topics
        )
        items = "\n".join(
            f"- ID={item.commitment_id} | TEMA={item.current_label} | TEXTO={item.plain_language}"
            for item in request.items
        )
        prompt = f"""Você é editor de uma ferramenta neutra de comparação política.
Associe cada proposta da área {request.area} a exatamente um tema do catálogo abaixo.
Propostas sobre o mesmo objeto de política pública devem receber o mesmo tema, mesmo que
discordem na solução. Não crie temas, não altere slugs, não julgue mérito e retorne cada ID
exatamente uma vez.

CATÁLOGO:
{catalog}

{items}
"""
        schema: dict[str, object] = {
            "type": "object",
            "properties": {
                "alignments": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "commitment_id": {"type": "string"},
                            "canonical_slug": {
                                "type": "string",
                                "enum": [topic.slug for topic in request.canonical_topics],
                            },
                            "canonical_label": {"type": "string"},
                        },
                        "required": [
                            "commitment_id",
                            "canonical_slug",
                            "canonical_label",
                        ],
                    },
                }
            },
            "required": ["alignments"],
        }
        data = await self._generate_json(prompt, schema, max_output_tokens=16384)
        return TopicAlignmentBatch.model_validate(data)

    async def build_topic_catalog(self, request: TopicCatalogRequest) -> TopicCatalog:
        items = "\n".join(
            f"- TEMA={item.current_label} | TEXTO={item.plain_language}"
            for item in request.items
        )
        prompt = f"""Você é editor de uma ferramenta neutra de comparação política.
Crie um catálogo de até 24 temas claros para cobrir TODAS as propostas da área
{request.area}. Temas devem representar objetos de política pública, não posições a favor
ou contra, para permitir comparação entre candidaturas. Não misture assuntos sem relação.
Use slugs snake_case curtos e rótulos claros em português.

{items}
"""
        schema: dict[str, object] = {
            "type": "object",
            "properties": {
                "topics": {
                    "type": "array",
                    "minItems": 1,
                    "maxItems": 24,
                    "items": {
                        "type": "object",
                        "properties": {
                            "slug": {"type": "string"},
                            "label": {"type": "string"},
                        },
                        "required": ["slug", "label"],
                    },
                }
            },
            "required": ["topics"],
        }
        data = await self._generate_json(prompt, schema, max_output_tokens=4096)
        return TopicCatalog.model_validate(data)

    async def _generate_json(
        self,
        prompt: str,
        schema: dict[str, object],
        max_output_tokens: int,
    ) -> dict[str, object]:
        payload = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "responseMimeType": "application/json",
                "responseJsonSchema": schema,
                "temperature": 0,
                "maxOutputTokens": max_output_tokens,
                "thinkingConfig": {"thinkingBudget": 1024},
            },
        }
        data = await self._request_json(payload)
        try:
            raw_json = data["candidates"][0]["content"]["parts"][0]["text"]
            parsed = json.loads(raw_json)
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            reason = data.get("candidates", [{}])[0].get("finishReason", "unknown")
            raise ValueError(f"Resposta de reparo inválida: finish_reason={reason}") from exc
        if not isinstance(parsed, dict):
            raise ValueError("Resposta de reparo não é um objeto JSON")
        return parsed

    async def _request_json(self, payload: dict[str, Any]) -> dict[str, Any]:
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.settings.llm_model}:generateContent"
        )
        timeout = httpx.Timeout(self.settings.request_timeout_seconds, connect=20.0)
        for attempt in range(5):
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.post(
                    url,
                    headers={"x-goog-api-key": self.settings.gemini_api_key},
                    json=payload,
                )
            if response.is_success:
                data = response.json()
                if not isinstance(data, dict):
                    raise ValueError("Resposta Gemini não é um objeto JSON")
                return data
            if response.status_code not in {429, 500, 502, 503, 504} or attempt == 4:
                detail = response.text[:1000].replace(
                    self.settings.gemini_api_key,
                    "[REDACTED]",
                )
                raise RuntimeError(f"Gemini HTTP {response.status_code}: {detail}")
            retry_after = response.headers.get("retry-after", "")
            try:
                delay = float(retry_after)
            except ValueError:
                delay = float(2**attempt)
            await asyncio.sleep(min(max(delay, 1.0), 20.0))
        raise RuntimeError("Gemini indisponível após novas tentativas")
