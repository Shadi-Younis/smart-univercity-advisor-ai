from contextlib import contextmanager
from typing import Any, Iterator

import psycopg2
from psycopg2.extras import RealDictCursor
from psycopg2.pool import SimpleConnectionPool

from app.config.settings import get_database_url


_pool: SimpleConnectionPool | None = None


def init_connection_pool(minconn: int = 1, maxconn: int = 10) -> None:
    """Initialize the PostgreSQL connection pool once during application startup."""
    global _pool
    if minconn < 1:
        raise ValueError("minconn must be at least 1")
    if maxconn < minconn:
        raise ValueError("maxconn must be greater than or equal to minconn")

    if _pool is None:
        _pool = SimpleConnectionPool(
            minconn=minconn,
            maxconn=maxconn,
            dsn=get_database_url(),
            cursor_factory=RealDictCursor,
        )


@contextmanager
def get_connection() -> Iterator[Any]:
    """Provide a pooled database connection for repository methods.

    The lazy rebuild below is deliberate and load-bearing, not a fallback that
    startup initialization made redundant. `PostgreSQLRegressionTests` closes the
    pool in `setUpClass` and then relies on the next `get_connection()` to build a
    fresh one, so every test in that class depends on this branch.
    """
    global _pool
    if _pool is None:
        init_connection_pool()

    if _pool is None:
        raise RuntimeError("Database connection pool was not initialized")

    connection = _pool.getconn()
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        _pool.putconn(connection)


def close_connection_pool() -> None:
    """Close all pooled connections during application shutdown."""
    global _pool
    if _pool is not None:
        _pool.closeall()
        _pool = None
