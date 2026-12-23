"""Интерфейсы хранилища. Границу транзакции задаёт вызывающий сервис."""
from datetime import datetime
from typing import ContextManager, Protocol, TypeVar
from uuid import UUID

from .domain import Book, Copy, Reservation, User

T = TypeVar("T")


class Records(Protocol[T]):
    def get_by_id(self, key: UUID) -> T: ...
    def list(self, limit: int, offset: int) -> list[T]: ...
    def delete(self, key: UUID) -> None: ...


class Users(Records[User], Protocol):
    def create(self, full_name: str, email: str, password_hash: str) -> User: ...
    def get_by_email(self, email: str) -> User: ...


class Books(Records[Book], Protocol):
    def create(self, isbn: str, title: str, year=None, description=None) -> Book: ...
    def update(self, key: UUID, isbn: str, title: str, year, description) -> Book: ...


class Copies(Records[Copy], Protocol):
    def create(self, book_id: UUID, inventory_code: str) -> Copy: ...
    def lock(self, key: UUID) -> Copy: ...


class Reservations(Protocol):
    def create(self, reader: UUID, copy: UUID, now: datetime, end: datetime) -> Reservation: ...
    def get_by_id(self, key: UUID) -> Reservation: ...


class Repositories(Protocol):
    users: Users
    books: Books
    copies: Copies
    reservations: Reservations


class Store(Protocol):
    def transaction(self) -> ContextManager[Repositories]: ...
