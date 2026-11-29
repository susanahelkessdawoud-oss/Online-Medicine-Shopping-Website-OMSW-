"""SQLite connection handling. One connection per request/app context."""
import logging
import os
import sqlite3
from contextlib import contextmanager
from importlib import resources

from flask import current_app, g

log = logging.getLogger("omsw.db")


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        path = current_app.config["DATABASE"]
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        conn = sqlite3.connect(path, timeout=10, isolation_level=None)  # dates stay ISO strings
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


def after_commit(callback):
    """Run callback once the current transaction commits (dropped on rollback). Outside a transaction: run now."""
    if get_db().in_transaction:
        g.setdefault("_after_commit", []).append(callback)
    else:
        callback()


@contextmanager
def transaction():
    """One atomic unit of work (NFR-006). BEGIN IMMEDIATE takes the write lock up front, so concurrent writers
    queue instead of interleaving (NFR-027). Re-entrant: an inner call joins the outer transaction."""
    conn = get_db()
    if conn.in_transaction:
        yield conn
        return
    conn.execute("BEGIN IMMEDIATE")
    g._after_commit = []
    try:
        yield conn
    except BaseException:
        conn.execute("ROLLBACK")
        g._after_commit = []
        raise
    conn.execute("COMMIT")
    callbacks, g._after_commit = g._after_commit, []
    for cb in callbacks:
        try:
            cb()
        except Exception:                                 # noqa: BLE001 — never undo a committed change
            log.exception("after-commit callback failed")


def init_app(app):
    app.teardown_appcontext(close_db)
