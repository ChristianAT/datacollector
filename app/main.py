"""WebUI + REST-API des Datencollectors."""
from __future__ import annotations

import base64
import logging
import os
import secrets
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field as PField

from . import store
from .collector import browse_connection, manager, test_connection
from .influx import writer
from .plugins import REGISTRY, load_plugins

logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"),
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("datacollector")
STATIC = os.path.join(os.path.dirname(__file__), "static")
VERSION = "0.1.0"


@asynccontextmanager
async def lifespan(app):
    load_plugins()
    store.db()
    # InfluxDB-Grundeinstellungen aus Umgebungsvariablen übernehmen, solange in der UI nichts gesetzt ist
    if not store.get_setting("influx"):
        env = {k: os.environ.get(f"INFLUX_{k.upper()}", "") for k in ("url", "token", "org", "bucket")}
        if env["url"]:
            store.set_setting("influx", env)
    writer.start()
    manager.start_all()
    log.info("Datencollector %s gestartet", VERSION)
    yield
    manager.stop_all()
    writer.stop()


app = FastAPI(title="Datencollector", version=VERSION, lifespan=lifespan)

WEB_USER = os.environ.get("WEBUI_USER", "admin")
WEB_PASS = os.environ.get("WEBUI_PASSWORD", "")


@app.middleware("http")
async def basic_auth(request: Request, call_next):
    if WEB_PASS and request.url.path != "/health":
        hdr = request.headers.get("authorization", "")
        ok = False
        if hdr.lower().startswith("basic "):
            try:
                user, _, pw = base64.b64decode(hdr[6:]).decode().partition(":")
                ok = secrets.compare_digest(user, WEB_USER) and secrets.compare_digest(pw, WEB_PASS)
            except Exception:
                ok = False
        if not ok:
            return Response(status_code=401, headers={"WWW-Authenticate": 'Basic realm="Datencollector"'})
    return await call_next(request)


# ---------- Modelle ----------
class ConnectionIn(BaseModel):
    name: str
    type: str
    enabled: bool = False
    interval_s: float = PField(5, ge=0.1)
    measurement: str = ""
    tags: dict[str, str] = {}
    params: dict[str, Any] = {}


class VariableIn(BaseModel):
    name: str
    enabled: bool = True
    measurement: str = ""
    tags: dict[str, str] = {}
    scale: float = 1
    offset: float = 0
    params: dict[str, Any] = {}


class InfluxIn(BaseModel):
    url: str
    token: str = ""
    org: str = ""
    bucket: str
    flush_interval_s: float = 2


SECRET = "********"


def _mask(conn):
    conn = dict(conn)
    cls = REGISTRY.get(conn["type"])
    if cls:
        p = dict(conn["params"])
        for f in cls.connection_fields:
            if f.type == "password" and p.get(f.key):
                p[f.key] = SECRET
        conn["params"] = p
    return conn


def _merge_secrets(new_params, old_params):
    return {k: (old_params.get(k, "") if v == SECRET else v) for k, v in new_params.items()}


def _validate(c: ConnectionIn):
    if c.type not in REGISTRY:
        raise HTTPException(400, f"Unbekannter Verbindungstyp {c.type}")
    for f in REGISTRY[c.type].connection_fields:
        if f.required and not str(c.params.get(f.key, "")).strip():
            raise HTTPException(400, f"Feld '{f.label}' fehlt")


def _conn_or_404(cid):
    c = store.get_connection(cid)
    if not c:
        raise HTTPException(404, "Verbindung nicht gefunden")
    return c


# ---------- API ----------
@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/plugins")
def plugins():
    return [cls.describe() for cls in REGISTRY.values()]


@app.get("/api/connections")
def connections():
    out = []
    for c in store.list_connections():
        c = _mask(c)
        c["variables"] = store.list_variables(c["id"])
        out.append(c)
    return out


@app.post("/api/connections")
def create_conn(c: ConnectionIn):
    _validate(c)
    try:
        cid = store.create_connection(c.model_dump())
    except Exception as e:
        raise HTTPException(400, str(e))
    if c.enabled:
        manager.start(cid)
    return {"id": cid}


@app.put("/api/connections/{cid}")
def update_conn(cid: int, c: ConnectionIn):
    old = _conn_or_404(cid)
    _validate(c)
    data = c.model_dump()
    data["params"] = _merge_secrets(data["params"], old["params"])
    try:
        store.update_connection(cid, data)
    except Exception as e:
        raise HTTPException(400, str(e))
    manager.start(cid) if c.enabled else manager.stop(cid)
    return {"ok": True}


@app.delete("/api/connections/{cid}")
def delete_conn(cid: int):
    manager.stop(cid)
    store.delete_connection(cid)
    return {"ok": True}


@app.post("/api/connections/{cid}/start")
def start_conn(cid: int):
    _conn_or_404(cid)
    store.update_connection(cid, {"enabled": True})
    manager.start(cid)
    return {"ok": True}


@app.post("/api/connections/{cid}/stop")
def stop_conn(cid: int):
    _conn_or_404(cid)
    store.update_connection(cid, {"enabled": False})
    manager.stop(cid)
    return {"ok": True}


@app.post("/api/connections/{cid}/test")
async def test_conn(cid: int):
    c = _conn_or_404(cid)
    try:
        return await run_in_threadpool(test_connection, c, store.list_variables(cid))
    except Exception as e:
        return JSONResponse({"ok": False, "error": f"{type(e).__name__}: {e}"}, status_code=200)


@app.post("/api/connections/{cid}/browse")
async def browse_conn(cid: int):
    c = _conn_or_404(cid)
    if not REGISTRY[c["type"]].supports_browse:
        raise HTTPException(400, "Dieser Verbindungstyp kann nicht durchsuchen")
    try:
        return {"ok": True, "items": await run_in_threadpool(browse_connection, c)}
    except Exception as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}


@app.post("/api/connections/{cid}/variables")
def create_var(cid: int, v: VariableIn):
    _conn_or_404(cid)
    try:
        vid = store.create_variable(cid, v.model_dump())
    except Exception as e:
        raise HTTPException(400, str(e))
    manager.restart_if_running(cid)
    return {"id": vid}


@app.post("/api/connections/{cid}/variables/bulk")
def create_vars_bulk(cid: int, items: list[VariableIn]):
    _conn_or_404(cid)
    created, skipped = 0, []
    for v in items:
        try:
            store.create_variable(cid, v.model_dump())
            created += 1
        except Exception:
            skipped.append(v.name)
    manager.restart_if_running(cid)
    return {"created": created, "skipped": skipped}


@app.put("/api/variables/{vid}")
def update_var(vid: int, v: VariableIn):
    old = store.get_variable(vid)
    if not old:
        raise HTTPException(404)
    try:
        store.update_variable(vid, v.model_dump())
    except Exception as e:
        raise HTTPException(400, str(e))
    manager.restart_if_running(old["connection_id"])
    return {"ok": True}


@app.delete("/api/variables/{vid}")
def delete_var(vid: int):
    old = store.get_variable(vid)
    if old:
        store.delete_variable(vid)
        manager.restart_if_running(old["connection_id"])
    return {"ok": True}


@app.get("/api/status")
def status():
    return {"version": VERSION, "influx": writer.snapshot(), "connections": manager.status()}


@app.get("/api/settings/influx")
def get_influx():
    cfg = dict(store.get_setting("influx", {}) or {})
    if cfg.get("token"):
        cfg["token"] = SECRET
    return cfg


def _influx_cfg(cfg: InfluxIn):
    d = {k: (v.strip() if isinstance(v, str) else v) for k, v in cfg.model_dump().items()}
    d["url"] = d["url"].rstrip("/")
    if d["token"] in (SECRET, ""):
        d["token"] = (store.get_setting("influx", {}) or {}).get("token", "")
    return d


@app.put("/api/settings/influx")
def put_influx(cfg: InfluxIn):
    store.set_setting("influx", _influx_cfg(cfg))
    return {"ok": True}


@app.post("/api/settings/influx/test")
async def test_influx(cfg: InfluxIn):
    try:
        return {"ok": True, **(await run_in_threadpool(writer.test, _influx_cfg(cfg)))}
    except Exception as e:
        return {"ok": False, "error": str(e).splitlines()[0][:600]}


@app.get("/api/export")
def export():
    return JSONResponse(store.export_all(), headers={"Content-Disposition": "attachment; filename=datacollector-config.json"})


@app.post("/api/import")
def import_cfg(data: dict, replace: bool = False):
    manager.stop_all()
    store.import_all(data, replace=replace)
    manager.start_all()
    return {"ok": True}


app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/")
def index():
    return FileResponse(os.path.join(STATIC, "index.html"))
