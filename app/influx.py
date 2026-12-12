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
        return InfluxDBClient(url=cfg.get("url", ""), token=cfg.get("token", ""), org=cfg.get("org", ""),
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
            msg = str(e).splitlines()[0][:300]
            if self.status.get("last_error") != msg:
                log.warning("InfluxDB-Schreibfehler: %s", msg)
            self.status.update(ok=False, last_error=msg)

    def snapshot(self):
        with self.lock:
            return {**self.status, "buffered": len(self.buffer)}

    def test(self, cfg: dict) -> dict:
        with self._client(cfg) as c:
            health = c.ping()
            if not health:
                raise RuntimeError("InfluxDB nicht erreichbar")
            version = c.version()
            # Schreibtest mit Testpunkt
            p = Point("datacollector_selftest").field("ok", 1).time(time.time_ns(), WritePrecision.NS)
            c.write_api(write_options=SYNCHRONOUS).write(bucket=cfg["bucket"], org=cfg.get("org", ""), record=p)
        return {"version": version}


writer = InfluxWriter()
