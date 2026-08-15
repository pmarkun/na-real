from __future__ import annotations

from typing import Protocol

from app.schemas import (
    CitationRepairBatch,
    CitationRepairRequest,
    ExtractionRequest,
    ExtractionResult,
    TopicAlignmentBatch,
    TopicAlignmentRequest,
)


class LlmProvider(Protocol):
    async def extract(self, request: ExtractionRequest) -> ExtractionResult: ...

    async def repair_citations(self, request: CitationRepairRequest) -> CitationRepairBatch: ...

    async def align_topics(self, request: TopicAlignmentRequest) -> TopicAlignmentBatch: ...
