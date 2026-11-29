"""Audit log for products, categories and stock (FR-074, NFR-033). Call inside the same transaction as the change."""
import json

from .. import clock
from ..db import get_db


def _dump(value):
    if value is None:
        return None
    if not isinstance(value, dict):
        value = dict(value)
    return json.dumps(value, default=str, sort_keys=True)


def record(user_id, entity_type, entity_id, action, old=None, new=None, conn=None):
    (conn or get_db()).execute(
        "INSERT INTO audit_logs (user_id, entity_type, entity_id, action, old_value, new_value, created_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        (user_id, entity_type, entity_id, action, _dump(old), _dump(new), clock.iso(clock.now())))


def recent(limit=100, entity_type=None):
    sql = ("SELECT a.*, u.full_name AS user_name FROM audit_logs a LEFT JOIN users u ON u.user_id = a.user_id")
    params = []
    if entity_type:
        sql += " WHERE a.entity_type = ?"
        params.append(entity_type)
    return get_db().execute(sql + " ORDER BY a.log_id DESC LIMIT ?", (*params, limit)).fetchall()
