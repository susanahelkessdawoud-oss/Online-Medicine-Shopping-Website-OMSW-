"""SQLite connection handling. One connection per request/app context."""
import os
import sqlite3
from contextlib import contextmanager
from importlib import resources

from flask import current_app, g


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        path = current_app.config["DATABASE"]
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        conn = sqlite3.connect(path, timeout=10, isolation_level=None, detect_types=sqlite3.PARSE_DECLTYPES)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 10000")
        g.db = conn
    return g.db


def close_db(_exc=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def init_db():
    sql = resources.files("omsw").joinpath("schema.sql").read_text(encoding="utf-8")
    get_db().executescript(sql)


@contextmanager
def transaction():
    """BEGIN IMMEDIATE takes the write lock at the start, so concurrent writers queue (NFR-006, NFR-027)."""
    conn = get_db()
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    else:
        conn.execute("COMMIT")


def init_app(app):
    app.teardown_appcontext(close_db)
