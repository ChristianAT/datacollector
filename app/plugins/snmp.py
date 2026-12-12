"""SNMP v1/v2c/v3 (Bibliothek: pysnmp). Liest OIDs, z. B. von USV, Switches, NAS, Druckern."""
from __future__ import annotations

import asyncio

from .base import ConnectionPlugin, Field

AUTH = {"keine": "USM_AUTH_NONE", "MD5": "USM_AUTH_HMAC96_MD5", "SHA": "USM_AUTH_HMAC96_SHA",
        "SHA-256": "USM_AUTH_HMAC192_SHA256", "SHA-512": "USM_AUTH_HMAC384_SHA512"}
PRIV = {"keine": "USM_PRIV_NONE", "DES": "USM_PRIV_CBC56_DES", "AES-128": "USM_PRIV_CFB128_AES",
        "AES-256": "USM_PRIV_CFB256_AES"}
MAX_BROWSE = 3000
CHUNK = 20


def _convert(val, dtype):
    from pysnmp.proto import rfc1902
    cls = type(val).__name__
    if cls in ("NoSuchObject", "NoSuchInstance", "EndOfMibView", "Null"):
        raise KeyError("OID nicht vorhanden")
    if isinstance(val, (rfc1902.Integer32, rfc1902.Integer, rfc1902.Counter32, rfc1902.Counter64,
                        rfc1902.Gauge32, rfc1902.Unsigned32, rfc1902.TimeTicks)):
        out = int(val)
        if dtype == "text":
            return str(out)
        return out
    if isinstance(val, rfc1902.OctetString):
        txt = val.asOctets().decode("utf-8", "replace") if all(32 <= b < 127 or b in (9, 10, 13) for b in val.asOctets()) \
            else val.prettyPrint()
        txt = txt.strip()
        if dtype in ("auto", "zahl"):
            try:
                return float(txt)
            except ValueError:
                if dtype == "zahl":
                    raise ValueError(f"Keine Zahl: {txt!r}")
        return txt
    return val.prettyPrint()


class SnmpPlugin(ConnectionPlugin):
    type_id = "snmp"
    label = "SNMP"
    description = ("SNMP v1/v2c/v3 – z. B. USV (Akkustand, Last), Switches (Traffic-Zähler), NAS, Drucker. "
                   "Variablen suchen durchläuft den OID-Baum ab der Start-OID.")
    supports_browse = True
    connection_fields = [
        Field("host", "IP-Adresse", required=True),
        Field("port", "Port", "number", 161),
        Field("version", "Version", "select", "v2c", options=["v1", "v2c", "v3"]),
        Field("community", "Community (v1/v2c)", "password", "public"),
        Field("v3_user", "Benutzer (v3)"),
        Field("v3_auth", "Authentifizierung (v3)", "select", "SHA", options=list(AUTH)),
        Field("v3_auth_pw", "Auth-Passwort (v3)", "password"),
        Field("v3_priv", "Verschlüsselung (v3)", "select", "AES-128", options=list(PRIV)),
        Field("v3_priv_pw", "Priv-Passwort (v3)", "password"),
        Field("browse_root", "Suchen ab OID", default="1.3.6.1.2.1",
              help="1.3.6.1.2.1 = Standard-MIB, 1.3.6.1.4.1 = Herstellerbereich, 1.3.6.1.2.1.33 = USV-MIB"),
        Field("timeout", "Timeout (s)", "number", 2),
    ]
    variable_fields = [
        Field("oid", "OID", required=True, help="z. B. 1.3.6.1.2.1.1.3.0 (Laufzeit) oder 1.3.6.1.2.1.2.2.1.10.1 (ifInOctets Port 1)"),
        Field("datatype", "Datentyp", "select", "auto", options=["auto", "zahl", "text"]),
    ]

    def __init__(self, params):
        super().__init__(params)
        self.loop = None
        self.engine = None

    def _run(self, coro):
        return self.loop.run_until_complete(coro)

    def connect(self):
        from pysnmp.hlapi.v3arch import asyncio as h
        self.h = h
        p = self.params
        self.loop = asyncio.new_event_loop()
        self.engine = h.SnmpEngine()
        ver = p.get("version") or "v2c"
        if ver == "v3":
            if not p.get("v3_user"):
                raise ValueError("Benutzer (v3) fehlt")
            auth = getattr(h, AUTH.get(p.get("v3_auth") or "SHA", "USM_AUTH_HMAC96_SHA"))
            priv = getattr(h, PRIV.get(p.get("v3_priv") or "keine", "USM_PRIV_NONE"))
            self.auth = h.UsmUserData(p["v3_user"], authKey=p.get("v3_auth_pw") or None,
                                      privKey=p.get("v3_priv_pw") or None, authProtocol=auth, privProtocol=priv)
        else:
            self.auth = h.CommunityData(p.get("community") or "public", mpModel=0 if ver == "v1" else 1)
        self.target = self._run(h.UdpTransportTarget.create(
            (p["host"].strip(), int(p.get("port") or 161)), timeout=float(p.get("timeout") or 2), retries=1))
        # Verbindungsprobe: sysUpTime
        self._get(["1.3.6.1.2.1.1.3.0"])

    def disconnect(self):
        try:
            if self.engine is not None:
                self.engine.close_dispatcher()
        except Exception:
            pass
        if self.loop is not None:
            try:
                pending = asyncio.all_tasks(self.loop)
                for t in pending:
                    t.cancel()
                if pending:
                    self.loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
            except Exception:
                pass
            self.loop.close()
        self.loop = self.engine = None

    def _get(self, oids):
        h = self.h
        err, status, index, binds = self._run(h.get_cmd(
            self.engine, self.auth, self.target, h.ContextData(), *[h.ObjectType(h.ObjectIdentity(o)) for o in oids]))
        if err:
            hint = " (IP, Port, Community bzw. v3-Zugang prüfen)" if "timeout" in str(err).lower() else ""
            raise ConnectionError(f"SNMP: {err}{hint}")
        if status:
            bad = oids[int(index) - 1] if index and int(index) <= len(oids) else "?"
            raise KeyError(f"SNMP-Fehler {status.prettyPrint()} bei {bad}")
        return [b[1] for b in binds]

    def read(self, variables):
        out, todo = {}, []
        for v in variables:
            oid = str(v.get("oid") or "").strip().lstrip(".")
            if not oid:
                out[v["id"]] = ValueError("OID fehlt")
            else:
                todo.append((v, oid))
        for i in range(0, len(todo), CHUNK):
            chunk = todo[i:i + CHUNK]
            try:
                vals = self._get([o for _, o in chunk])
            except KeyError:
                # v1: eine fehlende OID lässt die ganze Anfrage scheitern -> einzeln lesen
                vals = []
                for _, o in chunk:
                    try:
                        vals.append(self._get([o])[0])
                    except KeyError as e:
                        vals.append(e)
            for (v, _), val in zip(chunk, vals):
                try:
                    if isinstance(val, Exception):
                        raise val
                    out[v["id"]] = _convert(val, v.get("datatype") or "auto")
                except Exception as e:
                    out[v["id"]] = e
        return out

    def browse(self):
        h = self.h
        root = (self.params.get("browse_root") or "1.3.6.1.2.1").strip().lstrip(".")
        bulk = (self.params.get("version") or "v2c") != "v1"

        async def walk():
            items = []
            gen = h.bulk_walk_cmd(self.engine, self.auth, self.target, h.ContextData(), 0, 25,
                                  h.ObjectType(h.ObjectIdentity(root)), lexicographicMode=False) if bulk else \
                h.walk_cmd(self.engine, self.auth, self.target, h.ContextData(),
                           h.ObjectType(h.ObjectIdentity(root)), lexicographicMode=False)
            async for err, status, _idx, binds in gen:
                if err:
                    raise ConnectionError(f"SNMP: {err}")
                if status:
                    break
                for oid, val in binds:
                    try:
                        conv = _convert(val, "auto")
                    except Exception:
                        continue
                    o = str(oid)
                    items.append({"name": o.replace(".", "_"), "label": o, "info": str(conv)[:40],
                                  "params": {"oid": o, "datatype": "auto"}})
                if len(items) >= MAX_BROWSE:
                    break
            return items
        return self._run(walk())
