from __future__ import annotations

import asyncio
import hashlib
import json
import re
import time
from collections import Counter
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import (
    AuditEvent,
    Candidate,
    Commitment,
    GovernmentPlan,
    ProcessingRun,
    Review,
    Topic,
)
from app.providers.base import LlmProvider
from app.providers.gemini import PROMPT_VERSION
from app.providers.registry import get_provider
from app.schemas import (
    CanonicalTopic,
    CitationRepairItem,
    CitationRepairRequest,
    ExtractedCommitment,
    ExtractionBatch,
    ExtractionRequest,
    ExtractionResult,
    TopicAlignmentItem,
    TopicAlignmentRequest,
    TopicCatalogRequest,
)
from app.services.extraction import (
    citation_is_valid,
    extract_pdf,
    normalize_text,
    page_texts,
    text_sha256,
)


def clean_slug(value: str) -> str:
    value = re.sub(r"[^a-z0-9_]+", "_", value.lower()).strip("_")
    return value[:120] or "tema_sem_nome"


def temporal_signal_is_valid(item: ExtractedCommitment) -> bool:
    signal = normalize_text(item.temporal_signal).casefold()
    if not signal or signal not in normalize_text(item.source_excerpt).casefold():
        return False
    future_signal = bool(
        re.search(
            r"\b(vamos|propom\w*|pretend\w*|buscaremos|queremos|dever\w*|poder\w*|"
            r"ser[áa]|ser[aã]o|ter[áa]|ter[aã]o|no pr[oó]ximo mandato|previst\w*|"
            r"\w+(?:ar[áa]|er[áa]|ir[áa]|aremos|eremos|iremos|ar[aã]o|er[aã]o|ir[aã]o))\b",
            signal,
        )
        or bool(
            re.match(
                r"^(criar|instituir|implementar|implantar|ampliar|expandir|regulamentar|"
                r"regular|investir|construir|concluir|contratar|distribuir|reduzir|"
                r"aumentar|garantir|assegurar|destinar|financiar|apoiar|oferecer|adotar|"
                r"revogar|eliminar|isentar|tributar|reformar|fortalecer|avan[cç]ar)\b",
                signal,
            )
        )
        or bool(
            re.match(
                r"^(?:[eé] (?:necess[áa]ri\w*|fundamental)|(?:o |a )?controle|fim d|"
                r"n[aã]o ao|redu[cç][aã]o d|aumento d|bolsa |plano |universaliza[cç][aã]o|"
                r"constru[cç][aã]o|revoga[cç][aã]o|incorpora[cç][aã]o|realiza[cç][aã]o|"
                r"corre[cç][aã]o|reconhecimento|garantia d|piso |remunera[cç][aã]o|"
                r"fiscaliza[cç][aã]o|transpar[eê]ncia|cria[cç][aã]o|gest[aã]o|institui[cç][aã]o|"
                r"condi[cç][oõ]es|integra[cç][aã]o|proibi[cç][aã]o|reinvestimento|defesa d|"
                r"amplia[cç][aã]o|contrata[cç][aã]o|estatiza[cç][aã]o|nacionaliza[cç][aã]o|"
                r"suspens[aã]o|retomada)",
                signal,
            )
        )
    )
    past_signal = bool(
        re.search(
            r"\b(foi|foram|vinha\w*|vem|est[áa]\w*|\w+(?:ou|aram|iram|amos|emos|imos))\b",
            signal,
        )
        and not re.search(r"\b\w+(?:aremos|eremos|iremos)\b", signal)
    )
    if item.temporal_basis == "future":
        return future_signal or not past_signal
    return future_signal or bool(re.search(r"\b(continu\w*|sequ[eê]ncia)\b", signal))


def extraction_windows(
    pages: dict[int, str],
    pages_per_batch: int,
    context_pages: int,
) -> list[tuple[int, int, str]]:
    """Monta lotes de páginas focais com vizinhas apenas para contexto."""
    page_numbers = sorted(pages)
    windows: list[tuple[int, int, str]] = []
    for offset in range(0, len(page_numbers), pages_per_batch):
        focal = page_numbers[offset : offset + pages_per_batch]
        if not focal or not any(pages[number].strip() for number in focal):
            continue
        start = focal[0]
        end = focal[-1]
        context_start = max(page_numbers[0], start - context_pages)
        context_end = min(page_numbers[-1], end + context_pages)
        text = "\n\n".join(
            f"[PÁGINA {number}]\n{pages[number]}"
            for number in range(context_start, context_end + 1)
            if number in pages
        )
        windows.append((start, end, text))
    return windows


async def extract_plan_pages(
    provider: LlmProvider,
    *,
    plan_id: str,
    candidate_name: str,
    combined_text: str,
    input_hash: str,
    pages_per_batch: int,
    context_pages: int,
    concurrency: int = 1,
    checkpoint_dir: Path | None = None,
    progress: Callable[[int, int, int, int, int], None] | None = None,
) -> ExtractionResult:
    """Extrai todos os compromissos concretos em lotes e consolida duplicatas exatas."""
    pages = page_texts(combined_text)
    windows = extraction_windows(pages, pages_per_batch, context_pages)
    semaphore = asyncio.Semaphore(concurrency)

    async def extract_window(
        index: int,
        focal_start: int,
        focal_end: int,
        window_text: str,
    ) -> tuple[int, int, int, ExtractionResult]:
        checkpoint_path = (
            checkpoint_dir / f"{focal_start:04d}-{focal_end:04d}.json"
            if checkpoint_dir is not None
            else None
        )
        if checkpoint_path is not None and checkpoint_path.exists():
            saved = json.loads(checkpoint_path.read_text(encoding="utf-8"))
            if (
                saved.get("prompt_version") == PROMPT_VERSION
                and saved.get("input_hash") == input_hash
            ):
                return index, focal_start, focal_end, ExtractionResult.model_validate(
                    saved["result"]
                )
        async def extract_range(start: int, end: int) -> ExtractionResult:
            try:
                async with semaphore:
                    return await provider.extract(
                        ExtractionRequest(
                            plan_id=plan_id,
                            candidate_name=candidate_name,
                            pages_text=window_text,
                            input_hash=input_hash,
                            focal_page_start=start,
                            focal_page_end=end,
                        )
                    )
            except ValueError:
                if start >= end:
                    raise
                midpoint = (start + end) // 2
                left, right = await asyncio.gather(
                    extract_range(start, midpoint),
                    extract_range(midpoint + 1, end),
                )
                merged = [*left.batch.commitments, *right.batch.commitments]
                return ExtractionResult(
                    batch=ExtractionBatch(commitments=merged),
                    input_tokens=(left.input_tokens or 0) + (right.input_tokens or 0),
                    output_tokens=(left.output_tokens or 0) + (right.output_tokens or 0),
                    raw_json=json.dumps(
                        {"split": [left.raw_json, right.raw_json]},
                        ensure_ascii=False,
                    ),
                )

        result = await extract_range(focal_start, focal_end)
        if checkpoint_path is not None:
            checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
            temporary_path = checkpoint_path.with_suffix(".tmp")
            temporary_path.write_text(
                json.dumps(
                    {
                        "prompt_version": PROMPT_VERSION,
                        "input_hash": input_hash,
                        "result": result.model_dump(),
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            temporary_path.replace(checkpoint_path)
        return index, focal_start, focal_end, result

    tasks = [
        asyncio.create_task(extract_window(index, focal_start, focal_end, window_text))
        for index, (focal_start, focal_end, window_text) in enumerate(windows)
    ]
    window_results: list[tuple[int, int, int, ExtractionResult]] = []
    completed = 0
    for task in asyncio.as_completed(tasks):
        result_tuple = await task
        window_results.append(result_tuple)
        completed += 1
        if progress is not None:
            _, focal_start, focal_end, result = result_tuple
            progress(
                completed,
                len(tasks),
                focal_start,
                focal_end,
                len(result.batch.commitments),
            )

    commitments: list[ExtractedCommitment] = []
    raw_batches: list[dict[str, object]] = []
    input_tokens = 0
    output_tokens = 0
    has_input_usage = False
    has_output_usage = False
    seen: set[tuple[int, int, str, str]] = set()
    for _, focal_start, focal_end, result in sorted(window_results):
        if result.input_tokens is not None:
            input_tokens += result.input_tokens
            has_input_usage = True
        if result.output_tokens is not None:
            output_tokens += result.output_tokens
            has_output_usage = True
        accepted_in_batch = 0
        for item in result.batch.commitments:
            if not focal_start <= item.source_page_start <= focal_end:
                continue
            if item.temporal_basis not in {"future", "ongoing"}:
                continue
            if not temporal_signal_is_valid(item):
                continue
            if item.specificity != "detailed":
                continue
            fingerprint = (
                item.source_page_start,
                item.source_page_end,
                normalize_text(item.source_excerpt),
                normalize_text(item.faithful_summary),
            )
            if fingerprint in seen:
                continue
            seen.add(fingerprint)
            commitments.append(item)
            accepted_in_batch += 1
        raw_batches.append(
            {
                "focal_page_start": focal_start,
                "focal_page_end": focal_end,
                "returned": len(result.batch.commitments),
                "accepted": accepted_in_batch,
            }
        )
    batch = ExtractionBatch(commitments=commitments)
    raw_json = json.dumps(
        {
            "batches": raw_batches,
            "commitments": [item.model_dump() for item in commitments],
        },
        ensure_ascii=False,
    )
    return ExtractionResult(
        batch=batch,
        input_tokens=input_tokens if has_input_usage else None,
        output_tokens=output_tokens if has_output_usage else None,
        raw_json=raw_json,
    )


async def preview_plan_extraction(
    session: Session,
    settings: Settings,
    plan: GovernmentPlan,
    progress: Callable[[int, int, int, int, int], None] | None = None,
) -> dict[str, object]:
    """Executa a extração exaustiva sem alterar compromissos publicados."""
    candidate = session.get(Candidate, plan.candidate_id)
    if candidate is None or not plan.extracted_text_path:
        raise ValueError("Plano ainda não possui texto extraído")
    combined = (settings.data_dir / plan.extracted_text_path).read_text(encoding="utf-8")
    input_hash = text_sha256(combined + PROMPT_VERSION)
    result = await extract_plan_pages(
        get_provider(settings),
        plan_id=plan.id,
        candidate_name=candidate.ballot_name,
        combined_text=combined,
        input_hash=input_hash,
        pages_per_batch=settings.extraction_pages_per_batch,
        context_pages=settings.extraction_context_pages,
        concurrency=settings.extraction_concurrency,
        checkpoint_dir=settings.data_dir / "checkpoints" / plan.id / PROMPT_VERSION,
        progress=progress,
    )
    pages = page_texts(combined)
    preview_items: list[dict[str, object]] = []
    valid_count = 0
    area_counts: Counter[str] = Counter()
    for item in result.batch.commitments:
        valid = citation_is_valid(
            item.source_excerpt,
            item.source_page_start,
            item.source_page_end,
            pages,
        )
        valid_count += int(valid)
        area_counts[item.area] += 1
        preview_items.append({**item.model_dump(), "citation_valid": valid})

    baseline = list(
        session.scalars(
            select(Commitment).where(Commitment.plan_id == plan.id).order_by(Commitment.created_at)
        ).unique()
    )
    baseline_items = [
        {
            "id": item.id,
            "area": item.topic.area,
            "topic": item.topic.label,
            "plain_language": item.plain_language,
            "faithful_summary": item.faithful_summary,
            "source_excerpt": item.source_excerpt,
            "source_page_start": item.source_page_start,
            "source_page_end": item.source_page_end,
            "specificity": item.specificity,
            "citation_valid": item.citation_valid,
            "editorial_state": item.editorial_state,
        }
        for item in baseline
    ]
    raw_metadata = json.loads(result.raw_json)
    artifact = {
        "candidate": candidate.ballot_name,
        "plan_id": plan.id,
        "prompt_version": PROMPT_VERSION,
        "input_hash": input_hash,
        "pages": plan.page_count,
        "configuration": {
            "pages_per_batch": settings.extraction_pages_per_batch,
            "context_pages": settings.extraction_context_pages,
            "concurrency": settings.extraction_concurrency,
        },
        "baseline": {
            "count": len(baseline_items),
            "commitments": baseline_items,
        },
        "preview": {
            "count": len(preview_items),
            "citation_valid": valid_count,
            "by_area": dict(sorted(area_counts.items())),
            "input_tokens": result.input_tokens,
            "output_tokens": result.output_tokens,
            "batches": raw_metadata["batches"],
            "commitments": preview_items,
        },
    }
    output_dir = settings.data_dir / "previews"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / f"{plan.id}-{PROMPT_VERSION}.json"
    output_path.write_text(json.dumps(artifact, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "candidate": candidate.ballot_name,
        "plan_id": plan.id,
        "baseline": len(baseline_items),
        "preview": len(preview_items),
        "citation_valid": valid_count,
        "by_area": dict(sorted(area_counts.items())),
        "output": str(output_path),
    }


async def process_plan(session: Session, settings: Settings, plan: GovernmentPlan) -> int:
    candidate = session.get(Candidate, plan.candidate_id)
    if candidate is None:
        raise ValueError("Plano sem candidatura")
    pdf_path = settings.data_dir / plan.pdf_path
    text_path = settings.data_dir / "extracted" / f"{plan.id}.txt"
    if plan.extracted_text_path and text_path.exists():
        combined = text_path.read_text(encoding="utf-8")
        page_count = plan.page_count or len(page_texts(combined))
    else:
        combined, page_count = extract_pdf(pdf_path, text_path)
        plan.extracted_text_path = str(text_path.relative_to(settings.data_dir))
        plan.page_count = page_count
        session.commit()

    input_hash = text_sha256(combined + PROMPT_VERSION)
    completed = session.scalar(
        select(ProcessingRun).where(
            ProcessingRun.plan_id == plan.id,
            ProcessingRun.input_hash == input_hash,
            ProcessingRun.status == "completed",
        )
    )
    if completed is not None:
        return 0

    run = ProcessingRun(
        plan_id=plan.id,
        provider=settings.llm_provider,
        model=settings.llm_model,
        prompt_version=PROMPT_VERSION,
        input_hash=input_hash,
    )
    session.add(run)
    session.commit()
    started = time.monotonic()
    try:
        provider = get_provider(settings)
        result = await extract_plan_pages(
            provider,
            plan_id=plan.id,
            candidate_name=candidate.ballot_name,
            combined_text=combined,
            input_hash=input_hash,
            pages_per_batch=settings.extraction_pages_per_batch,
            context_pages=settings.extraction_context_pages,
            concurrency=settings.extraction_concurrency,
            checkpoint_dir=settings.data_dir / "checkpoints" / plan.id / PROMPT_VERSION,
        )
        pages = page_texts(combined)
        session.execute(
            delete(Commitment).where(
                Commitment.plan_id == plan.id,
                Commitment.extraction_version == PROMPT_VERSION,
            )
        )
        created = 0
        for item in result.batch.commitments:
            slug = clean_slug(item.suggested_topic)
            topic = session.scalar(select(Topic).where(Topic.area == item.area, Topic.slug == slug))
            if topic is None:
                topic = Topic(
                    area=item.area,
                    slug=slug,
                    label=item.topic_label.strip(),
                    sort_order=100,
                )
                session.add(topic)
                session.flush()
            valid = citation_is_valid(
                item.source_excerpt,
                item.source_page_start,
                item.source_page_end,
                pages,
            )
            session.add(
                Commitment(
                    plan_id=plan.id,
                    topic_id=topic.id,
                    plain_language=item.plain_language.strip(),
                    faithful_summary=item.faithful_summary.strip(),
                    source_excerpt=item.source_excerpt.strip(),
                    source_page_start=item.source_page_start,
                    source_page_end=item.source_page_end,
                    specificity=item.specificity,
                    explicit_actions_json=json.dumps(item.explicit_actions, ensure_ascii=False),
                    explicit_targets_json=json.dumps(item.explicit_targets, ensure_ascii=False),
                    explicit_deadlines_json=json.dumps(item.explicit_deadlines, ensure_ascii=False),
                    explicit_costs_json=json.dumps(item.explicit_costs, ensure_ascii=False),
                    confidence=item.confidence,
                    citation_valid=valid,
                    editorial_state="in_review" if valid else "draft",
                    extraction_version=PROMPT_VERSION,
                )
            )
            created += 1
        run.output_hash = hashlib.sha256(result.raw_json.encode()).hexdigest()
        run.status = "completed"
        run.input_tokens = result.input_tokens
        run.output_tokens = result.output_tokens
        run.duration_ms = int((time.monotonic() - started) * 1000)
        run.finished_at = datetime.now(UTC)
        session.commit()
        await repair_invalid_citations(
            session,
            settings,
            plan_id=plan.id,
            provider=provider,
            extraction_version=PROMPT_VERSION,
        )
        return created
    except Exception as exc:
        run.status = "failed"
        run.duration_ms = int((time.monotonic() - started) * 1000)
        run.finished_at = datetime.now(UTC)
        run.error = f"{type(exc).__name__}: {exc}"[:1000]
        session.commit()
        raise


async def process_pending(
    session: Session,
    settings: Settings,
    limit: int | None = None,
) -> dict[str, int]:
    plans = list(
        session.scalars(
            select(GovernmentPlan)
            .where(GovernmentPlan.current.is_(True))
            .order_by(GovernmentPlan.id)
        )
    )
    if limit is not None:
        plans = plans[:limit]
    processed = 0
    commitments = 0
    failures = 0
    for plan in plans:
        try:
            count = await process_plan(session, settings, plan)
            if count:
                processed += 1
                commitments += count
        except Exception:
            failures += 1
    return {"processed": processed, "commitments": commitments, "failures": failures}


def stats(session: Session) -> dict[str, int]:
    return {
        "candidates": session.scalar(select(func.count(Candidate.id))) or 0,
        "plans": session.scalar(select(func.count(GovernmentPlan.id))) or 0,
        "commitments": session.scalar(select(func.count(Commitment.id))) or 0,
        "approved": session.scalar(
            select(func.count(Commitment.id)).where(Commitment.editorial_state == "approved")
        )
        or 0,
    }


async def repair_invalid_citations(
    session: Session,
    settings: Settings,
    plan_id: str | None = None,
    provider: LlmProvider | None = None,
    extraction_version: str | None = None,
) -> dict[str, int]:
    query = select(Commitment).where(Commitment.citation_valid.is_(False))
    if plan_id is not None:
        query = query.where(Commitment.plan_id == plan_id)
    if extraction_version is not None:
        query = query.where(Commitment.extraction_version == extraction_version)
    invalid = list(session.scalars(query).unique())
    grouped: dict[str, list[Commitment]] = {}
    for item in invalid:
        grouped.setdefault(item.plan_id, []).append(item)
    repaired = 0
    unsupported = 0
    active_provider = provider or get_provider(settings)
    for current_plan_id, items in grouped.items():
        plan = session.get(GovernmentPlan, current_plan_id)
        if plan is None or not plan.extracted_text_path:
            unsupported += len(items)
            continue
        candidate = session.get(Candidate, plan.candidate_id)
        if candidate is None:
            unsupported += len(items)
            continue
        pages = page_texts(
            (settings.data_dir / plan.extracted_text_path).read_text(encoding="utf-8")
        )
        by_id = {item.id: item for item in items}
        for offset in range(0, len(items), 25):
            chunk = items[offset : offset + 25]
            request = CitationRepairRequest(
                candidate_name=candidate.ballot_name,
                items=[
                    CitationRepairItem(
                        commitment_id=item.id,
                        plain_language=item.plain_language,
                        faithful_summary=item.faithful_summary,
                        page_number=item.source_page_start,
                        page_text=pages.get(item.source_page_start, ""),
                    )
                    for item in chunk
                ],
            )
            result = await active_provider.repair_citations(request)
            returned_ids: set[str] = set()
            for repair in result.repairs:
                returned_ids.add(repair.commitment_id)
                commitment = by_id.get(repair.commitment_id)
                if commitment is None or not repair.supported:
                    unsupported += 1
                    continue
                valid = citation_is_valid(
                    repair.source_excerpt,
                    repair.source_page,
                    repair.source_page,
                    pages,
                )
                if valid:
                    commitment.source_excerpt = repair.source_excerpt
                    commitment.source_page_start = repair.source_page
                    commitment.source_page_end = repair.source_page
                    commitment.citation_valid = True
                    commitment.editorial_state = "in_review"
                    repaired += 1
                else:
                    unsupported += 1
            unsupported += len({item.id for item in chunk} - returned_ids)
            session.commit()
    return {"repaired": repaired, "unsupported": unsupported}


async def align_topics(
    session: Session,
    settings: Settings,
    only_area: str | None = None,
    extraction_version: str | None = None,
) -> dict[str, int | list[str]]:
    provider = get_provider(settings)
    aligned = 0
    areas_processed = 0
    area_query = select(Topic.area).join(Commitment).distinct()
    if extraction_version is not None:
        area_query = area_query.where(Commitment.extraction_version == extraction_version)
    area_names = [only_area] if only_area else list(session.scalars(area_query))
    failures = 0
    failure_details: list[str] = []
    for area in area_names:
        if only_area is None and extraction_version is None:
            already_aligned = session.scalar(
                select(AuditEvent.id)
                .join(Commitment, AuditEvent.entity_id == Commitment.id)
                .join(Topic, Commitment.topic_id == Topic.id)
                .where(AuditEvent.action == "align_topic", Topic.area == area)
                .limit(1)
            )
            if already_aligned is not None:
                continue
        commitment_query = (
            select(Commitment)
            .join(Topic)
            .where(Topic.area == area, Commitment.citation_valid.is_(True))
        )
        if extraction_version is not None:
            commitment_query = commitment_query.where(
                Commitment.extraction_version == extraction_version
            )
        commitments = list(session.scalars(commitment_query).unique())
        if not commitments:
            continue
        if area == "visao_geral":
            result_alignments = [
                (item.id, "projeto_de_pais", "Projeto de país e princípios") for item in commitments
            ]
        else:
            try:
                catalog_result = await provider.build_topic_catalog(
                    TopicCatalogRequest(
                        area=area,
                        items=[
                            TopicAlignmentItem(
                                commitment_id=item.id,
                                current_label=item.topic.label,
                                plain_language=item.plain_language,
                            )
                            for item in commitments
                        ],
                    )
                )
                catalog_by_slug: dict[str, CanonicalTopic] = {}
                for catalog_topic in catalog_result.topics:
                    slug = clean_slug(catalog_topic.slug)
                    if slug not in catalog_by_slug:
                        catalog_by_slug[slug] = CanonicalTopic(
                            slug=slug,
                            label=catalog_topic.label.strip()[:180],
                        )
                if not catalog_by_slug:
                    raise ValueError(f"Catálogo vazio para {area}")

                result_alignments = []
                alignment_semaphore = asyncio.Semaphore(settings.extraction_concurrency)

                async def map_chunk(
                    chunk: list[Commitment],
                    current_area: str = area,
                    catalog: dict[str, CanonicalTopic] = catalog_by_slug,
                    semaphore: asyncio.Semaphore = alignment_semaphore,
                ) -> list[tuple[str, str, str]]:
                    try:
                        async with semaphore:
                            result = await provider.align_topics(
                                TopicAlignmentRequest(
                                    area=current_area,
                                    canonical_topics=list(catalog.values()),
                                    items=[
                                        TopicAlignmentItem(
                                            commitment_id=item.id,
                                            current_label=item.topic.label,
                                            plain_language=item.plain_language,
                                        )
                                        for item in chunk
                                    ],
                                )
                            )
                        expected_chunk_ids = {item.id for item in chunk}
                        mapped_chunk_ids = {
                            mapping.commitment_id for mapping in result.alignments
                        }
                        if (
                            mapped_chunk_ids != expected_chunk_ids
                            or len(result.alignments) != len(expected_chunk_ids)
                        ):
                            raise ValueError(f"Mapeamento incompleto para {current_area}")
                        chunk_alignments: list[tuple[str, str, str]] = []
                        for mapping in result.alignments:
                            slug = clean_slug(mapping.canonical_slug)
                            canonical = catalog.get(slug)
                            if canonical is None:
                                raise ValueError(f"Tema fora do catálogo: {slug}")
                            chunk_alignments.append(
                                (mapping.commitment_id, canonical.slug, canonical.label)
                            )
                        return chunk_alignments
                    except ValueError:
                        if len(chunk) <= 1:
                            raise
                        midpoint = len(chunk) // 2
                        left, right = await asyncio.gather(
                            map_chunk(chunk[:midpoint]),
                            map_chunk(chunk[midpoint:]),
                        )
                        return [*left, *right]

                chunks = [
                    commitments[offset : offset + 40]
                    for offset in range(0, len(commitments), 40)
                ]
                for chunk_result in await asyncio.gather(
                    *(map_chunk(chunk) for chunk in chunks)
                ):
                    result_alignments.extend(chunk_result)
            except Exception as exc:
                failures += 1
                failure_details.append(f"{area}: {type(exc).__name__}: {str(exc)[:240]}")
                continue
            expected_ids = {item.id for item in commitments}
            mapped_ids = {item[0] for item in result_alignments}
            if mapped_ids != expected_ids or len(result_alignments) != len(expected_ids):
                failures += 1
                failure_details.append(f"{area}: consolidação global incompleta ou duplicada")
                continue
        by_id = {item.id: item for item in commitments}
        for commitment_id, canonical_slug, canonical_label in result_alignments:
            commitment = by_id.get(commitment_id)
            if commitment is None:
                continue
            slug = clean_slug(canonical_slug)
            topic = session.scalar(select(Topic).where(Topic.area == area, Topic.slug == slug))
            if topic is None:
                topic = Topic(
                    area=area,
                    slug=slug,
                    label=canonical_label.strip()[:180],
                    sort_order=100,
                )
                session.add(topic)
                session.flush()
            if commitment.topic_id != topic.id:
                before = commitment.topic_id
                commitment.topic_id = topic.id
                session.add(
                    AuditEvent(
                        actor="codex-local-editor",
                        action="align_topic",
                        entity_type="commitment",
                        entity_id=commitment.id,
                        before_json=json.dumps({"topic_id": before}),
                        after_json=json.dumps({"topic_id": topic.id}),
                    )
                )
                aligned += 1
        session.commit()
        areas_processed += 1
    return {
        "areas": areas_processed,
        "aligned": aligned,
        "failures": failures,
        "failure_details": failure_details,
    }


def publish_extraction_version(
    session: Session,
    extraction_version: str = PROMPT_VERSION,
) -> dict[str, int]:
    """Troca a geração pública somente quando todos os planos possuem itens válidos."""
    current_plans = list(
        session.scalars(select(GovernmentPlan).where(GovernmentPlan.current.is_(True)))
    )
    missing_plans = [
        plan.id
        for plan in current_plans
        if not session.scalar(
            select(Commitment.id)
            .where(
                Commitment.plan_id == plan.id,
                Commitment.extraction_version == extraction_version,
                Commitment.citation_valid.is_(True),
            )
            .limit(1)
        )
    ]
    if missing_plans:
        raise ValueError(
            f"Versão {extraction_version} incompleta para {len(missing_plans)} planos"
        )

    topic_counts = session.execute(
        select(Topic.area, func.count(func.distinct(Commitment.topic_id)))
        .join(Commitment)
        .where(
            Commitment.extraction_version == extraction_version,
            Commitment.citation_valid.is_(True),
        )
        .group_by(Topic.area)
    ).all()
    unaligned_areas = [area for area, count in topic_counts if count > 24]
    if unaligned_areas:
        raise ValueError(
            "Áreas ainda não consolidadas: " + ", ".join(sorted(unaligned_areas))
        )

    previous = list(
        session.scalars(
            select(Commitment).where(
                Commitment.editorial_state == "approved",
                Commitment.extraction_version != extraction_version,
            )
        )
    )
    new_items = list(
        session.scalars(
            select(Commitment).where(Commitment.extraction_version == extraction_version)
        )
    )
    approved = 0
    for item in previous:
        item.editorial_state = "rejected"
    for item in new_items:
        if item.citation_valid:
            item.editorial_state = "approved"
            session.add(
                Review(
                    commitment_id=item.id,
                    editor="codex-exhaustive-release",
                    decision="approved",
                    note="Citação validada; publicação integral autorizada pelo usuário.",
                )
            )
            approved += 1
        else:
            item.editorial_state = "draft"
    session.add(
        AuditEvent(
            actor="codex-exhaustive-release",
            action="publish_extraction_version",
            entity_type="extraction_version",
            entity_id="00000000-0000-0000-0000-000000000000",
            before_json=json.dumps({"approved": len(previous)}),
            after_json=json.dumps(
                {"version": extraction_version, "approved": approved},
                ensure_ascii=False,
            ),
        )
    )
    session.commit()
    return {"superseded": len(previous), "approved": approved, "draft": len(new_items) - approved}
