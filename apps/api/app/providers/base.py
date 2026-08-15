from __future__ import annotations

from typing import Protocol

from app.schemas import (
    CitationRepairBatch,
    CitationRepairRequest,
    ExtractionRequest,
    ExtractionResult,
    TopicAlignmentBatch,
    TopicAlignmentRequest,
    TopicCatalog,
    TopicCatalogRequest,
)


class LlmProvider(Protocol):
    async def extract(self, request: ExtractionRequest) -> ExtractionResult: ...

    async def repair_citations(self, request: CitationRepairRequest) -> CitationRepairBatch: ...

    async def build_topic_catalog(self, request: TopicCatalogRequest) -> TopicCatalog: ...

    async def align_topics(self, request: TopicAlignmentRequest) -> TopicAlignmentBatch: ...
