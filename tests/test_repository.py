from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from app.domain import ErrNotFound, ErrAlreadyExists, ErrConflict, ErrInvalidInput


def test_create_read(store):
    with store.transaction() as r:
        user = r.users.create("Лев", "lev@example.org", "test-hash")
        assert user.created_at and user.id and r.users.get_by_id(user.id) == user
        assert r.users.get_by_email("LEV@example.org") == user
        assert "test-hash" not in repr(user)


def test_missing(store):
    with pytest.raises(ErrNotFound), store.transaction() as r:
        r.books.get_by_id(uuid4())


def test_duplicate_rollback(store):
    with pytest.raises(ErrAlreadyExists), store.transaction() as r:
        r.users.create("Вера", "vera@example.org", "hash")
        r.users.create("Вера", "vera@example.org", "hash")
    with pytest.raises(ErrNotFound), store.transaction() as r:
        r.users.get_by_email("vera@example.org")


def test_pagination(store):
    with store.transaction() as r:
        for i in range(4):
            r.books.create(f"page{i}", f"Том {i}")
        assert r.books.list(2, 0) + r.books.list(2, 2) == r.books.list(4, 0)
        assert len(r.books.list(2, 0)) == 2
        with pytest.raises(ErrInvalidInput):
            r.books.list(101, 0)


def test_update_delete(store):
    with store.transaction() as r:
        key = r.books.create("old", "Том").id
        assert r.books.update(key, "new", "Новая книга", 2021, None).title == "Новая книга"
        r.books.delete(key)
        with pytest.raises(ErrNotFound):
            r.books.get_by_id(key)
        with pytest.raises(ErrNotFound):
            r.books.update(key, "old", "Том", 2021, None)
        with pytest.raises(ErrNotFound):
            r.books.delete(key)


def test_email_is_literal(store):
    with pytest.raises(ErrNotFound), store.transaction() as r:
        r.users.create("Роман", "roman@example.org", "hash")
        r.users.get_by_email("' OR '1'='1")


def test_foreign_key(store):
    with pytest.raises(ErrConflict), store.transaction() as r:
        r.copies.create(uuid4(), "ORPHAN")


def test_check_constraint(store):
    with pytest.raises(ErrInvalidInput), store.transaction() as r:
        r.books.create("bad-year", "Том", 1200)


def test_same_copy_race(store):
    with store.transaction() as r:
        book = r.books.create("race", "Параллельное программирование")
        copy = r.copies.create(book.id, "RACE")
        user = r.users.create("Иван", "ivan@example.org", "hash")

    def book_once(_):
        now = datetime.now(timezone.utc)
        try:
            with store.transaction() as r:
                r.reservations.create(user.id, copy.id, now, now + timedelta(hours=48))
                return "created"
        except ErrConflict:
            return "busy"

    with ThreadPoolExecutor(max_workers=2) as workers:
        assert sorted(workers.map(book_once, range(2))) == ["busy", "created"]
