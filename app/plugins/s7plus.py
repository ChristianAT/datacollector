"""Siemens S7-1200 / S7-1200 G2 / S7-1500 über S7CommPlus (Bibliothek: s7commplus).

Unterstützt symbolische Adressen ("Daten.Temperatur", auch in optimierten DBs)
und absolute Adressen (DB1.DBD0, MW10, ...). Bei der S7-1200 G2 ist sichere
PG/HMI-Kommunikation Pflicht, daher steht TLS standardmäßig auf "auto".
"""
from __future__ import annotations

import logging
import threading

from .base import ConnectionPlugin, Field, safe_path
from . import _s7common as s7c

log = logging.getLogger(__name__)


class S7PlusPlugin(ConnectionPlugin):
    type_id = "s7plus"
    label = "Siemens S7 (S7CommPlus)"
    description = ("S7-1200 (auch G2) und S7-1500 über S7CommPlus. Symbolischer Zugriff auch auf "
                   "optimierte Bausteine. PUT/GET muss dafür nicht freigegeben sein.")
    supports_browse = True
    connection_fields = [
        Field("host", "IP-Adresse der SPS", required=True),
        Field("port", "Port", "number", 102),
        Field("tls", "TLS", "select", "auto", options=["auto", "an", "aus"],
              help="S7-1200 G2: 'auto' oder 'an'. Ältere 1200 ohne TLS: 'aus'."),
        Field("tls_ca", "CA-/SPS-Zertifikat (PEM-Pfad im Container)", help="Optional, im Datenordner. Leer = Zertifikat wird beim ersten Verbinden gemerkt und danach geprüft (Trust on first use)."),
        Field("tls_fingerprint", "Zertifikat-Fingerprint (SHA-256)", help="Optional statt CA-Datei."),
        Field("password", "Passwort Zugriffsschutz / Legitimation", "password",
              help="Nur wenn in der CPU ein Schutzlevel mit Passwort aktiv ist."),
        Field("username", "Benutzername (Benutzerverwaltung)", help="Nur bei G2 mit lokaler Benutzerverwaltung."),
        Field("timeout", "Timeout (s)", "number", 5),
    ]
    variable_fields = [
        Field("address", "Adresse", required=True,
              help="Symbolisch: Datenbaustein.Variable (z. B. PV_Daten.Leistung) – oder absolut: DB1.DBD0, MW10, M0.1"),
        Field("datatype", "Datentyp (nur absolut)", "select", "auto", options=s7c.DATATYPE_NAMES),
    ]

    _lock = threading.Lock()

    def __init__(self, params):
        super().__init__(params)
        self.client = None

    def connect(self):
        from s7commplus import Client
        p = self.params
        tls = {"auto": "auto", "an": True, "aus": False}.get(str(p.get("tls", "auto")), "auto")
        c = Client()
        kwargs = dict(port=int(p.get("port") or 102), use_tls=tls,
                      timeout=float(p.get("timeout") or 5))
        if p.get("tls_ca"):
            kwargs["tls_ca"] = safe_path(p["tls_ca"])
        if p.get("tls_fingerprint"):
            kwargs["tls_cert_fingerprint"] = p["tls_fingerprint"]
        if p.get("password") and not p.get("username"):
            kwargs["password"] = p["password"]
        c.connect(p["host"], **kwargs)
        if not p.get("tls_ca") and not p.get("tls_fingerprint"):
            self._trust_on_first_use(c, p)
        if p.get("password") and p.get("username"):
            c.authenticate(p["password"], username=p["username"])
        self.client = c

    @staticmethod
    def _trust_on_first_use(c, p):
        """Ohne CA/Fingerprint: Zertifikat beim ersten Verbinden merken, danach Abweichungen ablehnen."""
        from .. import store
        try:
            fp = c.peer_certificate_fingerprint()
        except Exception:
            fp = None
        fp = fp.hex() if fp else ""
        key = f"{p['host']}:{int(p.get('port') or 102)}"
        known = store.get_setting("s7_tofu", {}) or {}
        if key not in known:
            if fp:
                known[key] = fp
                store.set_setting("s7_tofu", known)
            return
        if known[key] != fp:
            try:
                c.disconnect()
            except Exception:
                pass
            raise ConnectionError(
                ("Die SPS meldet sich ohne TLS, beim ersten Verbinden lief TLS. " if not fp else
                 "Das TLS-Zertifikat der SPS hat sich geändert (möglicher Angriff oder neue SPS/Firmware). ")
                + f"Gemerkt: {known[key]}" + (f", jetzt: {fp}" if fp else "")
                + ". Wenn die Änderung gewollt ist, den neuen Fingerprint im Feld „Zertifikat-Fingerprint“ eintragen.")

    def disconnect(self):
        if self.client is not None:
            try:
                self.client.disconnect()
            except Exception:
                pass
            self.client = None

    def _read_abs(self, area, db, start, size):
        if area == "DB":
            return self.client.db_read(db, start, size)
        from s7commplus.protocol import Ids
        rid = {"M": Ids.NATIVE_THE_M_AREA_RID, "I": Ids.NATIVE_THE_I_AREA_RID,
               "Q": Ids.NATIVE_THE_Q_AREA_RID}[area]
        return self.client.read_area(rid, start, size)

    def read(self, variables):
        symbolic = [v for v in variables if not s7c.is_absolute(v["address"])]
        absolute = [v for v in variables if s7c.is_absolute(v["address"])]
        results = {}
        if symbolic:
            names = [v["address"].strip() for v in symbolic]
            try:
                values = self.client.read_values(names)
                for v, val in zip(symbolic, values):
                    results[v["id"]] = val
            except Exception as batch_err:
                # Fallback: einzeln lesen, damit ein Tippfehler nicht alles blockiert
                if not self.client.connected:
                    raise
                for v in symbolic:
                    try:
                        results[v["id"]] = self.client.read_value(v["address"].strip())
                    except Exception as e:
                        results[v["id"]] = e
                log.debug("Batch-Lesen fehlgeschlagen: %s", batch_err)
        if absolute:
            results.update(s7c.read_grouped(absolute, self._read_abs))
        return results

    def browse(self):
        out = []
        for item in self.client.browse():
            name = item.get("name")
            out.append({"name": name, "label": name, "info": str(item.get("data_type", "")),
                        "params": {"address": name, "datatype": "auto"}})
        return out

    def info(self):
        c = self.client
        d = {}
        for attr in ("tls_active", "protocol_version", "protection_level"):
            try:
                d[attr] = str(getattr(c, attr))
            except Exception:
                pass
        try:
            d["device"] = str(c.device_info)
        except Exception:
            pass
        return d
