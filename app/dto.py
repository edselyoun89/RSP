"""Внешние модели определяют состав и имена полей JSON."""
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class DTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True,
                              from_attributes=True)


class Name(DTO):
    name: str


class Ref(Name):
    id: UUID


class References(DTO):
    authors: list[Ref]
    genres: list[Ref]


class BookWrite(DTO):
    isbn: str
    title: str
    publication_year: int | None = None
    description: str | None = None
    author_ids: list[UUID]
    genre_ids: list[UUID]
    inventory_code: str


class CopyOut(DTO):
    id: UUID
    inventory_code: str
    status: str


class BookOut(DTO):
    id: UUID
    isbn: str
    title: str
    publication_year: int | None
    description: str | None
    authors: list[str]
    genres: list[str]
    copies: list[CopyOut]
    available_copies: int
    total_copies: int


class Page(DTO):
    items: list[BookOut]
    total: int
    limit: int
    offset: int


class Reserve(DTO):
    reader_id: UUID
    copy_id: UUID
    hours: int = 48


class ReservationOut(DTO):
    id: UUID
    copy_id: UUID
    reader_id: UUID
    status: str
    created_at: datetime
    expires_at: datetime


class Issue(DTO):
    reader_id: UUID
    copy_id: UUID
    reservation_id: UUID | None = None


class LoanOut(DTO):
    id: UUID
    reader_id: UUID
    copy_id: UUID
    status: str
    issued_at: datetime
    due_at: datetime
    returned_at: datetime | None
    fine_amount: float | None


class FineOut(DTO):
    id: UUID
    reader_id: UUID
    loan_id: UUID
    amount: float
    status: str
    created_at: datetime
    paid_at: datetime | None
