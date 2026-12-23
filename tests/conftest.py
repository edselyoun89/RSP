"""Для каждой сессии создаём отдельную схему со случайным именем."""
from dataclasses import replace
from uuid import uuid4

import psycopg
import pytest
from psycopg import sql

from app.config import Settings
from app.database import connect
from app.migrate import migrate
from app.repository import Postgres


@pytest.fixture(scope="session")
def settings():
    base = Settings.load()
    schema = "test_" + uuid4().hex
    name = sql.Identifier(schema)
    opts = dict(base.connection, options=f"-csearch_path={schema}")
    with psycopg.connect(**base.connection, autocommit=True) as db:
        db.execute(sql.SQL("CREATE SCHEMA {}").format(name))
        try:
            with psycopg.connect(**opts) as sandbox:
                migrate(sandbox, "up")
            yield replace(base, connection=opts)
        finally:
            db.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(name))


@pytest.fixture(scope="session")
def store(settings):
    pool = connect(settings)
    try:
        yield Postgres(pool)
    finally:
        pool.close()


@pytest.fixture(scope="session")
def api(settings):
    from fastapi.testclient import TestClient
    from app.main import create_app

    with TestClient(create_app(settings)) as client:
        yield client
