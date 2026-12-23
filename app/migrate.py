"""Транзакционная миграция варианта 18. Откат запускается явно."""
import argparse
from hashlib import sha256
from pathlib import Path
import psycopg

from .config import Settings

ROOT = Path(__file__).resolve().parents[1] / "migrations"


def migrate(db, direction):
    up = (ROOT / "000001_init_schema.up.sql").read_text(encoding="utf-8")
    digest = sha256(up.encode()).hexdigest()
    with db.transaction():
        db.execute("SELECT pg_advisory_xact_lock(180005)")
        db.execute("""CREATE TABLE IF NOT EXISTS schema_migrations (
                   version integer PRIMARY KEY, checksum text NOT NULL,
                   applied_at timestamptz NOT NULL DEFAULT now())""")
        row = db.execute("SELECT checksum FROM schema_migrations WHERE version=1").fetchone()
        if row and row[0] != digest:
            raise RuntimeError("Applied migration changed. Create a new migration.")
        if direction == "up" and not row:
            db.execute(up)
            db.execute("INSERT INTO schema_migrations(version, checksum) VALUES (1, %s)", (digest,))
            print("Applied 000001_init_schema")
        elif direction == "down" and row:
            db.execute((ROOT / "000001_init_schema.down.sql").read_text(encoding="utf-8"))
            db.execute("DELETE FROM schema_migrations WHERE version=1")
            print("Rolled back 000001_init_schema")
        else:
            print("No changes")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("direction", choices=["up", "down"])
    with psycopg.connect(**Settings.load().connection) as db:
        migrate(db, cli.parse_args().direction)
