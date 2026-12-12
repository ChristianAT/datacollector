"""Gemeinsame HTTP-Hilfen für HTTP/REST, Shelly, Tasmota, Home Assistant, IP-Symcon."""
from __future__ import annotations

import json

from .mqtt import _leaves, convert, json_path

MAX_BROWSE = 3000


def session(params: dict, auth_mode: str | None = None):
    import requests
    from requests.auth import HTTPBasicAuth, HTTPDigestAuth
    s = requests.Session()
    s.verify = params.get("verify_tls", "ja") != "nein"
    mode = auth_mode or params.get("auth") or "keine"
    user, pw = params.get("username") or "", params.get("password") or ""
    if mode == "Basic" and user:
        s.auth = HTTPBasicAuth(user, pw)
    elif mode == "Digest" and user:
        s.auth = HTTPDigestAuth(user, pw)
    elif mode == "Bearer-Token" and params.get("token"):
        s.headers["Authorization"] = f"Bearer {params['token']}"
    for line in str(params.get("headers") or "").splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            s.headers[k.strip()] = v.strip()
    return s


def get_json(sess, url, timeout, method="GET", body=None):
    shown = url.split("?", 1)[0]  # Abfrageteil kann Passwörter enthalten (Tasmota)
    r = sess.request(method, url, timeout=timeout, data=body.encode() if isinstance(body, str) and body else None)
    if r.status_code == 401:
        raise PermissionError(f"HTTP 401 – Anmeldung abgelehnt ({shown})")
    if r.status_code >= 400:
        raise ConnectionError(f"HTTP {r.status_code} {r.reason} ({shown})")
    try:
        return r.json()
    except ValueError:
        return r.text.strip()


def extract(doc, path: str, dtype: str):
    val = json_path(doc, path) if path else doc
    if isinstance(val, (dict, list)) and not path:
        raise ValueError("Antwort ist JSON – bitte JSON-Pfad angeben")
    return convert(val, dtype)


def leaves_items(doc, make_params, prefix_label=""):
    items = []
    if isinstance(doc, (dict, list)):
        for path, val in _leaves(doc):
            if isinstance(val, (int, float, bool)) or (isinstance(val, str) and len(val) < 60):
                items.append({"name": path.replace("[", "_").replace("]", "").replace(":", "_"),
                              "label": f"{prefix_label}{path}", "info": str(val)[:40], "params": make_params(path)})
            if len(items) >= MAX_BROWSE:
                break
    return items


__all__ = ["session", "get_json", "extract", "leaves_items", "json"]
