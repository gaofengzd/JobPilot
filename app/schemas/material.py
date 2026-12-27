from uuid import UUID

from pydantic import Field

from app.schemas.common import Contract, NonEmptyText


class MaterialDraft(Contract):
    name: NonEmptyText = Field(max_length=160)
    content: NonEmptyText = Field(max_length=30000)


class MaterialSummary(Contract):
    id: UUID
    name: str


class MaterialQuery(Contract):
    skill: NonEmptyText = Field(max_length=120)
    context: str = Field(default="", max_length=400)


class MaterialHit(Contract):
    doc_id: UUID
    source: str
    chunk_id: str
    quote: str
    line: int


class MaterialResult(Contract):
    hits: list[MaterialHit]
    reranked: bool
