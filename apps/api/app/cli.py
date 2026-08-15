from __future__ import annotations

import asyncio
import json
from collections.abc import Callable

import typer
from alembic.config import Config
from sqlalchemy import select

from alembic import command
from app.config import get_settings
from app.db import SessionLocal
from app.models import AuditEvent, Candidate, Commitment, GovernmentPlan, Review
from app.providers.gemini import PROMPT_VERSION
from app.providers.registry import get_provider
from app.schemas import ExtractionRequest
from app.services.extraction import citation_is_valid, page_texts
from app.services.pipeline import (
    align_topics as align_topics_service,
)
from app.services.pipeline import (
    preview_plan_extraction,
    process_pending,
    publish_extraction_version,
    repair_invalid_citations,
    stats,
)
from app.services.tse import sync_tse as sync_tse_service

cli = typer.Typer(no_args_is_help=True)


def extraction_progress(candidate: str) -> Callable[[int, int, int, int, int], None]:
    def report(completed: int, total: int, start: int, end: int, count: int) -> None:
        typer.echo(
            f"[{candidate}] lote {completed}/{total} · páginas {start}-{end} · {count} itens",
            err=True,
        )

    return report


def ensure_database() -> None:
    settings = get_settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    config = Config("apps/api/alembic.ini")
    command.upgrade(config, "head")


@cli.command("sync-tse")
def sync_tse_command() -> None:
    """Sincroniza candidaturas, fotos e planos presidenciais do TSE."""
    ensure_database()
    with SessionLocal() as session:
        result = asyncio.run(sync_tse_service(session, get_settings()))
    typer.echo(json.dumps(result, ensure_ascii=False))


@cli.command("parse-plans")
def parse_plans(limit: int | None = typer.Option(default=None, min=1)) -> None:
    """Extrai e analisa planos atuais ainda não processados."""
    ensure_database()
    with SessionLocal() as session:
        result = asyncio.run(process_pending(session, get_settings(), limit))
        result.update(stats(session))
    typer.echo(json.dumps(result, ensure_ascii=False))


@cli.command("preview-plan")
def preview_plan(candidate: str = typer.Option(default="LULA", help="Nome de urna exato")) -> None:
    """Extrai um plano em lotes sem alterar o conteúdo publicado."""
    ensure_database()
    with SessionLocal() as session:
        selected = session.scalar(select(Candidate).where(Candidate.ballot_name == candidate))
        if selected is None:
            raise typer.BadParameter(f"Candidatura não encontrada: {candidate}")
        plan = session.scalar(
            select(GovernmentPlan).where(
                GovernmentPlan.candidate_id == selected.id,
                GovernmentPlan.current.is_(True),
            )
        )
        if plan is None:
            raise typer.BadParameter(f"Plano atual não encontrado para: {candidate}")
        result = asyncio.run(
            preview_plan_extraction(
                session,
                get_settings(),
                plan,
                progress=extraction_progress(selected.ballot_name),
            )
        )
    typer.echo(json.dumps(result, ensure_ascii=False))


@cli.command("preview-all")
def preview_all() -> None:
    """Gera prévias retomáveis para todos os planos atuais."""
    ensure_database()
    results: list[dict[str, object]] = []
    failures: list[dict[str, str]] = []
    with SessionLocal() as session:
        plans = list(
            session.scalars(
                select(GovernmentPlan)
                .join(Candidate)
                .where(GovernmentPlan.current.is_(True))
                .order_by(Candidate.ballot_number)
            )
        )
        for plan in plans:
            candidate = session.get(Candidate, plan.candidate_id)
            if candidate is None:
                continue
            typer.echo(f"Iniciando {candidate.ballot_name}", err=True)
            try:
                result = asyncio.run(
                    preview_plan_extraction(
                        session,
                        get_settings(),
                        plan,
                        progress=extraction_progress(candidate.ballot_name),
                    )
                )
                results.append(result)
            except Exception as exc:
                failures.append({"candidate": candidate.ballot_name, "error": str(exc)[:500]})
    typer.echo(json.dumps({"results": results, "failures": failures}, ensure_ascii=False))
    if failures:
        raise typer.Exit(code=1)


@cli.command("approve-valid")
def approve_valid() -> None:
    """Aprova em lote apenas itens com citação validada, registrando auditoria."""
    ensure_database()
    approved = 0
    with SessionLocal() as session:
        items = list(
            session.scalars(
                select(Commitment).where(
                    Commitment.citation_valid.is_(True),
                    Commitment.editorial_state == "in_review",
                )
            )
        )
        for item in items:
            item.editorial_state = "approved"
            session.add(
                Review(
                    commitment_id=item.id,
                    editor="codex-local-review",
                    decision="approved",
                    note="Citação literal validada; revisão local inicial.",
                )
            )
            session.add(
                AuditEvent(
                    actor="codex-local-review",
                    action="approve",
                    entity_type="commitment",
                    entity_id=item.id,
                    before_json='{"editorial_state":"in_review"}',
                    after_json='{"editorial_state":"approved"}',
                )
            )
            approved += 1
        session.commit()
    typer.echo(json.dumps({"approved": approved}, ensure_ascii=False))


@cli.command("revalidate-citations")
def revalidate_citations() -> None:
    """Revalida todas as citações contra o texto extraído da versão do plano."""
    ensure_database()
    settings = get_settings()
    valid = 0
    invalid = 0
    with SessionLocal() as session:
        for item in session.scalars(select(Commitment)):
            extracted_path = item.plan.extracted_text_path
            if not extracted_path:
                item.citation_valid = False
                invalid += 1
                continue
            text = (settings.data_dir / extracted_path).read_text(encoding="utf-8")
            item.citation_valid = citation_is_valid(
                item.source_excerpt,
                item.source_page_start,
                item.source_page_end,
                page_texts(text),
            )
            if item.citation_valid:
                if item.editorial_state == "draft":
                    item.editorial_state = "in_review"
                valid += 1
            else:
                item.editorial_state = "draft"
                invalid += 1
        session.commit()
    typer.echo(json.dumps({"valid": valid, "invalid": invalid}, ensure_ascii=False))


@cli.command("repair-citations")
def repair_citations() -> None:
    """Tenta substituir paráfrases por citações literais verificáveis."""
    ensure_database()
    with SessionLocal() as session:
        result = asyncio.run(repair_invalid_citations(session, get_settings()))
    typer.echo(json.dumps(result, ensure_ascii=False))


@cli.command("align-topics")
def align_topics_command(area: str | None = None, version: str | None = None) -> None:
    """Agrupa propostas equivalentes em temas canônicos por área."""
    ensure_database()
    with SessionLocal() as session:
        result = asyncio.run(
            align_topics_service(
                session,
                get_settings(),
                only_area=area,
                extraction_version=version,
            )
        )
    typer.echo(json.dumps(result, ensure_ascii=False))


@cli.command("release-extraction")
def release_extraction(version: str = PROMPT_VERSION) -> None:
    """Alinha e publica atomicamente uma geração completa de compromissos."""
    ensure_database()
    with SessionLocal() as session:
        alignment = asyncio.run(
            align_topics_service(
                session,
                get_settings(),
                extraction_version=version,
            )
        )
        if alignment["failures"]:
            typer.echo(json.dumps({"alignment": alignment}, ensure_ascii=False))
            raise typer.Exit(code=1)
        publication = publish_extraction_version(session, version)
    typer.echo(
        json.dumps(
            {"version": version, "alignment": alignment, "publication": publication},
            ensure_ascii=False,
        )
    )


@cli.command("publish-extraction")
def publish_extraction(version: str = PROMPT_VERSION) -> None:
    """Publica uma geração já alinhada, preservando todas as travas atômicas."""
    ensure_database()
    with SessionLocal() as session:
        publication = publish_extraction_version(session, version)
    typer.echo(json.dumps({"version": version, "publication": publication}, ensure_ascii=False))


@cli.command("stats")
def show_stats() -> None:
    ensure_database()
    with SessionLocal() as session:
        typer.echo(json.dumps(stats(session), ensure_ascii=False))


@cli.command("smoke-gemini")
def smoke_gemini() -> None:
    """Valida chave e saída estruturada com uma entrada mínima."""
    provider = get_provider(get_settings())
    request = ExtractionRequest(
        plan_id="smoke",
        candidate_name="Candidatura de teste",
        input_hash="smoke",
        pages_text=(
            "[PÁGINA 1]\nO governo ampliará a atenção básica do SUS por meio da abertura "
            "de novas unidades de saúde."
        ),
        focal_page_start=1,
        focal_page_end=1,
    )
    result = asyncio.run(provider.extract(request))
    typer.echo(json.dumps({"commitments": len(result.batch.commitments)}, ensure_ascii=False))
