"""Модели хранилища и ошибки, не зависящие от HTTP и от драйвера БД."""
from dataclasses import dataclass, field
from datetime import date, datetime
from uuid import UUID


class DomainError(Exception):
    pass


class ErrNotFound(DomainError):
    pass


class ErrAlreadyExists(DomainError):
    pass


class ErrConflict(DomainError):
    pass


class ErrInvalidInput(DomainError):
    pass


@dataclass(frozen=True)
class User:
    id: UUID
    email: str
    full_name: str
    password_hash: str = field(repr=False)
    role: str
    status: str
    created_at: datetime


@dataclass(frozen=True)
class Book:
    id: UUID
    isbn: str
    title: str
    publication_year: int | None
    description: str | None
    created_at: datetime


@dataclass(frozen=True)
class Copy:
    id: UUID
    book_id: UUID
    inventory_code: str
    status: str
    acquired_at: date


@dataclass(frozen=True)
class Reservation:
    id: UUID
    reader_id: UUID
    copy_id: UUID
    status: str
    created_at: datetime
    expires_at: datetime


@dataclass(frozen=True)
class Loan:
    id: UUID
    reader_id: UUID
    copy_id: UUID
    issued_at: datetime
    due_at: datetime
    returned_at: datetime | None


@dataclass(frozen=True)
class Card:
    id: UUID
    isbn: str
    title: str
    publication_year: int | None
    description: str | None
    authors: list[str]
    genres: list[str]
    copies: list[Copy]

    @property
    def available_copies(self):
        return sum(c.status == "available" for c in self.copies)

    @property
    def total_copies(self):
        return len(self.copies)


class ErrUnauthorized(DomainError):
    pass


class ErrForbidden(DomainError):
    pass
