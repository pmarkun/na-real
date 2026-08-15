from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.taxonomy import AREA_SLUGS

Specificity = Literal["detailed", "general_mention", "principle"]
TemporalBasis = Literal["future", "ongoing", "past_only", "unclear"]


class ExtractedCommitment(BaseModel):
    area: str
    suggested_topic: str
    topic_label: str
    plain_language: str
    faithful_summary: str
    source_excerpt: str
    source_page_start: int = Field(ge=1)
    source_page_end: int = Field(ge=1)
    specificity: Specificity
    temporal_basis: TemporalBasis
    temporal_signal: str
    explicit_actions: list[str] = Field(min_length=1, max_length=1)
    explicit_targets: list[str] = Field(default_factory=list)
    explicit_deadlines: list[str] = Field(default_factory=list)
    explicit_costs: list[str] = Field(default_factory=list)
    confidence: float

    @field_validator("area")
    @classmethod
    def valid_area(cls, value: str) -> str:
        if value not in AREA_SLUGS:
            raise ValueError(f"Área desconhecida: {value}")
        return value

    @field_validator("source_page_end")
    @classmethod
    def valid_page_range(cls, value: int, info: object) -> int:
        data = getattr(info, "data", {})
        start = data.get("source_page_start")
        if start and value < start:
            raise ValueError("source_page_end deve ser >= source_page_start")
        return value


class ExtractionBatch(BaseModel):
    commitments: list[ExtractedCommitment] = Field(max_length=4096)


class ExtractionRequest(BaseModel):
    plan_id: str
    candidate_name: str
    pages_text: str
    input_hash: str
    focal_page_start: int = Field(default=1, ge=1)
    focal_page_end: int = Field(default=1, ge=1)

    @field_validator("focal_page_end")
    @classmethod
    def valid_focal_page_range(cls, value: int, info: object) -> int:
        data = getattr(info, "data", {})
        start = data.get("focal_page_start")
        if start and value < start:
            raise ValueError("focal_page_end deve ser >= focal_page_start")
        return value


class ExtractionResult(BaseModel):
    batch: ExtractionBatch
    input_tokens: int | None = None
    output_tokens: int | None = None
    raw_json: str


class CitationRepairItem(BaseModel):
    commitment_id: str
    plain_language: str
    faithful_summary: str
    page_number: int
    page_text: str


class CitationRepairRequest(BaseModel):
    candidate_name: str
    items: list[CitationRepairItem]


class CitationRepair(BaseModel):
    commitment_id: str
    supported: bool
    source_excerpt: str
    source_page: int = Field(ge=1)


class CitationRepairBatch(BaseModel):
    repairs: list[CitationRepair]


class TopicAlignmentItem(BaseModel):
    commitment_id: str
    current_label: str
    plain_language: str


class CanonicalTopic(BaseModel):
    slug: str
    label: str


class TopicCatalogRequest(BaseModel):
    area: str
    items: list[TopicAlignmentItem]


class TopicCatalog(BaseModel):
    topics: list[CanonicalTopic] = Field(min_length=1, max_length=24)


class TopicAlignmentRequest(BaseModel):
    area: str
    items: list[TopicAlignmentItem]
    canonical_topics: list[CanonicalTopic] = Field(min_length=1)


class TopicAlignment(BaseModel):
    commitment_id: str
    canonical_slug: str
    canonical_label: str


class TopicAlignmentBatch(BaseModel):
    alignments: list[TopicAlignment]


class ReviewUpdate(BaseModel):
    plain_language: str | None = Field(default=None, min_length=10, max_length=600)
    faithful_summary: str | None = Field(default=None, min_length=10, max_length=900)
    topic_id: str | None = None
    decision: Literal["approved", "rejected", "in_review"]
    note: str | None = Field(default=None, max_length=1000)
