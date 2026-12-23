"""Связи книги с авторами, жанрами и физическими экземплярами."""
from psycopg.rows import dict_row
from .domain import Card, ErrNotFound


class PgCatalog:
    def __init__(self, db, copies):
        self.db = db
        self.copies = copies

    def reference(self, kind, value):
        statements = {
            "authors": "INSERT INTO authors(full_name) VALUES (%s) RETURNING id,full_name AS name",
            "genres": "INSERT INTO genres(name) VALUES (%s) RETURNING id,name",
        }
        with self.db.cursor(row_factory=dict_row) as cur:
            return cur.execute(statements[kind], (value,)).fetchone()

    def reference_by_id(self, kind, key):
        statements = {"authors": "SELECT id,full_name AS name FROM authors WHERE id=%s",
                      "genres": "SELECT id,name FROM genres WHERE id=%s"}
        with self.db.cursor(row_factory=dict_row) as cur:
            row = cur.execute(statements[kind], (key,)).fetchone()
            if row is None:
                raise ErrNotFound("Запись справочника не найдена")
            return row

    def references(self):
        with self.db.cursor(row_factory=dict_row) as cur:
            authors = cur.execute("SELECT id,full_name AS name FROM authors ORDER BY name,id")
            return dict(authors=authors.fetchall(),
                        genres=cur.execute("SELECT id,name FROM genres ORDER BY name,id").fetchall())

    def bind(self, key, authors, genres, code, new):
        if new:
            self.copies.create(key, code)
        else:
            self.db.execute("DELETE FROM book_authors WHERE book_id=%s", (key,))
            self.db.execute("DELETE FROM book_genres WHERE book_id=%s", (key,))
            # PUT изменяет основной инвентарный код, дополнительные копии сохраняются.
            self.db.execute("""UPDATE book_copies SET inventory_code=%s
                WHERE id=(SELECT id FROM book_copies WHERE book_id=%s
                          ORDER BY acquired_at,id LIMIT 1)""", (code, key))
        with self.db.cursor() as cur:
            cur.executemany("INSERT INTO book_authors(book_id,author_id) VALUES (%s,%s)",
                            [(key, a) for a in authors])
            cur.executemany("INSERT INTO book_genres(book_id,genre_id) VALUES (%s,%s)",
                            [(key, g) for g in genres])

    def card(self, book):
        authors = self.db.execute("""SELECT a.full_name FROM authors a JOIN book_authors ba
            ON a.id=ba.author_id WHERE ba.book_id=%s ORDER BY a.full_name""", (book.id,))
        genres = self.db.execute("""SELECT g.name FROM genres g JOIN book_genres bg
            ON g.id=bg.genre_id WHERE bg.book_id=%s ORDER BY g.name""", (book.id,))
        copies = self.copies.query("""SELECT {cols} FROM book_copies WHERE book_id=%s
                                  ORDER BY acquired_at,id""", (book.id,), many=True)
        return Card(book.id, book.isbn, book.title, book.publication_year, book.description,
                    [r[0] for r in authors], [r[0] for r in genres], copies)

    def search(self, limit, offset, q, genre, available):
        match = """ FROM books b
            WHERE (b.title ILIKE %(term)s OR b.isbn ILIKE %(term)s OR EXISTS (
                SELECT 1 FROM book_authors ba JOIN authors a ON a.id=ba.author_id
                WHERE ba.book_id=b.id AND a.full_name ILIKE %(term)s))
            AND (%(genre)s::text IS NULL OR EXISTS (SELECT 1 FROM book_genres bg
                JOIN genres g ON g.id=bg.genre_id WHERE bg.book_id=b.id AND g.name=%(genre)s))
            AND (NOT %(available)s OR EXISTS (SELECT 1 FROM book_copies c
                WHERE c.book_id=b.id AND c.status='available'))"""
        args = dict(term=f"%{q}%", genre=genre, available=available, limit=limit, offset=offset)
        total = self.db.execute("SELECT count(*)" + match, args).fetchone()[0]
        ids = self.db.execute("SELECT b.id" + match +
                              " ORDER BY b.title,b.id LIMIT %(limit)s OFFSET %(offset)s", args)
        return [r[0] for r in ids], total

    def remove_copies(self, key):
        # История выдач и броней защищена внешними ключами RESTRICT.
        self.db.execute("DELETE FROM book_copies WHERE book_id=%s", (key,))
