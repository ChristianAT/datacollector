"""WebUI + REST-API des Datencollectors."""
from __future__ import annotations

import base64
import csv
import io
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
from .plugins import REGISTRY, load_plugins
from .targets import TARGET_TYPES, targets
from . import notify
from . import targets as targets_mod

logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"),
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("datacollector")
STATIC = os.path.join(os.path.dirname(__file__), "static")
VERSION = "0.15.0"


@asynccontextmanager
async def lifespan(app):
    load_plugins()
    store.db()
    # InfluxDB aus Umgebungsvariablen anlegen, solange noch kein Ziel existiert
    if not store.list_targets() and os.environ.get("INFLUX_URL"):
        store.create_target({"name": "InfluxDB", "type": "influxdb", "enabled": True,
                             "params": {k: os.environ.get(f"INFLUX_{k.upper()}", "") for k in ("url", "token", "org", "bucket")}})
    targets.reload()
    manager.start_all()
    monitor.start()
    log.info("Datencollector %s gestartet", VERSION)
    yield
    manager.stop_all()
    targets.stop_all()


app = FastAPI(title="Datencollector", version=VERSION, lifespan=lifespan)


def _monitor_states():
    out = {}
    names = {c["id"]: c["name"] for c in store.list_connections()}
    for cid, st in manager.status().items():
        if st.get("running"):
            out[f"c{cid}"] = (f"Verbindung „{names.get(cid, cid)}“", st.get("state") == "fehler", st.get("error"))
    for tid, st in targets.status().items():
        if st.get("enabled"):
            out[f"t{tid}"] = (f"Datenbank „{st['name']}“", st.get("ok") is False, st.get("last_error"))
            warn = targets_mod.buffer_settings()["warn_pct"]
            pct = st.get("buffer_pct") or 0
            out[f"b{tid}"] = (f"Puffer für „{st['name']}“", pct >= warn,
                              f"zu {pct:.0f} % gefüllt ({st.get('buffer_mb', 0)} von {st.get('buffer_max_mb', 0):.0f} MB). "
                              "Ist der Puffer voll, werden die ältesten Werte verworfen.")
    return out


monitor = notify.Monitor(_monitor_states)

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
    targets: list[int] = []
    write: dict[str, Any] = {}   # {"mode": "immer"|"aenderung", "deadband": 0.5, "heartbeat_s": 900}


class TargetIn(BaseModel):
    name: str
    type: str
    enabled: bool = True
    params: dict[str, Any] = {}


class VariableIn(BaseModel):
    name: str
    enabled: bool = True
    measurement: str = ""
    tags: dict[str, str] = {}
    scale: float = 1
    offset: float = 0
    params: dict[str, Any] = {}
    write: dict[str, Any] = {}   # leer = wie Verbindung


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


def _mask_target(t):
    t = dict(t)
    cls = TARGET_TYPES.get(t["type"])
    if cls:
        t["params"] = {k: (SECRET if v and any(f.key == k and f.type == "password" for f in cls.fields) else v)
                       for k, v in t["params"].items()}
    return t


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
    if "write" not in c.model_fields_set:
        data.pop("write")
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


class ConnBulk(BaseModel):
    ids: list[int]
    action: str = "update"           # update | start | stop | delete
    set: dict[str, Any] = {}         # interval_s, targets, tags (+tags_merge), measurement, write_patch


@app.post("/api/connections/bulk-update")
def bulk_update_conns(b: ConnBulk):
    known = {c["id"]: c for c in store.list_connections()}
    ids = [i for i in b.ids if i in known]
    for cid in ids:
        c = known[cid]
        if b.action == "delete":
            manager.stop(cid)
            store.delete_connection(cid)
        elif b.action == "start":
            store.update_connection(cid, {"enabled": True})
            manager.start(cid)
        elif b.action == "stop":
            store.update_connection(cid, {"enabled": False})
            manager.stop(cid)
        else:
            s_, data = b.set, {}
            if s_.get("interval_s") not in (None, ""):
                data["interval_s"] = max(0.1, float(s_["interval_s"]))
            if "targets" in s_:
                data["targets"] = [int(x) for x in s_["targets"] or []]
            if "measurement" in s_:
                data["measurement"] = s_["measurement"] or ""
            if "tags" in s_:
                data["tags"] = {**(c.get("tags") or {}), **(s_["tags"] or {})} if s_.get("tags_merge") else (s_["tags"] or {})
            if s_.get("write_patch"):
                w = dict(c.get("write") or {})
                for k, x in s_["write_patch"].items():
                    if x is None:
                        w.pop(k, None)
                    else:
                        w[k] = x
                data["write"] = w
            if data:
                store.update_connection(cid, data)
                manager.restart_if_running(cid)
    return {"changed": len(ids)}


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
        data = v.model_dump()
        if "write" not in v.model_fields_set:
            data.pop("write")  # ältere Oberflächen/Skripte: Schreibmodus nicht überschreiben
        store.update_variable(vid, data)
    except Exception as e:
        raise HTTPException(400, str(e))
    manager.restart_if_running(old["connection_id"])
    return {"ok": True}


# ---------- Massenänderungen / CSV ----------
class BulkUpdate(BaseModel):
    ids: list[int]
    set: dict[str, Any] = {}      # enabled, scale, offset, measurement, tags, write, params (teilweise)
    delete: bool = False


@app.post("/api/connections/{cid}/variables/bulk-update")
def bulk_update_vars(cid: int, b: BulkUpdate):
    _conn_or_404(cid)
    own = {v["id"]: v for v in store.list_variables(cid)}
    ids = [i for i in b.ids if i in own]
    for vid in ids:
        if b.delete:
            store.delete_variable(vid)
            continue
        v, s_ = own[vid], b.set
        data = {}
        for k in ("enabled", "scale", "offset", "measurement"):
            if k in s_:
                data[k] = s_[k]
        if "tags" in s_:
            data["tags"] = {**(v.get("tags") or {}), **(s_["tags"] or {})} if s_.get("tags_merge") else (s_["tags"] or {})
        if "write" in s_:
            data["write"] = s_["write"] or {}
        if s_.get("write_patch"):  # einzelne Schreib-Einstellungen ändern, Rest behalten (None = entfernen)
            w = dict(v.get("write") or {})
            for k, x in s_["write_patch"].items():
                if x is None:
                    w.pop(k, None)
                else:
                    w[k] = x
            data["write"] = w
        if s_.get("params"):
            data["params"] = {**(v.get("params") or {}), **s_["params"]}
        if data:
            store.update_variable(vid, data)
    manager.restart_if_running(cid)
    return {"changed": len(ids)}


CSV_BASE = ["name", "enabled", "scale", "offset", "measurement", "tags", "schreiben", "totzone", "spaetestens_s"]


@app.get("/api/connections/{cid}/variables.csv")
def export_vars_csv(cid: int):
    c = _conn_or_404(cid)
    keys = [f.key for f in REGISTRY[c["type"]].variable_fields] if c["type"] in REGISTRY else []
    for v in store.list_variables(cid):  # Parameter, die das Plugin (nicht mehr) kennt, trotzdem mitnehmen
        keys += [k for k in v["params"] if k not in keys]
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow(CSV_BASE + keys)
    for v in store.list_variables(cid):
        wr = v.get("write") or {}
        w.writerow([v["name"], 1 if v["enabled"] else 0, str(v["scale"]).replace(".", ","), str(v["offset"]).replace(".", ","),
                    v["measurement"], ",".join(f"{k}={x}" for k, x in (v.get("tags") or {}).items()),
                    {"immer": "immer", "aenderung": "aenderung"}.get(wr.get("mode"), ""),
                    str(wr.get("deadband", "")).replace(".", ","), wr.get("heartbeat_s", "")]
                   + [v["params"].get(k, "") for k in keys])
    name = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in c["name"])
    return Response("\ufeff" + buf.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="variablen_{name}.csv"'})


def _num(x, default=None):
    x = str(x if x is not None else "").strip().replace(",", ".")
    if x == "":
        return default
    return float(x)


@app.post("/api/connections/{cid}/variables.csv")
async def import_vars_csv(cid: int, request: Request):
    c = _conn_or_404(cid)
    text = (await request.body()).decode("utf-8-sig", "replace")
    if not text.strip():
        raise HTTPException(400, "Leere Datei")
    dialect = ";" if text.split("\n", 1)[0].count(";") >= text.split("\n", 1)[0].count(",") else ","
    rows = list(csv.DictReader(io.StringIO(text), delimiter=dialect))
    if not rows or "name" not in rows[0]:
        raise HTTPException(400, "Spalte 'name' fehlt (erste Zeile = Spaltennamen, Trennzeichen ; oder ,)")
    fields = {f.key: f for f in REGISTRY[c["type"]].variable_fields} if c["type"] in REGISTRY else {}
    existing = {v["name"]: v for v in store.list_variables(cid)}
    created = updated = 0
    errors = []
    for n, r in enumerate(rows, start=2):
        name = (r.get("name") or "").strip()
        if not name:
            continue
        try:
            params = {}
            for k, val in r.items():
                if k in CSV_BASE or k is None:
                    continue
                val = (val or "").strip()
                if val == "":
                    continue
                f = fields.get(k)
                params[k] = _num(val) if f is not None and f.type == "number" else val
                if isinstance(params[k], float) and params[k].is_integer():
                    params[k] = int(params[k])
            tags = {}
            for part in (r.get("tags") or "").split(","):
                if "=" in part:
                    a, b_ = part.split("=", 1)
                    tags[a.strip()] = b_.strip()
            wr = {}
            mode = (r.get("schreiben") or "").strip().lower()
            if mode in ("immer", "aenderung", "änderung"):
                wr["mode"] = "aenderung" if mode != "immer" else "immer"
            if _num(r.get("totzone")) is not None:
                wr["deadband"] = _num(r.get("totzone"))
            if _num(r.get("spaetestens_s")) is not None:
                wr["heartbeat_s"] = _num(r.get("spaetestens_s"))
            missing = [f.label for f in fields.values() if f.required and f.key not in params]
            if missing:
                raise ValueError("fehlt: " + ", ".join(missing))
            data = {"name": name, "enabled": str(r.get("enabled", "1")).strip().lower() not in ("0", "nein", "false", "no"),
                    "scale": _num(r.get("scale"), 1.0), "offset": _num(r.get("offset"), 0.0),
                    "measurement": (r.get("measurement") or "").strip(), "tags": tags, "params": params, "write": wr}
            if name in existing:
                store.update_variable(existing[name]["id"], data)
                updated += 1
            else:
                store.create_variable(cid, data)
                created += 1
        except Exception as e:
            errors.append(f"Zeile {n} ({name}): {e}")
    manager.restart_if_running(cid)
    return {"created": created, "updated": updated, "errors": errors[:50]}


@app.delete("/api/variables/{vid}")
def delete_var(vid: int):
    old = store.get_variable(vid)
    if old:
        store.delete_variable(vid)
        manager.restart_if_running(old["connection_id"])
    return {"ok": True}


@app.get("/api/status")
def status():
    return {"version": VERSION, "targets": targets.status(), "connections": manager.status()}


# ---------- Schreibziele ----------
@app.get("/api/target-types")
def target_types():
    return [c.describe() for c in TARGET_TYPES.values()]


@app.get("/api/targets")
def list_targets():
    return [_mask_target(t) for t in store.list_targets()]


def _check_target(t: TargetIn):
    if t.type not in TARGET_TYPES:
        raise HTTPException(400, f"Unbekannter Zieltyp {t.type}")
    for f in TARGET_TYPES[t.type].fields:
        if f.required and not str(t.params.get(f.key, "")).strip():
            raise HTTPException(400, f"Feld '{f.label}' fehlt")


def _clean(params):
    return {k: (v.strip() if isinstance(v, str) and k not in ("password",) else v) for k, v in params.items()}


@app.post("/api/targets")
def create_target(t: TargetIn):
    _check_target(t)
    data = t.model_dump()
    data["params"] = _clean(data["params"])
    try:
        tid = store.create_target(data)
    except Exception as e:
        raise HTTPException(400, str(e))
    targets.reload()
    return {"id": tid}


@app.put("/api/targets/{tid}")
def update_target(tid: int, t: TargetIn):
    old = store.get_target(tid)
    if not old:
        raise HTTPException(404)
    _check_target(t)
    data = t.model_dump()
    data["params"] = _merge_secrets(_clean(data["params"]), old["params"])
    try:
        store.update_target(tid, data)
    except Exception as e:
        raise HTTPException(400, str(e))
    targets.reload()
    return {"ok": True}


@app.delete("/api/targets/{tid}")
def delete_target(tid: int):
    store.delete_target(tid)
    targets.reload()
    return {"ok": True}


@app.post("/api/targets/test")
async def test_target(t: TargetIn, id: int | None = None):
    """Testet die übergebenen (evtl. ungespeicherten) Werte; maskierte Passwörter kommen aus dem gespeicherten Ziel."""
    if t.type not in TARGET_TYPES:
        return {"ok": False, "error": "Unbekannter Zieltyp"}
    params = _clean(t.params)
    if id:
        old = store.get_target(id)
        if old:
            params = _merge_secrets(params, old["params"])
    tgt = TARGET_TYPES[t.type](params)
    try:
        return {"ok": True, **(await run_in_threadpool(tgt.test))}
    except Exception as e:
        return {"ok": False, "error": f"{type(e).__name__}: {str(e).splitlines()[0] if str(e) else ''}"[:600]}
    finally:
        tgt.close()


# ---------- Verlauf (Datenbank-Viewer) ----------
@app.get("/api/history/series")
def history_series():
    """Auswählbare Variablen je Verbindung (aus der Konfiguration)."""
    out = []
    for c in store.list_connections():
        out.append({"connection": c["name"], "measurement": c.get("measurement") or c["name"],
                    "targets": c.get("targets") or [],
                    "variables": [{"name": v["name"], "measurement": v.get("measurement") or c.get("measurement") or c["name"]}
                                  for v in store.list_variables(c["id"])]})
    return {"connections": out,
            "targets": [{"id": t["id"], "name": t["name"], "type": t["type"]} for t in store.list_targets()
                        if TARGET_TYPES.get(t["type"]) and TARGET_TYPES[t["type"]].supports_history]}


class HistoryQuery(BaseModel):
    target: int
    connection: str
    measurement: str
    fields: list[str]
    start: float          # Unix-Sekunden
    end: float
    points: int = PField(800, ge=50, le=5000)


@app.post("/api/history")
async def history(q: HistoryQuery):
    t = store.get_target(q.target)
    if not t:
        raise HTTPException(404, "Datenbank nicht gefunden")
    if not q.fields:
        return {"series": {}}
    span = max(1.0, q.end - q.start)
    bucket = max(1, int(span / q.points))
    tgt = TARGET_TYPES[t["type"]](t["params"])
    try:
        data = await run_in_threadpool(tgt.history, q.measurement, q.connection, q.fields, q.start, q.end, bucket)
    except Exception as e:
        raise HTTPException(400, f"{type(e).__name__}: {str(e).splitlines()[0] if str(e) else ''}"[:500])
    finally:
        tgt.close()
    return {"series": data, "bucket_s": bucket}


# ---------- Benachrichtigung ----------
class BufferSettings(BaseModel):
    max_mb: float = PField(3072, ge=10, le=1_000_000)
    warn_pct: float = PField(80, ge=1, le=100)


@app.get("/api/buffer")
def get_buffer():
    return {**targets_mod.buffer_settings(), "dir": targets_mod.buffer_dir()}


@app.put("/api/buffer")
def put_buffer(b: BufferSettings):
    store.set_setting("buffer", b.model_dump())
    targets.reload()
    return {"ok": True}


@app.get("/api/notify")
def get_notify():
    return {**notify.masked_cfg(), "monitor": monitor.snapshot(),
            "channel_types": {k: {"label": v["label"], "fields": [f.to_dict() for f in v["fields"]]}
                              for k, v in notify.CHANNEL_TYPES.items()}}


class NotifySettings(BaseModel):
    enabled: bool = True
    delay_min: float = PField(5, ge=0)
    recovery: bool = True
    repeat_h: float = PField(0, ge=0)


class ChannelIn(BaseModel):
    id: str | None = None
    name: str
    type: str
    enabled: bool = True
    params: dict[str, Any] = {}


def _check_channel(ch: ChannelIn):
    t = notify.CHANNEL_TYPES.get(ch.type)
    if not t:
        raise HTTPException(400, "Unbekannter Kanal")
    for f in t["fields"]:
        if f.required and not str(ch.params.get(f.key, "")).strip():
            raise HTTPException(400, f"Feld '{f.label}' fehlt")


@app.put("/api/notify/settings")
def put_notify_settings(s_: NotifySettings):
    cfg = notify.get_cfg()
    cfg.update(s_.model_dump())
    notify.save_cfg(cfg)
    return {"ok": True}


@app.post("/api/notify/channels")
def save_channel(ch: ChannelIn):
    _check_channel(ch)
    cfg = notify.get_cfg()
    old = next((c for c in cfg["channels"] if ch.id and c["id"] == ch.id), None)
    new = notify.merge_channel(ch.model_dump(), old)
    cfg["channels"] = [c for c in cfg["channels"] if c["id"] != new["id"]] + [new]
    notify.save_cfg(cfg)
    return {"id": new["id"]}


@app.delete("/api/notify/channels/{chid}")
def delete_channel(chid: str):
    cfg = notify.get_cfg()
    cfg["channels"] = [c for c in cfg["channels"] if c["id"] != chid]
    notify.save_cfg(cfg)
    return {"ok": True}


@app.post("/api/notify/test")
async def test_channel(ch: ChannelIn):
    _check_channel(ch)
    old = next((c for c in notify.get_cfg()["channels"] if ch.id and c["id"] == ch.id), None)
    full = notify.merge_channel(ch.model_dump(), old)
    res = await run_in_threadpool(notify.send, [full], "Datencollector: Testnachricht",
                                  "Wenn du das liest, funktioniert die Benachrichtigung. 👍")
    r = res.get(full["name"], "?")
    return {"ok": r == "ok", "result": r}


@app.get("/api/export")
def export():
    return JSONResponse(store.export_all(), headers={"Content-Disposition": "attachment; filename=datacollector-config.json"})


@app.post("/api/import")
def import_cfg(data: dict, replace: bool = False):
    manager.stop_all()
    store.import_all(data, replace=replace)
    targets.reload()
    manager.start_all()
    return {"ok": True}


app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/")
def index():
    return FileResponse(os.path.join(STATIC, "index.html"))
