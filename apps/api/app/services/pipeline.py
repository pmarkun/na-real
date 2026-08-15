from __future__ import annotations

import hashlib
import json
import re
import time
from datetime import UTC, datetime

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import AuditEvent, Candidate, Commitment, GovernmentPlan, ProcessingRun, Topic
from app.providers.base import LlmProvider
from app.providers.gemini import PROMPT_VERSION
from app.providers.registry import get_provider
from app.schemas import (
    CitationRepairItem,
    CitationRepairRequest,
    ExtractionRequest,
    TopicAlignmentItem,
    TopicAlignmentRequest,
)
from app.services.extraction import citation_is_valid, extract_pdf, page_texts, text_sha256


def clean_slug(value: str) -> str:
    value = re.sub(r"[^a-z0-9_]+", "_", value.lower()).strip("_")
    return value[:120] or "tema_sem_nome"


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
        request = ExtractionRequest(
            plan_id=plan.id,
            candidate_name=candidate.ballot_name,
            pages_text=combined[:900_000],
            input_hash=input_hash,
        )
        result = await provider.extract(request)
        pages = page_texts(combined)
        session.execute(delete(Commitment).where(Commitment.plan_id == plan.id))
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
) -> dict[str, int]:
    query = select(Commitment).where(Commitment.citation_valid.is_(False))
    if plan_id is not None:
        query = query.where(Commitment.plan_id == plan_id)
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
                for item in items
            ],
        )
        result = await active_provider.repair_citations(request)
        by_id = {item.id: item for item in items}
        for repair in result.repairs:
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
        session.commit()
    return {"repaired": repaired, "unsupported": unsupported}


async def align_topics(
    session: Session,
    settings: Settings,
    only_area: str | None = None,
) -> dict[str, int]:
    provider = get_provider(settings)
    aligned = 0
    areas_processed = 0
    area_names = [only_area] if only_area else list(session.scalars(select(Topic.area).distinct()))
    failures = 0
    for area in area_names:
        if only_area is None:
            already_aligned = session.scalar(
                select(AuditEvent.id)
                .join(Commitment, AuditEvent.entity_id == Commitment.id)
                .join(Topic, Commitment.topic_id == Topic.id)
                .where(AuditEvent.action == "align_topic", Topic.area == area)
                .limit(1)
            )
            if already_aligned is not None:
                continue
        commitments = list(
            session.scalars(
                select(Commitment)
                .join(Topic)
                .where(Topic.area == area, Commitment.citation_valid.is_(True))
            ).unique()
        )
        if not commitments:
            continue
        if area == "visao_geral":
            result_alignments = [
                (item.id, "projeto_de_pais", "Projeto de país e princípios") for item in commitments
            ]
        else:
            try:
                result = await provider.align_topics(
                    TopicAlignmentRequest(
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
            except Exception:
                failures += 1
                continue
            result_alignments = [
                (
                    mapping.commitment_id,
                    mapping.canonical_slug,
                    mapping.canonical_label,
                )
                for mapping in result.alignments
            ]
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
    return {"areas": areas_processed, "aligned": aligned, "failures": failures}
