"""Ограниченный пул. Во время запуска psycopg повторяет попытки с задержкой."""
from psycopg import Error
from psycopg_pool import ConnectionPool, PoolTimeout


def connect(settings):
    pool = ConnectionPool(kwargs=settings.connection, open=False, min_size=1,
                          max_size=settings.max_size, timeout=2, reconnect_timeout=30,
                          check=ConnectionPool.check_connection)
    try:
        pool.open(wait=True, timeout=30)
    except PoolTimeout as exc:
        pool.close()
        raise RuntimeError("PostgreSQL unavailable after 30 seconds") from exc
    return pool


def available(pool):
    try:
        with pool.connection(timeout=2) as db:
            return db.execute("SELECT 1").fetchone() == (1,)
    except (Error, PoolTimeout):
        return False
