"""Внешние модели определяют состав и имена полей JSON."""
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, SecretStr, Field, model_validator
from pydantic.alias_generators import to_camel


class DTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True,
                              from_attributes=True)


class Input(DTO):
    model_config = ConfigDict(extra="forbid", validate_by_name=False, validate_by_alias=True,
                              str_strip_whitespace=True)


class Name(Input):
    name: str = Field(min_length=1, max_length=160)


class GenreName(Input):
    name: str = Field(min_length=1, max_length=80)


class Ref(DTO):
    name: str
    id: UUID


class References(DTO):
    authors: list[Ref]
    genres: list[Ref]


class BookWrite(Input):
    isbn: str = Field(min_length=10, max_length=17, pattern=r"^[0-9][0-9 -]{8,15}[0-9X]$")
    title: str = Field(min_length=1, max_length=300)
    publication_year: int | None = Field(default=None, ge=1450, le=2100, strict=True)
    description: str | None = Field(default=None, max_length=5000)
    author_ids: list[UUID] = Field(min_length=1, max_length=50)
    genre_ids: list[UUID] = Field(min_length=1, max_length=50)
    inventory_code: str = Field(min_length=1, max_length=32)

    @model_validator(mode="after")
    def different_identifiers(self):
        # ISBN описывает издание, инвентарный код — отдельный экземпляр.
        isbn = self.isbn.replace("-", "").replace(" ", "")
        if len(isbn) not in (10, 13):
            raise ValueError("ISBN должен содержать 10 или 13 знаков")
        if self.inventory_code.replace("-", "").replace(" ", "").upper() == isbn:
            raise ValueError("Инвентарный код не должен совпадать с ISBN")
        return self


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


class Reserve(Input):
    copy_id: UUID
    hours: int = Field(default=48, ge=1, le=8760, strict=True)


class ReservationOut(DTO):
    id: UUID
    copy_id: UUID
    reader_id: UUID
    status: str
    created_at: datetime
    expires_at: datetime


class Issue(Input):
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


class LoginRequest(Input):
    # Пароль сопоставляем как есть, включая пробелы по краям.
    model_config = ConfigDict(str_strip_whitespace=False)
    email: EmailStr = Field(max_length=254)
    password: SecretStr = Field(min_length=8, max_length=128)


class RegisterRequest(LoginRequest):
    full_name: str = Field(min_length=2, max_length=160, pattern=r"^\S.*\S$")


class UserOut(DTO):
    id: UUID
    email: str
    full_name: str
    role: str
    status: str


class Token(DTO):
    access_token: str
    token_type: str = "Bearer"
    expires_in: int
