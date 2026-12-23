"""PostgreSQL. Все значения передаются отдельно от текста SQL."""
from contextlib import contextmanager

from psycopg import errors, sql
from psycopg.rows import class_row

from psycopg.rows import dict_row
from .catalog import PgCatalog
from .domain import (Loan, Book, Copy, User, Reservation, ErrNotFound, ErrAlreadyExists,
                     ErrConflict, ErrInvalidInput)


@contextmanager
def translate():
    try:
        yield
    except errors.UniqueViolation as exc:
        raise ErrAlreadyExists("Запись уже существует") from exc
    except (errors.ForeignKeyViolation, errors.ExclusionViolation,
            errors.DeadlockDetected, errors.SerializationFailure) as exc:
        raise ErrConflict("Конфликт связанных записей") from exc
    except (errors.CheckViolation, errors.NotNullViolation, errors.DataError) as exc:
        raise ErrInvalidInput("Недопустимые данные") from exc


class Rows:
    # Идентификаторы заданы классами ниже. Клиент передаёт только значения.
    def __init__(self, db):
        self.db = db

    def query(self, statement, params, many=False):
        with self.db.cursor(row_factory=class_row(self.model)) as cur:
            cur.execute(sql.SQL(statement).format(table=sql.Identifier(self.table),
                                                 cols=sql.SQL(self.columns)), params)
            if many:
                return cur.fetchall()
            row = cur.fetchone()
            if row is None:
                raise ErrNotFound("Запись не найдена")
            return row

    def get_by_id(self, key):
        return self.query("SELECT {cols} FROM {table} WHERE id=%s", (key,))

    def list(self, limit, offset):
        if not 1 <= limit <= 100 or offset < 0:
            raise ErrInvalidInput("Ожидается limit 1–100 и offset от 0")
        return self.query("SELECT {cols} FROM {table} ORDER BY id LIMIT %s OFFSET %s",
                          (limit, offset), many=True)

    def delete(self, key):
        stmt = sql.SQL("DELETE FROM {} WHERE id=%s").format(sql.Identifier(self.table))
        if self.db.execute(stmt, (key,)).rowcount != 1:
            raise ErrNotFound("Запись не найдена")


class PgUsers(Rows):
    table, model = "users", User
    columns = "id,full_name,email,password_hash,role,status,created_at"

    def create(self, full_name, email, password_hash):
        return self.query("""INSERT INTO users(full_name,email,password_hash)
                           VALUES (%s,%s,%s) RETURNING {cols}""",
                          (full_name, email.strip().lower(), password_hash))

    def get_by_email(self, email):
        return self.query("SELECT {cols} FROM users WHERE email=%s", (email.strip().lower(),))


class PgBooks(Rows):
    table, model = "books", Book
    columns = "id,isbn,title,publication_year,description,created_at"

    def create(self, isbn, title, year=None, description=None):
        return self.query("""INSERT INTO books(isbn,title,publication_year,description)
                           VALUES (%s,%s,%s,%s) RETURNING {cols}""",
                          (isbn, title, year, description))

    def update(self, key, isbn, title, year, description):
        # Если UPDATE не затронул запись, RETURNING пуст и query выдаёт ErrNotFound.
        return self.query("""UPDATE books SET isbn=%s,title=%s,publication_year=%s,
                           description=%s WHERE id=%s RETURNING {cols}""",
                          (isbn, title, year, description, key))


class PgCopies(Rows):
    table, model = "book_copies", Copy
    columns = "id,book_id,inventory_code,status,acquired_at"

    def create(self, book_id, inventory_code):
        return self.query("""INSERT INTO book_copies(book_id,inventory_code)
                           VALUES (%s,%s) RETURNING {cols}""", (book_id, inventory_code))

    def lock(self, key):
        return self.query("SELECT {cols} FROM book_copies WHERE id=%s FOR UPDATE", (key,))


class PgReservations(Rows):
    table, model = "reservations", Reservation
    columns = "id,reader_id,copy_id,status,created_at,expires_at"

    def create(self, reader, copy, now, end):
        # Блокируем физический экземпляр, а не все книги с одним ISBN.
        current = PgCopies(self.db).lock(copy)
        if current.status != "available":
            raise ErrConflict("Экземпляр занят")
        item = self.query("""INSERT INTO reservations(reader_id,copy_id,created_at,expires_at)
                          VALUES (%s,%s,%s,%s) RETURNING {cols}""", (reader, copy, now, end))
        self.db.execute("UPDATE book_copies SET status='reserved' WHERE id=%s", (copy,))
        return item


    def for_reader(self, reader):
        return self.query("""SELECT {cols} FROM reservations WHERE reader_id=%s
                          ORDER BY created_at DESC,id""", (reader,), many=True)

    def expire(self, now):
        self.db.execute("""WITH stale AS (
            UPDATE reservations SET status='expired'
            WHERE status='active' AND expires_at <= %s RETURNING copy_id)
            UPDATE book_copies SET status='available'
            WHERE id IN (SELECT copy_id FROM stale) AND status='reserved'""", (now,))

    def finish(self, item, status):
        self.db.execute("SELECT id FROM book_copies WHERE id=%s FOR UPDATE", (item.copy_id,))
        try:
            updated = self.query("""UPDATE reservations SET status=%s
                                 WHERE id=%s AND status='active' RETURNING {cols}""",
                                 (status, item.id))
        except ErrNotFound as exc:
            raise ErrConflict("Бронь уже закрыта") from exc
        if status == "cancelled":
            self.db.execute("UPDATE book_copies SET status='available' WHERE id=%s", (item.copy_id,))
        return updated


class PgLoans(Rows):
    table, model = "loans", Loan
    columns = "id,reader_id,copy_id,issued_at,due_at,returned_at"

    def issue(self, reader, copy, now, due):
        item = self.query("""INSERT INTO loans(reader_id,copy_id,issued_at,due_at)
                          VALUES (%s,%s,%s,%s) RETURNING {cols}""", (reader, copy, now, due))
        self.db.execute("UPDATE book_copies SET status='loaned' WHERE id=%s", (copy,))
        return item

    def lock(self, key):
        return self.query("SELECT {cols} FROM loans WHERE id=%s FOR UPDATE", (key,))

    def close(self, item, now, damaged, fine):
        loan = self.query("UPDATE loans SET returned_at=%s WHERE id=%s RETURNING {cols}",
                          (now, item.id))
        self.db.execute("UPDATE book_copies SET status=%s WHERE id=%s",
                        ("damaged" if damaged else "available", item.copy_id))
        if fine:
            self.db.execute("INSERT INTO fines(reader_id,loan_id,amount) VALUES (%s,%s,%s)",
                            (item.reader_id, item.id, fine))
        return loan

    def for_reader(self, reader):
        return self.query("SELECT {cols} FROM loans WHERE reader_id=%s ORDER BY issued_at DESC,id",
                          (reader,), many=True)

    def amount(self, key):
        row = self.db.execute("SELECT amount FROM fines WHERE loan_id=%s", (key,)).fetchone()
        return row[0] if row else None

    def fines(self):
        with self.db.cursor(row_factory=dict_row) as cur:
            return cur.execute("""SELECT id,reader_id,loan_id,amount,status,created_at,paid_at
                               FROM fines ORDER BY created_at DESC,id""").fetchall()



class Unit:
    def __init__(self, db):
        self.users = PgUsers(db)
        self.books = PgBooks(db)
        self.copies = PgCopies(db)
        self.reservations = PgReservations(db)
        self.catalog = PgCatalog(db, self.copies)
        self.loans = PgLoans(db)


class Postgres:
    def __init__(self, pool):
        self.pool = pool

    @contextmanager
    def transaction(self):
        # Один сеанс для всех репозиториев. Ошибка откатывает всю операцию.
        with translate(), self.pool.connection() as db, db.transaction():
            yield Unit(db)
