from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import (
    clear_session,
    enforce_login_rate_limit,
    password_matches,
    require_editor,
    set_session,
)
from app.config import get_settings
from app.db import get_db
from app.models import AuditEvent, Candidate, Commitment, GovernmentPlan, Review, Topic
from app.schemas import ReviewUpdate
from app.services.pipeline import stats
from app.taxonomy import AREAS

app = FastAPI(title="Na Real API", version="0.1.0")
settings = get_settings()
settings.media_dir.mkdir(parents=True, exist_ok=True)
app.mount("/media", StaticFiles(directory=settings.media_dir), name="media")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.app_base_url],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["*"],
)

web_dist = Path("apps/web/dist")
if web_dist.exists():
    app.mount("/assets", StaticFiles(directory=web_dist / "assets"), name="web-assets")

Db = Annotated[Session, Depends(get_db)]


class LoginBody(BaseModel):
    password: str


def candidate_dict(candidate: Candidate) -> dict[str, object]:
    current_plan = next((plan for plan in candidate.plans if plan.current), None)
    photo_path = candidate.photo_path.removeprefix("media/") if candidate.photo_path else None
    return {
        "id": candidate.id,
        "external_id": candidate.external_id,
        "ballot_number": candidate.ballot_number,
        "name": candidate.ballot_name,
        "full_name": candidate.full_name,
        "party": candidate.party_abbr,
        "registration_status": candidate.registration_status,
        "photo_url": f"/media/{photo_path}" if photo_path else None,
        "has_plan": current_plan is not None,
        "plan_id": current_plan.id if current_plan else None,
    }


@app.get("/api/health")
def health(db: Db) -> dict[str, object]:
    return {"status": "ok", "data": stats(db)}


@app.get("/api/elections/2026/candidates")
def candidates(db: Db) -> list[dict[str, object]]:
    query = select(Candidate).where(Candidate.active.is_(True)).order_by(Candidate.ballot_number)
    return [candidate_dict(item) for item in db.scalars(query).unique()]


@app.get("/api/areas")
def areas() -> list[dict[str, str | int]]:
    return AREAS


@app.get("/api/compare")
def compare(
    db: Db,
    candidate_ids: Annotated[list[str], Query()],
    area: str = "visao_geral",
    layer: str = "plain",
    differences_only: bool = False,
) -> dict[str, object]:
    unique_ids = list(dict.fromkeys(candidate_ids))
    if not 2 <= len(unique_ids) <= 4:
        raise HTTPException(status_code=422, detail="Selecione de 2 a 4 candidaturas")
    if area not in {str(item["slug"]) for item in AREAS}:
        raise HTTPException(status_code=422, detail="Área inválida")
    if layer not in {"plain", "faithful", "original"}:
        raise HTTPException(status_code=422, detail="Camada inválida")

    selected = list(db.scalars(select(Candidate).where(Candidate.id.in_(unique_ids))).unique())
    by_id = {item.id: item for item in selected}
    if len(by_id) != len(unique_ids):
        raise HTTPException(status_code=404, detail="Candidatura não encontrada")
    ordered_candidates = [by_id[item] for item in unique_ids]
    plans = {
        candidate.id: next((plan for plan in candidate.plans if plan.current), None)
        for candidate in ordered_candidates
    }
    plan_ids = [plan.id for plan in plans.values() if plan is not None]
    commitments = list(
        db.scalars(
            select(Commitment)
            .join(Topic)
            .where(
                Commitment.plan_id.in_(plan_ids),
                Commitment.editorial_state == "approved",
                Topic.area == area,
            )
            .order_by(Topic.sort_order, Topic.label)
        ).unique()
    )
    topic_rows: dict[str, dict[str, Any]] = {}
    plan_to_candidate = {plan.id: candidate_id for candidate_id, plan in plans.items() if plan}
    for item in commitments:
        row = topic_rows.setdefault(
            item.topic_id,
            {
                "topic_id": item.topic_id,
                "topic_slug": item.topic.slug,
                "topic_label": item.topic.label,
                "cells": {},
            },
        )
        candidate_id = plan_to_candidate[item.plan_id]
        text = {
            "plain": item.plain_language,
            "faithful": item.faithful_summary,
            "original": item.source_excerpt,
        }[layer]
        row["cells"].setdefault(candidate_id, []).append({
            "commitment_id": item.id,
            "text": text,
            "plain_language": item.plain_language,
            "faithful_summary": item.faithful_summary,
            "source_excerpt": item.source_excerpt,
            "page": item.source_page_start,
            "page_end": item.source_page_end,
            "specificity": item.specificity,
            "plan_id": item.plan_id,
        })
    rows = list(topic_rows.values())
    if differences_only:
        rows = [row for row in rows if len(row["cells"]) != len(unique_ids)]
    return {
        "area": area,
        "layer": layer,
        "candidates": [candidate_dict(item) for item in ordered_candidates],
        "rows": rows,
    }


@app.get("/api/plans/{plan_id}/document")
def plan_document(plan_id: str, db: Db) -> FileResponse:
    plan = db.get(GovernmentPlan, plan_id)
    if plan is None:
        raise HTTPException(status_code=404, detail="Plano não encontrado")
    path = settings.data_dir / plan.pdf_path
    if not path.exists():
        raise HTTPException(status_code=404, detail="PDF indisponível")
    return FileResponse(path, media_type="application/pdf", filename=f"plano-{plan_id}.pdf")


@app.get("/api/plans/{plan_id}/pages/{page}")
def plan_page(plan_id: str, page: int, db: Db) -> dict[str, object]:
    plan = db.get(GovernmentPlan, plan_id)
    if plan is None or page < 1 or (plan.page_count and page > plan.page_count):
        raise HTTPException(status_code=404, detail="Página não encontrada")
    return {
        "plan_id": plan_id,
        "page": page,
        "document_url": f"/api/plans/{plan_id}/document#page={page}",
    }


@app.post("/api/admin/login")
def login(body: LoginBody, request: Request, response: Response) -> dict[str, bool]:
    client_key = request.client.host if request.client else "unknown"
    enforce_login_rate_limit(client_key)
    if not password_matches(body.password, settings.admin_password):
        raise HTTPException(status_code=401, detail="Senha inválida")
    set_session(response, settings)
    return {"authenticated": True}


@app.post("/api/admin/logout")
def logout(response: Response) -> dict[str, bool]:
    clear_session(response)
    return {"authenticated": False}


@app.get("/api/admin/session")
def admin_session(request: Request) -> dict[str, object]:
    editor = require_editor(request, settings)
    return {"authenticated": True, "editor": editor}


@app.get("/api/admin/commitments")
def admin_commitments(
    request: Request,
    db: Db,
    state: str | None = None,
    area: str | None = None,
) -> list[dict[str, object]]:
    require_editor(request, settings)
    query = select(Commitment).join(Topic).join(GovernmentPlan).join(Candidate)
    if state:
        query = query.where(Commitment.editorial_state == state)
    if area:
        query = query.where(Topic.area == area)
    items = list(db.scalars(query.order_by(Commitment.confidence.desc())).unique())
    return [
        {
            "id": item.id,
            "candidate": item.plan.candidate.ballot_name,
            "party": item.plan.candidate.party_abbr,
            "area": item.topic.area,
            "topic_id": item.topic_id,
            "topic": item.topic.label,
            "plain_language": item.plain_language,
            "faithful_summary": item.faithful_summary,
            "source_excerpt": item.source_excerpt,
            "page": item.source_page_start,
            "page_end": item.source_page_end,
            "plan_id": item.plan_id,
            "specificity": item.specificity,
            "confidence": item.confidence,
            "citation_valid": item.citation_valid,
            "editorial_state": item.editorial_state,
        }
        for item in items
    ]


@app.patch("/api/admin/commitments/{commitment_id}")
def review_commitment(
    commitment_id: str,
    body: ReviewUpdate,
    request: Request,
    db: Db,
) -> dict[str, object]:
    editor = require_editor(request, settings)
    item = db.get(Commitment, commitment_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Compromisso não encontrado")
    if body.decision == "approved" and not item.citation_valid:
        raise HTTPException(status_code=422, detail="Citação inválida impede aprovação")
    before = {
        "plain_language": item.plain_language,
        "faithful_summary": item.faithful_summary,
        "topic_id": item.topic_id,
        "editorial_state": item.editorial_state,
    }
    if body.plain_language is not None:
        item.plain_language = body.plain_language
    if body.faithful_summary is not None:
        item.faithful_summary = body.faithful_summary
    if body.topic_id is not None:
        if db.get(Topic, body.topic_id) is None:
            raise HTTPException(status_code=422, detail="Tema inválido")
        item.topic_id = body.topic_id
    item.editorial_state = body.decision
    after = {
        "plain_language": item.plain_language,
        "faithful_summary": item.faithful_summary,
        "topic_id": item.topic_id,
        "editorial_state": item.editorial_state,
    }
    db.add(Review(commitment_id=item.id, editor=editor, decision=body.decision, note=body.note))
    db.add(
        AuditEvent(
            actor=editor,
            action="review",
            entity_type="commitment",
            entity_id=item.id,
            before_json=json.dumps(before, ensure_ascii=False),
            after_json=json.dumps(after, ensure_ascii=False),
        )
    )
    db.commit()
    return {"id": item.id, "editorial_state": item.editorial_state}


if web_dist.exists():

    @app.get("/{full_path:path}", include_in_schema=False)
    def web_application(full_path: str) -> FileResponse:
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Rota não encontrada")
        return FileResponse(web_dist / "index.html", media_type="text/html")
