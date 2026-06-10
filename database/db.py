"""
database/db.py — MySQL connection pool & helpers
Python 3.14 | mysql-connector-python
"""

from __future__ import annotations

import os
import logging
from contextlib import contextmanager
from typing import Generator, Any

import mysql.connector
from mysql.connector.pooling import MySQLConnectionPool
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

# ─── Pool singleton ────────────────────────────────────────
_pool: MySQLConnectionPool | None = None


def get_pool() -> MySQLConnectionPool:
    global _pool
    if _pool is None:
        _pool = MySQLConnectionPool(
            pool_name="trash_pool",
            pool_size=int(os.getenv("DB_POOL_SIZE", "10")),
            host=os.getenv("DB_HOST", "localhost"),
            port=int(os.getenv("DB_PORT", "3306")),
            database=os.getenv("DB_NAME", "trash_mgmt"),
            user=os.getenv("DB_USER", "root"),
            password=os.getenv("DB_PASSWORD", ""),
            charset="utf8mb4",
            autocommit=False,
            time_zone="+00:00",
        )
        logger.info("MySQL connection pool created.")
    return _pool


@contextmanager
def get_db() -> Generator[mysql.connector.MySQLConnection, None, None]:
    """Yield a connection from the pool; auto-commit or rollback."""
    conn = get_pool().get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# ─── Generic helpers ───────────────────────────────────────

def fetchall(query: str, params: tuple = ()) -> list[dict[str, Any]]:
    with get_db() as conn:
        cur = conn.cursor(dictionary=True)
        cur.execute(query, params)
        return cur.fetchall()


def fetchone(query: str, params: tuple = ()) -> dict[str, Any] | None:
    with get_db() as conn:
        cur = conn.cursor(dictionary=True)
        cur.execute(query, params)
        return cur.fetchone()


def execute(query: str, params: tuple = ()) -> int:
    """Returns lastrowid."""
    with get_db() as conn:
        cur = conn.cursor()
        cur.execute(query, params)
        return cur.lastrowid


def executemany(query: str, params_list: list[tuple]) -> None:
    with get_db() as conn:
        cur = conn.cursor()
        cur.executemany(query, params_list)