"""Umgang mit maskierten Geheimnissen ("********") aus der Oberfläche.

Die Oberfläche bekommt gespeicherte Passwörter/Tokens nie zu sehen, nur SECRET. Schickt sie SECRET zurück,
wird der gespeicherte Wert eingesetzt – aber nur, wenn sich das Ziel (Adresse, Port, Verschlüsselung) nicht
geändert hat. Sonst könnte man die Adresse auf einen eigenen Rechner umstellen und sich das Passwort schicken lassen.
"""
from __future__ import annotations

SECRET = "********"

# Felder, die bestimmen, wohin bzw. wie ein Passwort gesendet wird
ADDRESS_KEYS = {
    "host", "port", "url", "base_url", "server", "instance", "webhook", "endpoint", "serial_port",
    "tls", "sslmode", "verify_tls", "tls_ca", "tls_fingerprint", "security", "security_mode", "security_policy",
    "protocol", "mode", "auth", "version", "database", "knxkeys_file", "secure", "ssl_ca",
}


class SecretReuseError(ValueError):
    pass


def _norm(v):
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v).strip()


def merge(new: dict, old: dict | None, address_keys=ADDRESS_KEYS) -> dict:
    old = old or {}
    uses = [k for k, v in new.items() if v == SECRET and old.get(k)]
    if uses:
        changed = [k for k in address_keys if (k in new or k in old) and _norm(new.get(k)) != _norm(old.get(k))]
        if changed:
            raise SecretReuseError("Adresse bzw. Verbindungsart geändert (" + ", ".join(sorted(changed)) +
                                   ") – bitte Passwort/Token aus Sicherheitsgründen neu eingeben")
    return {k: (old.get(k, "") if v == SECRET else v) for k, v in new.items()}
