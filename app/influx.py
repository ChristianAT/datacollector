"""Schreibt Punkte gepuffert nach InfluxDB 2.x (oder 1.8 über die 2.x-Kompatibilitäts-API)."""
from __future__ import annotations

import collections
import logging
import threading
import time

from influxdb_client import InfluxDBClient, Point, WritePrecision
from influxdb_client.client.write_api import SYNCHRONOUS

from . import store

log = logging.getLogger(__name__)
MAX_BUFFER = 200_000


def _api_msg(e) -> str:
    import json as _json
    try:
        return _json.loads(e.body).get("message") or str(e.reason)
    except Exception:
        return str(getattr(e, "reason", e))


class InfluxWriter:
    def __init__(self):
        self.buffer: collections.deque = collections.deque(maxlen=MAX_BUFFER)
        self.lock = threading.Lock()
        self.status = {"ok": None, "last_error": None, "last_write": None, "written": 0, "dropped": 0}
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="influx-writer", daemon=True)

    def start(self):
        self._thread.start()

    def stop(self):
        self._stop.set()
        self._flush()

    @staticmethod
    def config():
        return store.get_setting("influx", {}) or {}

    @staticmethod
    def _client(cfg):
        return InfluxDBClient(url=cfg.get("url", "").strip().rstrip("/"), token=cfg.get("token", "").strip(),
                              org=cfg.get("org", "").strip(),
                              timeout=int(cfg.get("timeout_ms") or 10000))

    def add(self, points: list[Point]):
        with self.lock:
            free = MAX_BUFFER - len(self.buffer)
            if len(points) > free:
                self.status["dropped"] += len(points) - free
            self.buffer.extend(points)

    def _run(self):
        while not self._stop.wait(float(self.config().get("flush_interval_s") or 2)):
            self._flush()

    def _flush(self):
        cfg = self.config()
        if not cfg.get("url") or not cfg.get("bucket"):
            return
        with self.lock:
            batch = list(self.buffer)[:5000]
        if not batch:
            return
        try:
            with self._client(cfg) as c:
                c.write_api(write_options=SYNCHRONOUS).write(bucket=cfg["bucket"], org=cfg.get("org", ""),
                                                            record=batch, write_precision=WritePrecision.MS)
            with self.lock:
                for _ in range(len(batch)):
                    self.buffer.popleft()
            self.status.update(ok=True, last_error=None, last_write=time.time())
            self.status["written"] += len(batch)
        except Exception as e:
            status = getattr(e, "status", None)
            if status in (400, 422):
                # Daten werden von InfluxDB grundsätzlich abgelehnt (z. B. Feldtyp-Konflikt):
                # verwerfen statt endlos zu wiederholen, sonst blockiert alles dahinter
                with self.lock:
                    for _ in range(min(len(batch), len(self.buffer))):
                        self.buffer.popleft()
                self.status["dropped"] += len(batch)
                msg = f"{len(batch)} Punkte verworfen ({status}): {_api_msg(e)}"[:400]
                log.error("InfluxDB lehnt Daten ab: %s", msg)
                self.status.update(ok=False, last_error=msg)
                return
            msg = str(e).splitlines()[0][:300]
            if self.status.get("last_error") != msg:
                log.warning("InfluxDB-Schreibfehler: %s", msg)
            self.status.update(ok=False, last_error=msg)

    def snapshot(self):
        with self.lock:
            return {**self.status, "buffered": len(self.buffer)}

    def test(self, cfg: dict) -> dict:
        """Prüft Schritt für Schritt und liefert eine verständliche Fehlermeldung."""
        from influxdb_client.rest import ApiException
        with self._client(cfg) as c:
            if not c.ping():
                raise RuntimeError(f"InfluxDB unter {cfg.get('url')} nicht erreichbar (Ping fehlgeschlagen)")
            version = c.version()
            token = cfg.get("token", "")
            hint = f"Token: {len(token)} Zeichen, beginnt mit '{token[:4]}…'" if token else "Token ist leer"
            # 1) Token prüfen und Bucket suchen
            try:
                buckets = c.buckets_api().find_buckets(name=cfg["bucket"], org=cfg.get("org") or None).buckets or []
            except ApiException as e:
                if e.status == 401:
                    raise RuntimeError(f"Token wird abgelehnt (401 unauthorized). {hint}. "
                                       "Prüfen: Token vollständig kopiert? Gehört er zu dieser InfluxDB-Instanz? "
                                       "Hat der Browser evtl. ein gespeichertes Passwort ins Token-Feld eingefügt?")
                if e.status == 404:
                    try:
                        orgs = [o.name for o in c.organizations_api().find_organizations()]
                    except Exception:
                        orgs = []
                    if cfg.get("org") and orgs and cfg.get("org") not in orgs:
                        raise RuntimeError(f"Organisation '{cfg.get('org')}' nicht gefunden. Vorhanden: {', '.join(orgs)}")
                    raise RuntimeError(f"Bucket '{cfg['bucket']}' nicht gefunden (Groß-/Kleinschreibung beachten)")
                raise RuntimeError(f"Bucket-Abfrage fehlgeschlagen ({e.status}): {_api_msg(e)}")
            if not buckets:
                raise RuntimeError(f"Token ist gültig, aber Bucket '{cfg['bucket']}' wurde in Organisation "
                                   f"'{cfg.get('org')}' nicht gefunden oder der Token darf ihn nicht sehen")
            # 2) Schreibtest
            p = Point("datacollector_selftest").field("ok", 1).time(time.time_ns(), WritePrecision.NS)
            try:
                c.write_api(write_options=SYNCHRONOUS).write(bucket=cfg["bucket"], org=cfg.get("org", ""), record=p)
            except ApiException as e:
                raise RuntimeError(f"Schreiben in Bucket '{cfg['bucket']}' abgelehnt ({e.status}): {_api_msg(e)}. "
                                   "Der Token braucht Schreibrecht auf diesen Bucket.")
        return {"version": version}


writer = InfluxWriter()
