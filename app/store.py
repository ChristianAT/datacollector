"""Konfiguration in SQLite (/data/collector.db)."""
from __future__ import annotations

import json
import os
import sqlite3
import threading

DB_PATH = os.environ.get("COLLECTOR_DB", "/data/collector.db")
_lock = threading.RLock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS connections (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    type TEXT NOT NULL,
    enabled INTEGER NOT NULL DEFAULT 0,
    interval_s REAL NOT NULL DEFAULT 5,
    measurement TEXT NOT NULL DEFAULT '',
    tags TEXT NOT NULL DEFAULT '{}',
    params TEXT NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS variables (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    connection_id INTEGER NOT NULL REFERENCES connections(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    enabled INTEGER NOT NULL DEFAULT 1,
    measurement TEXT NOT NULL DEFAULT '',
    tags TEXT NOT NULL DEFAULT '{}',
    scale REAL NOT NULL DEFAULT 1,
    offset REAL NOT NULL DEFAULT 0,
    params TEXT NOT NULL DEFAULT '{}',
    UNIQUE(connection_id, name)
);
"""


def _conn():
    os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
    c = sqlite3.connect(DB_PATH, check_same_thread=False)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    return c


_db = None


def db():
    global _db
    with _lock:
        if _db is None:
            _db = _conn()
            _db.executescript(SCHEMA)
            _db.commit()
        return _db


def _row(r, json_cols=("params", "tags")):
    d = dict(r)
    for k in json_cols:
        if k in d:
            d[k] = json.loads(d[k] or "{}")
    if "enabled" in d:
        d["enabled"] = bool(d["enabled"])
    return d


# ---------- settings ----------
def get_setting(key, default=None):
    with _lock:
        r = db().execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return json.loads(r["value"]) if r else default


def set_setting(key, value):
    with _lock:
        db().execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                     (key, json.dumps(value)))
        db().commit()


# ---------- connections ----------
CONN_COLS = ("name", "type", "enabled", "interval_s", "measurement", "tags", "params")
VAR_COLS = ("name", "enabled", "measurement", "tags", "scale", "offset", "params")


def _prep(data, cols):
    out = {}
    for k in cols:
        if k in data:
            v = data[k]
            if k in ("params", "tags"):
                v = json.dumps(v or {})
            elif k == "enabled":
                v = 1 if v else 0
            out[k] = v
    return out


def list_connections():
    with _lock:
        rows = db().execute("SELECT * FROM connections ORDER BY name").fetchall()
    return [_row(r) for r in rows]


def get_connection(cid):
    with _lock:
        r = db().execute("SELECT * FROM connections WHERE id=?", (cid,)).fetchone()
    return _row(r) if r else None


def create_connection(data):
    d = _prep(data, CONN_COLS)
    with _lock:
        cur = db().execute(f"INSERT INTO connections({','.join(d)}) VALUES({','.join('?' * len(d))})", tuple(d.values()))
        db().commit()
        return cur.lastrowid


def update_connection(cid, data):
    d = _prep(data, CONN_COLS)
    if not d:
        return
    with _lock:
        db().execute(f"UPDATE connections SET {','.join(k + '=?' for k in d)} WHERE id=?", (*d.values(), cid))
        db().commit()


def delete_connection(cid):
    with _lock:
        db().execute("DELETE FROM connections WHERE id=?", (cid,))
        db().commit()


# ---------- variables ----------
def list_variables(cid, only_enabled=False):
    q = "SELECT * FROM variables WHERE connection_id=?" + (" AND enabled=1" if only_enabled else "") + " ORDER BY name"
    with _lock:
        rows = db().execute(q, (cid,)).fetchall()
    return [_row(r) for r in rows]


def get_variable(vid):
    with _lock:
        r = db().execute("SELECT * FROM variables WHERE id=?", (vid,)).fetchone()
    return _row(r) if r else None


def create_variable(cid, data):
    d = _prep(data, VAR_COLS)
    d["connection_id"] = cid
    with _lock:
        cur = db().execute(f"INSERT INTO variables({','.join(d)}) VALUES({','.join('?' * len(d))})", tuple(d.values()))
        db().commit()
        return cur.lastrowid


def update_variable(vid, data):
    d = _prep(data, VAR_COLS)
    if not d:
        return
    with _lock:
        db().execute(f"UPDATE variables SET {','.join(k + '=?' for k in d)} WHERE id=?", (*d.values(), vid))
        db().commit()


def delete_variable(vid):
    with _lock:
        db().execute("DELETE FROM variables WHERE id=?", (vid,))
        db().commit()


# ---------- Export / Import ----------
def export_all():
    conns = list_connections()
    for c in conns:
        c["variables"] = list_variables(c["id"])
    influx = dict(get_setting("influx", {}) or {})
    influx.pop("token", None)
    return {"version": 1, "influx": influx, "connections": conns}


def import_all(data, replace=False):
    with _lock:
        if replace:
            db().execute("DELETE FROM connections")
            db().commit()
        for c in data.get("connections", []):
            variables = c.pop("variables", [])
            c.pop("id", None)
            existing = db().execute("SELECT id FROM connections WHERE name=?", (c["name"],)).fetchone()
            if existing:
                c["name"] = c["name"] + " (Import)"
            cid = create_connection(c)
            for v in variables:
                v.pop("id", None)
                v.pop("connection_id", None)
                create_variable(cid, v)
