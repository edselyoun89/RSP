"""Локальное администрирование. Публичный API не может назначить роль."""
import argparse
import psycopg
from .config import Settings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("email")
    args = parser.parse_args()
    with psycopg.connect(**Settings.load().connection) as db:
        row = db.execute("UPDATE users SET role='librarian' WHERE email=%s RETURNING id",
                         (args.email.strip().lower(),)).fetchone()
        if not row:
            parser.error("Сначала зарегистрируйте читателя")
        print("Role changed. Log in again.")


if __name__ == "__main__":
    main()
