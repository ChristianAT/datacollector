"""Schreibziele: InfluxDB, Microsoft SQL Server, MariaDB/MySQL, PostgreSQL.

Jedes Ziel hat einen eigenen Puffer und Schreib-Thread. Ist ein Ziel nicht
erreichbar, puffert es (max. MAX_BUFFER Datensätze) und schreibt nach, sobald
es wieder geht. Andere Ziele laufen unabhängig weiter.

Ein Datensatz (Record) ist neutral:
    {"measurement": str, "tags": {str: str}, "fields": {str: wert}, "ts_ms": int}
"""
from __future__ import annotations

import collections
import datetime as dt
import json
import logging
import re
import threading
import time

from . import store
from .plugins.base import Field

log = logging.getLogger(__name__)
MAX_BUFFER = 200_000
BATCH = 5000


def _api_msg(e) -> str:
    try:
        return json.loads(e.body).get("message") or str(e.reason)
    except Exception:
        return str(getattr(e, "reason", e))


class DataRejected(Exception):
    """Ziel lehnt Daten grundsätzlich ab -> verwerfen statt endlos wiederholen."""


# ====================================================================== Basis
class Target:
    type_id = ""
    label = ""
    description = ""
    fields: list[Field] = []

    def __init__(self, params: dict):
        self.params = params

    def write(self, records: list[dict]) -> None:
        raise NotImplementedError

    def test(self) -> dict:
        raise NotImplementedError

    def close(self):
        pass

    #: kann Verlauf für den Viewer liefern?
    supports_history = False

    def history(self, measurement: str, connection: str, fields: list[str], start: float, end: float,
                bucket_s: int) -> dict[str, list[list]]:
        """-> {feld: [[ts_ms, mittelwert], ...]}"""
        raise NotImplementedError

    @classmethod
    def describe(cls):
        return {"type_id": cls.type_id, "label": cls.label, "description": cls.description,
                "fields": [f.to_dict() for f in cls.fields]}


# ================================================================== InfluxDB
class InfluxTarget(Target):
    type_id = "influxdb"
    label = "InfluxDB 2.x"
    description = ("Measurement = Verbindungsname, Tags = connection + eigene Tags, Felder = Variablen. "
                   "InfluxDB 1.8: Token als benutzer:passwort, Bucket als datenbank/autogen, Organisation leer.")
    fields = [
        Field("url", "URL", required=True, help="z. B. http://192.168.178.60:8086"),
        Field("org", "Organisation"),
        Field("bucket", "Bucket", required=True),
        Field("token", "API-Token", "password"),
    ]

    def _client(self):
        from influxdb_client import InfluxDBClient
        p = self.params
        return InfluxDBClient(url=p.get("url", "").strip().rstrip("/"), token=(p.get("token") or "").strip(),
                              org=(p.get("org") or "").strip(), timeout=10000)

    def write(self, records):
        from influxdb_client import Point, WritePrecision
        from influxdb_client.client.write_api import SYNCHRONOUS
        from influxdb_client.rest import ApiException
        pts = []
        for r in records:
            p = Point(r["measurement"])
            for k, v in r["tags"].items():
                p.tag(k, v)
            for k, v in r["fields"].items():
                p.field(k, v)
            pts.append(p.time(r["ts_ms"], WritePrecision.MS))
        try:
            with self._client() as c:
                c.write_api(write_options=SYNCHRONOUS).write(bucket=self.params["bucket"].strip(),
                                                            org=(self.params.get("org") or "").strip(),
                                                            record=pts, write_precision=WritePrecision.MS)
        except ApiException as e:
            if e.status in (400, 422):
                raise DataRejected(f"({e.status}) {_api_msg(e)}")
            raise RuntimeError(f"({e.status}) {_api_msg(e)}")

    supports_history = True

    def history(self, measurement, connection, fields, start, end, bucket_s):
        def fs(x):
            return '"' + str(x).replace("\\", "\\\\").replace('"', '\\"') + '"'
        flt = " or ".join(f"r._field == {fs(f)}" for f in fields)
        q = f"""
from(bucket: {fs(self.params['bucket'].strip())})
  |> range(start: {int(start)}, stop: {int(end) + 1})
  |> filter(fn: (r) => r._measurement == {fs(measurement)} and r.connection == {fs(connection)})
  |> filter(fn: (r) => {flt})
  |> filter(fn: (r) => types.isType(v: r._value, type: "float") or types.isType(v: r._value, type: "int") or types.isType(v: r._value, type: "bool"))
  |> map(fn: (r) => ({{r with _value: float(v: r._value)}}))
  |> aggregateWindow(every: {max(1, int(bucket_s))}s, fn: mean, createEmpty: false)
  |> keep(columns: ["_time", "_field", "_value"])"""
        q = 'import "types"\n' + q
        out = {f: [] for f in fields}
        with self._client() as c:
            for table in c.query_api().query(q, org=(self.params.get("org") or "").strip()):
                for rec in table.records:
                    out.setdefault(rec.get_field(), []).append([int(rec.get_time().timestamp() * 1000), rec.get_value()])
        for v in out.values():
            v.sort()
        return out

    def test(self):
        from influxdb_client import Point, WritePrecision
        from influxdb_client.client.write_api import SYNCHRONOUS
        from influxdb_client.rest import ApiException
        cfg = self.params
        with self._client() as c:
            if not c.ping():
                raise RuntimeError(f"InfluxDB unter {cfg.get('url')} nicht erreichbar (Ping fehlgeschlagen)")
            version = c.version()
            token = (cfg.get("token") or "").strip()
            hint = f"Token: {len(token)} Zeichen, beginnt mit '{token[:4]}…'" if token else "Token ist leer"
            bucket, org = cfg["bucket"].strip(), (cfg.get("org") or "").strip()
            try:
                buckets = c.buckets_api().find_buckets(name=bucket, org=org or None).buckets or []
            except ApiException as e:
                if e.status == 401:
                    raise RuntimeError(f"Token wird abgelehnt (401). {hint}. Token vollständig kopiert? "
                                       "Gehört er zu dieser InfluxDB?")
                if e.status == 404:
                    try:
                        orgs = [o.name for o in c.organizations_api().find_organizations()]
                    except Exception:
                        orgs = []
                    if org and orgs and org not in orgs:
                        raise RuntimeError(f"Organisation '{org}' nicht gefunden. Vorhanden: {', '.join(orgs)}")
                    raise RuntimeError(f"Bucket '{bucket}' nicht gefunden (Groß-/Kleinschreibung beachten)")
                raise RuntimeError(f"Bucket-Abfrage fehlgeschlagen ({e.status}): {_api_msg(e)}")
            if not buckets:
                raise RuntimeError(f"Bucket '{bucket}' in Organisation '{org}' nicht gefunden oder nicht sichtbar")
            p = Point("datacollector_selftest").field("ok", 1.0).time(time.time_ns(), WritePrecision.NS)
            try:
                c.write_api(write_options=SYNCHRONOUS).write(bucket=bucket, org=org, record=p)
            except ApiException as e:
                raise RuntimeError(f"Schreiben abgelehnt ({e.status}): {_api_msg(e)}. Token braucht Schreibrecht.")
        return {"info": f"InfluxDB {version}, Testpunkt in 'datacollector_selftest' geschrieben"}


# ======================================================================= SQL
_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,62}$")


class SqlTarget(Target):
    """Schreibt im 'langen' Format: eine Zeile pro Wert.

    Spalten: zeit (UTC), measurement, verbindung, feld, wert_num, wert_text, tags (JSON)
    Damit passen beliebig viele Variablen ohne Schemaänderung; Grafana kann direkt darauf abfragen.
    """
    default_port = 0
    paramstyle = "%s"
    fields_extra: list[Field] = []

    def __init_subclass__(cls, **kw):
        super().__init_subclass__(**kw)
        if cls.default_port:
            cls.fields = [
                Field("host", "Server", required=True),
                Field("port", "Port", "number", cls.default_port),
                Field("database", "Datenbank", required=True),
                Field("user", "Benutzer", required=True),
                Field("password", "Passwort", "password"),
                *cls.fields_extra,
                Field("table", "Tabelle", default="messwerte",
                      help="Wird automatisch angelegt, falls nicht vorhanden"),
            ]

    def __init__(self, params):
        super().__init__(params)
        self.conn = None
        self._table_ok = False

    @property
    def table(self):
        t = (self.params.get("table") or "messwerte").strip()
        if not _IDENT.match(t):
            raise ValueError("Tabellenname nur aus Buchstaben, Ziffern und _ (max. 63 Zeichen)")
        return t

    # --- je Datenbank ---
    def _open(self):
        raise NotImplementedError

    def _create_sql(self) -> list[str]:
        raise NotImplementedError

    def _ts(self, ts_ms):
        return dt.datetime.fromtimestamp(ts_ms / 1000, tz=dt.timezone.utc).replace(tzinfo=None)

    # --- gemeinsam ---
    def _conn(self):
        if self.conn is None:
            self.conn = self._open()
            self._table_ok = False
        if not self._table_ok:
            cur = self.conn.cursor()
            for sql in self._create_sql():
                cur.execute(sql)
            self.conn.commit()
            cur.close()
            self._table_ok = True
        return self.conn

    def close(self):
        if self.conn is not None:
            try:
                self.conn.close()
            except Exception:
                pass
            self.conn = None

    def _rows(self, records):
        rows = []
        for r in records:
            ts = self._ts(r["ts_ms"])
            tags = dict(r["tags"])
            verb = tags.pop("connection", "")
            tags_json = json.dumps(tags, ensure_ascii=False) if tags else None
            for feld, v in r["fields"].items():
                if isinstance(v, bool):
                    num, txt = (1.0 if v else 0.0), None
                elif isinstance(v, (int, float)):
                    num, txt = float(v), None
                else:
                    num, txt = None, str(v)[:1000]
                rows.append((ts, r["measurement"][:200], verb[:200], feld[:200], num, txt, tags_json))
        return rows

    def write(self, records):
        rows = self._rows(records)
        if not rows:
            return
        ph = ",".join([self.paramstyle] * 7)
        sql = (f"INSERT INTO {self.table} (zeit, measurement, verbindung, feld, wert_num, wert_text, tags) "
               f"VALUES ({ph})")
        try:
            c = self._conn()
            cur = c.cursor()
            cur.executemany(sql, rows)
            c.commit()
            cur.close()
        except Exception:
            self.close()  # beim nächsten Versuch neu verbinden
            raise

    supports_history = True
    #: SQL-Ausdruck: Sekunden seit 1970 (UTC) der Spalte zeit
    epoch_sql = ""

    def _hist_params(self, start, end):
        return (self._ts(start * 1000), self._ts(end * 1000))

    def history(self, measurement, connection, fields, start, end, bucket_s):
        b = max(1, int(bucket_s))
        ph = self.paramstyle
        fl = ",".join([ph] * len(fields))
        bucket = f"FLOOR({self.epoch_sql} / {b}) * {b}"
        sql = (f"SELECT feld, {bucket} AS t, AVG(wert_num) FROM {self.table} "
               f"WHERE verbindung = {ph} AND feld IN ({fl}) AND zeit >= {ph} AND zeit <= {ph} AND wert_num IS NOT NULL "
               f"GROUP BY feld, {bucket} ORDER BY 2")
        t0, t1 = self._hist_params(start, end)
        out = {f: [] for f in fields}
        c = self._conn()
        cur = c.cursor()
        try:
            self._prepare_session(cur)
            cur.execute(sql, (connection, *fields, t0, t1))
            for feld, t, avg in cur.fetchall():
                out.setdefault(feld, []).append([int(float(t)) * 1000, float(avg)])
        finally:
            cur.close()
            c.rollback()
        return out

    def _prepare_session(self, cur):
        pass

    def test(self):
        self.close()
        c = self._conn()
        cur = c.cursor()
        cur.execute(f"SELECT COUNT(*) FROM {self.table}")
        n = cur.fetchone()[0]
        cur.close()
        c.rollback()
        self.close()
        return {"info": f"Verbindung OK, Tabelle '{self.table}' vorhanden ({n} Zeilen)"}


def mssql_credentials(p: dict) -> dict:
    auth = p.get("auth") or "SQL-Server-Login"
    if auth.startswith("Windows (Konto"):
        return {}  # integrierte Windows-Anmeldung (SSPI) mit dem Konto, unter dem der Collector läuft
    return {"user": p.get("user") or "", "password": p.get("password") or ""}


class MssqlTarget(SqlTarget):
    type_id = "mssql"
    label = "Microsoft SQL Server"
    description = "Eine Zeile pro Wert in der Tabelle (zeit UTC, measurement, verbindung, feld, wert_num, wert_text, tags)."
    default_port = 1433
    fields_extra = [Field("instance", "Instanzname", help="Nur bei benannter Instanz ohne festen Port"),
                    Field("auth", "Anmeldung", "select", "SQL-Server-Login",
              options=["SQL-Server-Login", "Windows (Konto des Programms/Dienstes)", "Windows-Benutzer (DOMÄNE\\Benutzer)"],
              help="Windows: nur wenn der Collector unter Windows läuft. 'Konto des Dienstes' = integrierte Anmeldung ohne Passwort.")]

    def _open(self):
        import pymssql
        p = self.params
        server = p["host"] + (f"\\{p['instance']}" if p.get("instance") else "")
        kw = dict(server=server, database=p["database"], login_timeout=10, timeout=30, autocommit=False,
                  **mssql_credentials(p))
        if not p.get("instance"):
            kw["port"] = str(int(p.get("port") or 1433))
        return pymssql.connect(**kw)

    epoch_sql = "CAST(DATEDIFF_BIG(SECOND, '1970-01-01', zeit) AS FLOAT)"

    def _create_sql(self):
        t = self.table
        return [f"""IF OBJECT_ID(N'{t}', N'U') IS NULL BEGIN
            CREATE TABLE {t} (
                id BIGINT IDENTITY(1,1) PRIMARY KEY,
                zeit DATETIME2(3) NOT NULL,
                measurement NVARCHAR(200) NOT NULL,
                verbindung NVARCHAR(200) NOT NULL,
                feld NVARCHAR(200) NOT NULL,
                wert_num FLOAT NULL,
                wert_text NVARCHAR(1000) NULL,
                tags NVARCHAR(MAX) NULL);
            CREATE INDEX ix_{t}_feld_zeit ON {t} (measurement, feld, zeit);
            END"""]


class MariaDbTarget(SqlTarget):
    type_id = "mariadb"
    label = "MariaDB / MySQL"
    description = "Eine Zeile pro Wert in der Tabelle (zeit UTC, measurement, verbindung, feld, wert_num, wert_text, tags)."
    default_port = 3306

    def _open(self):
        import pymysql
        p = self.params
        return pymysql.connect(host=p["host"], port=int(p.get("port") or 3306), user=p["user"],
                               password=p.get("password") or "", database=p["database"], connect_timeout=10,
                               read_timeout=30, write_timeout=30, autocommit=False, charset="utf8mb4")

    epoch_sql = "UNIX_TIMESTAMP(zeit)"

    def _prepare_session(self, cur):
        cur.execute("SET time_zone = '+00:00'")  # zeit ist UTC gespeichert

    def _create_sql(self):
        t = self.table
        return [f"""CREATE TABLE IF NOT EXISTS `{t}` (
                id BIGINT AUTO_INCREMENT PRIMARY KEY,
                zeit DATETIME(3) NOT NULL,
                measurement VARCHAR(200) NOT NULL,
                verbindung VARCHAR(200) NOT NULL,
                feld VARCHAR(200) NOT NULL,
                wert_num DOUBLE NULL,
                wert_text VARCHAR(1000) NULL,
                tags TEXT NULL,
                INDEX ix_feld_zeit (measurement(100), feld(100), zeit)
            ) CHARACTER SET utf8mb4"""]


class PostgresTarget(SqlTarget):
    type_id = "postgres"
    label = "PostgreSQL"
    description = "Eine Zeile pro Wert in der Tabelle (zeit UTC, measurement, verbindung, feld, wert_num, wert_text, tags)."
    default_port = 5432
    fields_extra = [Field("sslmode", "SSL", "select", "prefer", options=["disable", "prefer", "require"])]

    def _open(self):
        import psycopg
        p = self.params
        return psycopg.connect(host=p["host"], port=int(p.get("port") or 5432), dbname=p["database"],
                               user=p["user"], password=p.get("password") or "", connect_timeout=10,
                               sslmode=p.get("sslmode") or "prefer")

    def _ts(self, ts_ms):
        return dt.datetime.fromtimestamp(ts_ms / 1000, tz=dt.timezone.utc)

    epoch_sql = "EXTRACT(EPOCH FROM zeit)"

    def _create_sql(self):
        t = self.table
        return [f"""CREATE TABLE IF NOT EXISTS {t} (
                id BIGSERIAL PRIMARY KEY,
                zeit TIMESTAMPTZ NOT NULL,
                measurement VARCHAR(200) NOT NULL,
                verbindung VARCHAR(200) NOT NULL,
                feld VARCHAR(200) NOT NULL,
                wert_num DOUBLE PRECISION NULL,
                wert_text VARCHAR(1000) NULL,
                tags JSONB NULL)""",
                f"CREATE INDEX IF NOT EXISTS ix_{t}_feld_zeit ON {t} (measurement, feld, zeit)"]

    def _rows(self, records):
        return super()._rows(records)


# MSSQL: Benutzer optional (Windows-Anmeldung)
MssqlTarget.fields = [Field(f.key, f.label + (" (bei SQL-Login)" if f.key in ("user", "password") else ""), f.type,
                            f.default, False if f.key == "user" else f.required, f.options, f.help)
                      for f in MssqlTarget.fields]

TARGET_TYPES: dict[str, type[Target]] = {c.type_id: c for c in (InfluxTarget, MssqlTarget, MariaDbTarget, PostgresTarget)}


# ============================================================ Worker/Manager
class TargetWorker:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.id = cfg["id"]
        self.target = TARGET_TYPES[cfg["type"]](cfg["params"])
        self.buffer: collections.deque = collections.deque()
        self.lock = threading.Lock()
        self.status = {"ok": None, "last_error": None, "last_write": None, "written": 0, "dropped": 0}
        self._stop = threading.Event()
        self.thread = threading.Thread(target=self._run, name=f"target-{self.id}", daemon=True)
        self.thread.start()

    def add(self, records):
        with self.lock:
            free = MAX_BUFFER - len(self.buffer)
            if len(records) > free:
                self.status["dropped"] += len(records) - max(free, 0)
                records = records[:max(free, 0)]
            self.buffer.extend(records)

    def stop(self):
        self._stop.set()

    def _run(self):
        while not self._stop.wait(2):
            self.flush()
        self.flush()
        self.target.close()

    def flush(self):
        with self.lock:
            batch = [self.buffer[i] for i in range(min(BATCH, len(self.buffer)))]
        if not batch:
            return
        try:
            self.target.write(batch)
            ok = True
        except DataRejected as e:
            ok = False
            msg = f"{len(batch)} Datensätze verworfen: {e}"[:400]
            log.error("[%s] %s", self.cfg["name"], msg)
            self.status["dropped"] += len(batch)
            self.status.update(ok=False, last_error=msg)
        except Exception as e:
            msg = f"{type(e).__name__}: {str(e).splitlines()[0] if str(e) else ''}"[:400]
            if self.status.get("last_error") != msg:
                log.warning("[%s] Schreibfehler: %s", self.cfg["name"], msg)
            self.status.update(ok=False, last_error=msg)
            return
        with self.lock:
            for _ in range(min(len(batch), len(self.buffer))):
                self.buffer.popleft()
        if ok:
            self.status["written"] += len(batch)
            self.status.update(ok=True, last_error=None, last_write=time.time())

    def snapshot(self):
        with self.lock:
            return {**self.status, "buffered": len(self.buffer)}


class TargetManager:
    def __init__(self):
        self.workers: dict[int, TargetWorker] = {}
        self.lock = threading.Lock()

    def reload(self):
        with self.lock:
            cfgs = {t["id"]: t for t in store.list_targets() if t["enabled"] and t["type"] in TARGET_TYPES}
            for tid in list(self.workers):
                w = self.workers[tid]
                if tid not in cfgs or cfgs[tid] != w.cfg:
                    w.stop()
                    del self.workers[tid]
            for tid, cfg in cfgs.items():
                if tid not in self.workers:
                    self.workers[tid] = TargetWorker(cfg)

    def stop_all(self):
        with self.lock:
            for w in self.workers.values():
                w.stop()
            self.workers.clear()

    def dispatch(self, target_ids: list[int], records: list[dict]):
        """target_ids leer = in alle aktiven Ziele schreiben."""
        with self.lock:
            workers = [w for tid, w in self.workers.items() if not target_ids or tid in target_ids]
        for w in workers:
            w.add(records)

    def status(self):
        out = {}
        for t in store.list_targets():
            w = self.workers.get(t["id"])
            out[t["id"]] = {"name": t["name"], "type": t["type"], "enabled": t["enabled"],
                            **(w.snapshot() if w else {"ok": None, "written": 0, "buffered": 0, "dropped": 0,
                                                       "last_error": None})}
        return out


targets = TargetManager()
