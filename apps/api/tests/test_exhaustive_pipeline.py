from app.providers.gemini import build_prompt, response_schema
from app.schemas import ExtractedCommitment, ExtractionBatch, ExtractionRequest, ExtractionResult
from app.services.pipeline import extract_plan_pages, extraction_windows


def commitment(
    page: int,
    label: str,
    temporal_basis: str = "future",
) -> ExtractedCommitment:
    return ExtractedCommitment(
        area="saude",
        suggested_topic=label.lower().replace(" ", "_"),
        topic_label=label,
        plain_language=f"O plano promete {label.lower()}.",
        faithful_summary=f"Compromisso de {label.lower()}.",
        source_excerpt=f"Será realizada a ação {label}.",
        source_page_start=page,
        source_page_end=page,
        specificity="detailed",
        temporal_basis=temporal_basis,  # type: ignore[arg-type]
        temporal_signal=(
            "Será realizada" if temporal_basis == "future" else "terá continuidade"
        ),
        explicit_actions=[label],
        confidence=0.9,
    )


class FakeProvider:
    def __init__(self) -> None:
        self.requests: list[ExtractionRequest] = []

    async def extract(self, request: ExtractionRequest) -> ExtractionResult:
        self.requests.append(request)
        items = (
            [
                commitment(1, "Abrir unidades"),
                commitment(1, "Contratar equipes"),
                commitment(1, "Inaugurou hospitais", "past_only"),
                commitment(1, "Vem apoiando empresas", "ongoing"),
                commitment(1, "Apoiou empresas").model_copy(
                    update={
                        "source_excerpt": "O governo apoiou empresas.",
                        "temporal_signal": "apoiou",
                    }
                ),
                commitment(1, "Revogar reforma").model_copy(
                    update={
                        "source_excerpt": "Revogação da reforma trabalhista.",
                        "temporal_signal": "Revogação da",
                    }
                ),
                commitment(1, "Melhorar a saúde").model_copy(
                    update={"specificity": "general_mention"}
                ),
            ]
            if request.focal_page_start == 1
            else [commitment(3, "Ampliar horários")]
        )
        return ExtractionResult(
            batch=ExtractionBatch(commitments=items),
            input_tokens=10,
            output_tokens=20,
            raw_json="{}",
        )


class SplittingProvider(FakeProvider):
    async def extract(self, request: ExtractionRequest) -> ExtractionResult:
        self.requests.append(request)
        if request.focal_page_start < request.focal_page_end:
            raise ValueError("saída truncada")
        return ExtractionResult(
            batch=ExtractionBatch(
                commitments=[commitment(request.focal_page_start, "Ação dividida")]
            ),
            raw_json="{}",
        )


def test_windows_keep_focal_pages_separate_and_add_context() -> None:
    pages = {number: f"Texto {number}" for number in range(1, 9)}
    windows = extraction_windows(pages, pages_per_batch=3, context_pages=1)
    assert [(start, end) for start, end, _ in windows] == [(1, 3), (4, 6), (7, 8)]
    assert "[PÁGINA 4]" in windows[0][2]
    assert "[PÁGINA 3]" in windows[1][2]


async def test_extraction_accepts_many_commitments_on_one_page() -> None:
    provider = FakeProvider()
    result = await extract_plan_pages(
        provider,  # type: ignore[arg-type]
        plan_id="plan",
        candidate_name="Candidatura",
        combined_text=(
            "[PÁGINA 1]\nTexto 1\n[PÁGINA 2]\nTexto 2\n"
            "[PÁGINA 3]\nTexto 3\n[PÁGINA 4]\nTexto 4"
        ),
        input_hash="hash",
        pages_per_batch=2,
        context_pages=1,
    )
    assert len(provider.requests) == 2
    assert len(result.batch.commitments) == 4
    assert [item.source_page_start for item in result.batch.commitments] == [1, 1, 1, 3]
    assert result.input_tokens == 20
    assert result.output_tokens == 40


async def test_extraction_splits_a_dense_batch_after_invalid_output() -> None:
    provider = SplittingProvider()
    result = await extract_plan_pages(
        provider,  # type: ignore[arg-type]
        plan_id="plan",
        candidate_name="Candidatura",
        combined_text="[PÁGINA 1]\nTexto 1\n[PÁGINA 2]\nTexto 2",
        input_hash="hash",
        pages_per_batch=2,
        context_pages=0,
    )
    assert [(item.source_page_start) for item in result.batch.commitments] == [1, 2]
    assert [(item.focal_page_start, item.focal_page_end) for item in provider.requests] == [
        (1, 2),
        (1, 1),
        (2, 2),
    ]


def test_prompt_requests_exhaustive_atomic_concrete_items() -> None:
    prompt = build_prompt(
        ExtractionRequest(
            plan_id="plan",
            candidate_name="Candidatura",
            pages_text="[PÁGINA 8]\nTexto",
            input_hash="hash",
            focal_page_start=8,
            focal_page_end=8,
        )
    )
    assert "TODOS os compromissos concretos e objetivos" in prompt
    assert "Cada item deve ser atômico" in prompt
    assert "Não limite itens por página" in prompt
    assert "1 a 2 compromissos" not in prompt
    schema = response_schema()
    specificity = schema["properties"]["commitments"]["items"]["properties"]["specificity"]  # type: ignore[index]
    assert specificity == {
        "type": "string",
        "enum": ["detailed", "general_mention", "principle"],
    }
