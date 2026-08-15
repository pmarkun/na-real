# Especificação do produto e implementação — Na Real

## 1. Objetivo

O **Na Real** ajuda qualquer eleitor a entender e comparar propostas oficiais das candidaturas à Presidência do Brasil em 2026. O produto reduz jargão, preserva o sentido do documento e torna a fonte verificável em um clique.

O MVP estará completo quando uma pessoa puder selecionar de duas a quatro candidaturas, escolher uma área, comparar compromissos alinhados pelo mesmo tema e alternar entre:

1. **Linguagem simples:** explicação curta e acessível, sem acrescentar análise.
2. **Resumo fiel:** paráfrase editorial próxima ao texto do plano.
3. **Texto original:** trecho literal com número de página e link para o PDF oficial.

Todo conteúdo público precisa de revisão humana. O acompanhamento do vencedor, envio comunitário de evidências e moderação pós-eleição ficam explicitamente fora deste MVP.

## 2. Fontes e ingestão

### Fonte oficial

O sincronizador consulta o dataset “Candidatos — 2026” do Portal de Dados Abertos do TSE e usa somente recursos oficiais:

- `consulta_cand_2026.zip` para metadados;
- `foto_cand2026_BR_div.zip` para fotos das chapas nacionais;
- `proposta_governo_2026_BR.zip` para PDFs de propostas presidenciais.

O importador filtra `SG_UF=BR` e `DS_CARGO=PRESIDENTE`, associa arquivos pelo `SQ_CANDIDATO`, ignora o `leiame.pdf` como proposta e mantém situação do registro, partido, nome de urna, foto, URL de origem e data de coleta.

### Sincronização idempotente

- Calcular SHA-256 de cada CSV, imagem e PDF.
- Não reprocessar um plano cujo hash já tenha uma execução concluída.
- Criar nova versão quando o TSE substituir o PDF; nunca sobrescrever a versão anterior.
- Marcar candidaturas alteradas ou retiradas sem apagar o histórico.
- Downloads incompletos, ZIP inválido ou associação ambígua encerram a execução com erro auditável.

### Extração documental

1. Extrair texto por página, preservando marcador e número da página.
2. Se uma página tiver texto insuficiente, aplicar OCR local em português.
3. Normalizar hifens de quebra de linha e espaços, sem reescrever o conteúdo.
4. Dividir por seções/páginas com sobreposição pequena e nunca separar o marcador de página do texto.
5. Guardar texto extraído e checksum para auditoria e reprocessamento.

## 3. Taxonomia e contrato JSON

### Áreas padronizadas

`visao_geral`, `economia`, `saude`, `educacao`, `seguranca`, `meio_ambiente`, `trabalho_renda`, `infraestrutura`, `assistencia_social`, `direitos_cidadania`, `gestao_publica`, `relacoes_exteriores_defesa` e `outros`.

Temas são registros editoriais reutilizáveis dentro de uma área, por exemplo `fortalecimento_do_sus` ou `tempo_de_espera`. O LLM pode sugerir tema; um editor decide criar ou associar o tema definitivo.

### Saída de um compromisso

```json
{
  "area": "saude",
  "suggested_topic": "fortalecimento_do_sus",
  "plain_language": "A candidatura diz que vai ampliar o atendimento do SUS.",
  "faithful_summary": "Propõe ampliar o atendimento no SUS com mais profissionais e unidades.",
  "source_excerpt": "...",
  "source_page_start": 24,
  "source_page_end": 24,
  "specificity": "detailed",
  "temporal_basis": "future",
  "explicit_actions": ["ampliar atendimento"],
  "explicit_targets": [],
  "explicit_deadlines": [],
  "explicit_costs": [],
  "confidence": 0.91
}
```

Regras obrigatórias:

- `specificity`: `detailed`, `general_mention` ou `principle`.
- `temporal_basis`: `future`, `ongoing`, `past_only` ou `unclear`.
- `temporal_signal` copia literalmente a expressão que torna a formulação futura ou promete
  continuidade; o pipeline valida esse sinal contra o trecho-fonte.
- `explicit_actions` contém exatamente uma ação. Ações independentes no mesmo parágrafo
  geram objetos separados, que podem compartilhar a mesma citação.
- A publicação aceita apenas `detailed` com base `future` ou `ongoing`; conquistas passadas,
  valores e diretrizes sem mecanismo continuam auditáveis na resposta bruta, mas são descartados.
- Listas de metas, prazos e custos contêm apenas informação explícita no trecho.
- `source_excerpt` deve existir literalmente no texto normalizado das páginas indicadas.
- `plain_language` mantém agente, ação, objeto, condição, prazo e intensidade do original.
- O schema não aceita opinião, nota, ranking, inferência de viabilidade ou comparação ideológica.
- Confiança serve para priorizar revisão; nunca autoriza publicação automática.

## 4. Arquitetura

### Estrutura prevista

```text
apps/
  web/          # React, TypeScript e Vite
  api/          # FastAPI, domínio, ingestão e painel editorial
packages/
  contracts/    # OpenAPI gerada e tipos compartilhados
data/           # banco, PDFs, imagens e texto extraído; ignorado pelo Git
docs/
flake.nix
justfile
```

### Backend

- FastAPI expõe APIs públicas, autenticação editorial e comandos de pipeline.
- Pydantic define o contrato interno e o JSON Schema enviado ao LLM.
- SQLAlchemy 2 + Alembic gerenciam SQLite; IDs são UUIDs e datas usam UTC.
- Trabalhos longos rodam por comando CLI no MVP, não dentro de requisições HTTP.
- Cada execução registra modelo, provedor, versão do prompt, hashes de entrada/saída, duração, tokens quando disponíveis e erro sanitizado.

### Interface de provedores LLM

O domínio depende apenas de:

```python
class LlmProvider(Protocol):
    async def extract(self, request: ExtractionRequest) -> ExtractionResult: ...
```

`ExtractionRequest` contém instruções versionadas, páginas, schema e identificador idempotente. `ExtractionResult` contém dados validados e metadados de uso. O registro seleciona o adaptador por `LLM_PROVIDER`.

O MVP implementa somente `GeminiProvider`, usando `GEMINI_API_KEY`, `LLM_MODEL` e saída estruturada. Um valor de provedor desconhecido deve falhar na inicialização com mensagem clara. Novos provedores entram por novo adaptador e testes de contrato, sem alterar pipeline, banco ou frontend.

Modelo padrão: `gemini-2.5-flash`, configurável no `.env`; nenhum nome de modelo fica espalhado pelo código.

### Dados principais

- `Election`: ano, cargo, abrangência e status.
- `Candidate`: identificador TSE, nomes, partido, situação e foto.
- `GovernmentPlan`: candidato, versão, URL, PDF, hash e texto extraído.
- `ProcessingRun`: plano, prompt, provedor, modelo, estado e métricas.
- `Area` e `Topic`: taxonomia editorial.
- `Commitment`: três camadas de texto, especificidade e estado editorial.
- `SourceCitation`: trecho, páginas e vínculo ao PDF.
- `Review`: editor, decisão, nota e timestamp.
- `AuditEvent`: ator, ação, entidade, antes/depois e timestamp.

Estados editoriais: `draft`, `in_review`, `approved`, `rejected`. Apenas `approved` entra em consultas públicas.

## 5. APIs e telas

### API pública

- `GET /api/elections/2026/candidates`
- `GET /api/areas`
- `GET /api/compare?candidate_ids=...&area=...&layer=plain`
- `GET /api/plans/{plan_id}/pages/{page}`
- `GET /api/health`

`/api/compare` exige de 2 a 4 candidatos e retorna temas em ordem editorial. Cada célula é
uma lista com zero, um ou muitos compromissos atômicos: uma página e um mesmo tema podem
conter várias ações independentes. Ausência de proposta não pode ser confundida com falha
de processamento.

### Painel editorial

- Login por `ADMIN_PASSWORD`, comparado com hash seguro e convertido em cookie de sessão `HttpOnly`, `SameSite=Strict` e assinado por `SESSION_SECRET`.
- Fila filtrável por candidatura, área, confiança, erro de citação e estado.
- Tela lado a lado com PDF/página, trecho, resumo fiel e linguagem simples editáveis.
- Ações: aprovar, rejeitar, devolver para revisão e associar/criar tema.
- Toda mutação gera `AuditEvent`; aprovação exige citação válida.
- Limitar tentativas de login e nunca registrar senha ou chave.

### Comparador público

- Rota canônica: `/comparar?candidatos=id1,id2&area=saude&camada=simples&diferencas=0`.
- Desktop: colunas sincronizadas, cabeçalho de candidatos fixo e linhas abertas por tema.
- Mobile: uma coluna ocupa cerca de 86% da largura; scroll snap revela parte da próxima, mantém tópico/contexto e mostra posição `1/3`.
- O filtro “Só diferenças” esconde temas com conteúdo semanticamente equivalente apenas se essa equivalência tiver sido confirmada editorialmente; o MVP não calcula equivalência em tempo real com LLM.
- “Copiar link” e “Compartilhar” preservam seleção, área, camada e filtro na URL.
- Glossário abre definição editorial curta sem sair da comparação.
- Estados obrigatórios: carregando, erro recuperável, candidatura sem plano, área sem proposta aprovada e link/página indisponível.

### Identidade e acessibilidade

Referências aprovadas: `docs/design/comparador-desktop.png` e `docs/design/comparador-mobile.png`.

- Fundo marfim `#FFF9F1`, texto berinjela `#2B1D2A`, terracota `#D9583B`, manga `#F3B63A` e verde `#35805B` apenas para confiança/fonte.
- Fontes humanistas arredondadas, hospedadas localmente ou com fallback de sistema.
- Texto de conteúdo equivalente a no mínimo 16 px e alvos de toque de 44 px.
- Navegação completa por teclado, foco visível, landmarks semânticos e anúncios adequados para troca de candidato/camada.
- Não usar cor como único sinal; respeitar contraste AA e `prefers-reduced-motion`.
- Cores de candidatura não correspondem a partidos ou ideologias.

## 6. Segurança, privacidade e operação

- Segredos existem apenas no ambiente; `.env` é ignorado e `.env.example` fica vazio.
- PDFs e imagens vêm apenas dos hosts oficiais configurados; validar MIME, tamanho e ZIP slip antes de extrair.
- Sanitizar nomes de arquivos e servir documentos sem execução de conteúdo ativo.
- Aplicar limite de tamanho, timeout, retry com backoff e concorrência baixa em TSE e LLM.
- Logs são estruturados, sem chaves, senha, conteúdo integral de prompts ou dados pessoais desnecessários.
- Backup local consiste em banco SQLite, diretório versionado de documentos e manifestos de hash.
- A imagem de produção reúne SPA e API em um serviço; banco, fotos e PDFs ficam em volume
  persistente separado e nunca entram no Git ou na imagem.

## 7. Testes e aceite

### Pipeline

- Importação idempotente com fixture do TSE e atualização de PDF por hash.
- Associação correta de candidato, foto e proposta; `leiame.pdf` ignorado.
- PDF textual, PDF escaneado, página vazia, ZIP corrompido e timeout.
- Provedor falso cumpre o mesmo contrato do Gemini.
- Schema inválido, página inexistente ou citação não encontrada impedem publicação.
- Reprocessamento conserva versões e auditoria.

### Editorial e API

- Usuário anônimo não acessa nem modifica o painel.
- Aprovar exige citação válida e grava ator/data.
- API pública nunca retorna `draft`, `in_review` ou `rejected`.
- Comparação rejeita menos de 2 ou mais de 4 IDs e trata células ausentes.
- URLs compartilhadas restauram exatamente o estado.

### Interface

- Desktop de referência em 1440×1000 e mobile em 390×844.
- Swipe/scroll snap, indicador de posição, cabeçalhos fixos, filtros e três camadas.
- Teclado, leitor de tela, contraste, zoom de 200% e redução de movimento.
- Nenhum overflow, texto cortado ou controle inerte.
- Comparação visual explícita com os dois conceitos aprovados antes do handoff.

### Critério de conclusão do MVP

1. Um checkout novo sobe localmente seguindo apenas o README.
2. A sincronização real do TSE importa as candidaturas presidenciais disponíveis.
3. Pelo menos um plano completo passa por extração, Gemini, validação e revisão.
4. Conteúdo aprovado aparece no comparador desktop e mobile com fonte verificável.
5. `just check` passa sem depender de rede ou da chave real; smoke tests externos são separados e opt-in.
