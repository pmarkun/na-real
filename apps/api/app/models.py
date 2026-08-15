from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import Boolean, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def uuid_str() -> str:
    return str(uuid.uuid4())


def utcnow() -> datetime:
    return datetime.now(UTC)


class Election(Base):
    __tablename__ = "elections"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    year: Mapped[int] = mapped_column(Integer, unique=True, index=True)
    office: Mapped[str] = mapped_column(String(80), default="PRESIDENTE")
    scope: Mapped[str] = mapped_column(String(8), default="BR")
    status: Mapped[str] = mapped_column(String(32), default="active")
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class Candidate(Base):
    __tablename__ = "candidates"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    election_id: Mapped[str] = mapped_column(ForeignKey("elections.id", ondelete="CASCADE"))
    external_id: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    ballot_number: Mapped[str] = mapped_column(String(12))
    full_name: Mapped[str] = mapped_column(String(240))
    ballot_name: Mapped[str] = mapped_column(String(160))
    party_abbr: Mapped[str] = mapped_column(String(32))
    party_name: Mapped[str] = mapped_column(String(240))
    registration_status: Mapped[str] = mapped_column(String(120))
    photo_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    synced_at: Mapped[datetime] = mapped_column(default=utcnow)
    plans: Mapped[list[GovernmentPlan]] = relationship(back_populates="candidate")


class GovernmentPlan(Base):
    __tablename__ = "government_plans"
    __table_args__ = (UniqueConstraint("candidate_id", "sha256", name="uq_plan_candidate_hash"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    candidate_id: Mapped[str] = mapped_column(ForeignKey("candidates.id", ondelete="CASCADE"))
    version: Mapped[int] = mapped_column(Integer, default=1)
    source_url: Mapped[str] = mapped_column(String(1000))
    pdf_path: Mapped[str] = mapped_column(String(500))
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    extracted_text_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    page_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    current: Mapped[bool] = mapped_column(Boolean, default=True)
    synced_at: Mapped[datetime] = mapped_column(default=utcnow)
    candidate: Mapped[Candidate] = relationship(back_populates="plans")
    runs: Mapped[list[ProcessingRun]] = relationship(back_populates="plan")
    commitments: Mapped[list[Commitment]] = relationship(back_populates="plan")


class ProcessingRun(Base):
    __tablename__ = "processing_runs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    plan_id: Mapped[str] = mapped_column(ForeignKey("government_plans.id", ondelete="CASCADE"))
    provider: Mapped[str] = mapped_column(String(80))
    model: Mapped[str] = mapped_column(String(160))
    prompt_version: Mapped[str] = mapped_column(String(40))
    input_hash: Mapped[str] = mapped_column(String(64))
    output_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="running")
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    input_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    output_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(nullable=True)
    plan: Mapped[GovernmentPlan] = relationship(back_populates="runs")


class Topic(Base):
    __tablename__ = "topics"
    __table_args__ = (UniqueConstraint("area", "slug", name="uq_topic_area_slug"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    area: Mapped[str] = mapped_column(String(80), index=True)
    slug: Mapped[str] = mapped_column(String(120))
    label: Mapped[str] = mapped_column(String(180))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=100)


class Commitment(Base):
    __tablename__ = "commitments"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    plan_id: Mapped[str] = mapped_column(ForeignKey("government_plans.id", ondelete="CASCADE"))
    topic_id: Mapped[str] = mapped_column(ForeignKey("topics.id"))
    plain_language: Mapped[str] = mapped_column(Text)
    faithful_summary: Mapped[str] = mapped_column(Text)
    source_excerpt: Mapped[str] = mapped_column(Text)
    source_page_start: Mapped[int] = mapped_column(Integer)
    source_page_end: Mapped[int] = mapped_column(Integer)
    specificity: Mapped[str] = mapped_column(String(32))
    explicit_actions_json: Mapped[str] = mapped_column(Text, default="[]")
    explicit_targets_json: Mapped[str] = mapped_column(Text, default="[]")
    explicit_deadlines_json: Mapped[str] = mapped_column(Text, default="[]")
    explicit_costs_json: Mapped[str] = mapped_column(Text, default="[]")
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    citation_valid: Mapped[bool] = mapped_column(Boolean, default=False)
    editorial_state: Mapped[str] = mapped_column(String(32), default="draft", index=True)
    equivalent_group: Mapped[str | None] = mapped_column(String(80), nullable=True)
    extraction_version: Mapped[str] = mapped_column(
        String(80),
        default="legacy",
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)
    plan: Mapped[GovernmentPlan] = relationship(back_populates="commitments")
    topic: Mapped[Topic] = relationship()


class Review(Base):
    __tablename__ = "reviews"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    commitment_id: Mapped[str] = mapped_column(ForeignKey("commitments.id", ondelete="CASCADE"))
    editor: Mapped[str] = mapped_column(String(120))
    decision: Mapped[str] = mapped_column(String(32))
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class AuditEvent(Base):
    __tablename__ = "audit_events"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    actor: Mapped[str] = mapped_column(String(120))
    action: Mapped[str] = mapped_column(String(80))
    entity_type: Mapped[str] = mapped_column(String(80))
    entity_id: Mapped[str] = mapped_column(String(36))
    before_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    after_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
