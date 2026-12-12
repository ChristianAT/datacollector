"""Basis für Verbindungs-Plugins.

Ein neuer Verbindungstyp = eine neue Datei in app/plugins/ mit einer Klasse,
die von ConnectionPlugin erbt. Sie wird beim Start automatisch gefunden.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field, asdict
from typing import Any


@dataclass
class Field:
    """Beschreibt ein Eingabefeld, aus dem die WebUI das Formular baut."""
    key: str
    label: str
    type: str = "text"          # text | number | password | bool | select
    default: Any = None
    required: bool = False
    options: list[str] = field(default_factory=list)
    help: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


class ConnectionPlugin(ABC):
    #: eindeutiger Schlüssel, z. B. "s7plus"
    type_id: str = ""
    #: Anzeigename in der WebUI
    label: str = ""
    description: str = ""
    #: Parameter der Verbindung (IP, Port, ...)
    connection_fields: list[Field] = []
    #: Parameter einer Variable (Adresse, Datentyp, ...)
    variable_fields: list[Field] = []
    #: kann das Plugin Variablen im Gerät suchen?
    supports_browse: bool = False

    def __init__(self, params: dict[str, Any]):
        self.params = params

    @abstractmethod
    def connect(self) -> None: ...

    @abstractmethod
    def disconnect(self) -> None: ...

    @abstractmethod
    def read(self, variables: list[dict]) -> dict[int, Any]:
        """Liest alle Variablen. Rückgabe: {variable_id: wert}.
        Einzelne fehlerhafte Variablen dürfen als Exception-Objekt zurückkommen."""

    def browse(self) -> list[dict]:
        raise NotImplementedError

    def info(self) -> dict:
        return {}

    @classmethod
    def describe(cls) -> dict:
        return {
            "type_id": cls.type_id,
            "label": cls.label,
            "description": cls.description,
            "connection_fields": [f.to_dict() for f in cls.connection_fields],
            "variable_fields": [f.to_dict() for f in cls.variable_fields],
            "supports_browse": cls.supports_browse,
        }


def safe_path(path: str) -> str:
    """Pfad zu einer Zertifikats-/Schlüsseldatei nur aus erlaubten Ordnern zulassen
    (Datenordner, /certs, /etc/ssl), damit über Einstellungen keine beliebigen Dateien gelesen werden."""
    import os
    p = os.path.realpath(os.path.expanduser(str(path).strip()))
    data = os.path.dirname(os.path.realpath(os.environ.get("COLLECTOR_DB", "/data/collector.db")))
    allowed = [data, "/certs", "/etc/ssl", "/usr/local/share/ca-certificates"]
    if not any(p == a or p.startswith(a.rstrip(os.sep) + os.sep) for a in allowed):
        raise ValueError(f"Zertifikatsdateien bitte in den Datenordner legen ({data})")
    if not os.path.isfile(p):
        raise ValueError(f"Datei nicht gefunden: {p}")
    return p
