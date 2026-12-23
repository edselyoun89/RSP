"""Сценарии библиотеки. Время и хранилище передаются при создании сервиса."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from .domain import ErrConflict, ErrInvalidInput, ErrForbidden
from .ports import Store


def utcnow():
    return datetime.now(timezone.utc)


def fine_for(due, returned):
    late = max(0, (returned.date() - due.date()).days)
    return Decimal("50.00") * late


class Library:
    def __init__(self, store: Store, clock=utcnow):
        self.store, self.clock = store, clock

    def reference(self, kind, name):
        with self.store.transaction() as r:
            return r.catalog.reference(kind, name)

    def reference_by_id(self, kind, key):
        with self.store.transaction() as r:
            return r.catalog.reference_by_id(kind, key)

    def profile(self, key, actor):
        if actor.role != "librarian" and actor.id != key:
            raise ErrForbidden("Это профиль другого читателя")
        with self.store.transaction() as r:
            return r.users.get_by_id(key)

    def loan(self, key, actor):
        with self.store.transaction() as r:
            item = r.loans.get_by_id(key)
            if actor.role != "librarian" and item.reader_id != actor.id:
                raise ErrForbidden("Это выдача другого читателя")
            return self.loan_info(item, r.loans.amount(key))

    def references(self):
        with self.store.transaction() as r:
            return r.catalog.references()

    def save_book(self, key=None, *, isbn, title, author_ids, genre_ids, inventory_code,
                  publication_year=None, description=None):
        with self.store.transaction() as r:
            values = isbn, title, publication_year, description
            book = r.books.create(*values) if key is None else r.books.update(key, *values)
            r.catalog.bind(book.id, author_ids, genre_ids, inventory_code, key is None)
            return r.catalog.card(book)

    def book(self, key):
        with self.store.transaction() as r:
            r.reservations.expire(self.clock())
            return r.catalog.card(r.books.get_by_id(key))

    def search(self, limit, offset, q, genre, available):
        with self.store.transaction() as r:
            r.reservations.expire(self.clock())
            ids, total = r.catalog.search(limit, offset, q, genre, available)
            items = [r.catalog.card(r.books.get_by_id(key)) for key in ids]
            return dict(items=items, total=total, limit=limit, offset=offset)

    def delete_book(self, key):
        with self.store.transaction() as r:
            r.catalog.remove_copies(key)
            r.books.delete(key)

    def reserve(self, reader, copy, hours=48):
        if not 1 <= hours <= 48:
            raise ErrInvalidInput("Бронь действует от 1 до 48 часов")
        with self.store.transaction() as r:
            user = r.users.get_by_id(reader)
            if user.status != "active" or user.role != "reader":
                raise ErrInvalidInput("Нужен активный читатель")
            now = self.clock()
            r.reservations.expire(now)
            return r.reservations.create(reader, copy, now, now + timedelta(hours=hours))

    def reservation(self, key, actor, cancel=False):
        with self.store.transaction() as r:
            r.reservations.expire(self.clock())
            item = r.reservations.get_by_id(key)
            if actor.role != "librarian" and item.reader_id != actor.id:
                raise ErrForbidden("Это бронь другого читателя")
            if cancel:
                if item.status != "active":
                    raise ErrConflict("Бронь уже закрыта")
                return r.reservations.finish(item, "cancelled")
            return item

    def my_reservations(self, reader):
        with self.store.transaction() as r:
            r.reservations.expire(self.clock())
            return r.reservations.for_reader(reader)

    def issue(self, reader_id, copy_id, reservation_id=None):
        with self.store.transaction() as r:
            user = r.users.get_by_id(reader_id)
            if user.status != "active" or user.role != "reader":
                raise ErrInvalidInput("Нужен активный читатель")
            now = self.clock()
            r.reservations.expire(now)
            copy = r.copies.lock(copy_id)
            if reservation_id:
                item = r.reservations.get_by_id(reservation_id)
                if (item.reader_id, item.copy_id) != (reader_id, copy_id):
                    raise ErrInvalidInput("Бронь относится к другому читателю или экземпляру")
                if item.status != "active" or copy.status != "reserved":
                    raise ErrConflict("Бронь уже закрыта")
                r.reservations.finish(item, "fulfilled")
            elif copy.status != "available":
                raise ErrConflict("Экземпляр недоступен")
            loan = r.loans.issue(reader_id, copy_id, now, now + timedelta(days=30))
            return self.loan_info(loan)

    def loan_info(self, loan, fine=None):
        status = "returned" if loan.returned_at else "overdue" if self.clock() > loan.due_at else "active"
        return dict(**vars(loan), status=status, fine_amount=fine)

    def my_loans(self, reader):
        with self.store.transaction() as r:
            return [self.loan_info(row, r.loans.amount(row.id)) for row in r.loans.for_reader(reader)]

    def give_back(self, key, damaged=False):
        with self.store.transaction() as r:
            item = r.loans.lock(key)
            if item.returned_at:
                raise ErrConflict("Книга уже возвращена")
            now = self.clock()
            fine = fine_for(item.due_at, now)
            loan = r.loans.close(item, now, damaged, fine)
            return self.loan_info(loan, fine)

    def fines(self):
        with self.store.transaction() as r:
            return r.loans.fines()
