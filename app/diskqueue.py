"""Festplatten-Puffer für ein Schreibziel (SQLite-Datei im Datenordner).

Hält Datensätze, die gerade nicht geschrieben werden können, auch über Neustarts.
Die Größe ist auf max_mb begrenzt; ist sie erreicht, werden die ältesten Datensätze verworfen.
"""
from __future__ import annotations

import json
import os
import sqlite3
import threading


class DiskQueue:
    def __init__(self, path: str, max_mb: float):
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        self.path = path
        self.max_bytes = max(10, float(max_mb)) * 1024 * 1024
        self.lock = threading.Lock()
        self.db = sqlite3.connect(path, check_same_thread=False, timeout=30)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=NORMAL")
        self.db.execute("CREATE TABLE IF NOT EXISTS q (id INTEGER PRIMARY KEY AUTOINCREMENT, data TEXT NOT NULL)")
        self.db.commit()
        self._count = self.db.execute("SELECT COUNT(*) FROM q").fetchone()[0]

    def __len__(self):
        return self._count

    def used_bytes(self) -> int:
        with self.lock:
            pc = self.db.execute("PRAGMA page_count").fetchone()[0]
            free = self.db.execute("PRAGMA freelist_count").fetchone()[0]
            ps = self.db.execute("PRAGMA page_size").fetchone()[0]
        return (pc - free) * ps

    def put(self, records: list[dict]) -> int:
        """Speichert Datensätze, gibt die Zahl verworfener (älteste) zurück."""
        if not records:
            return 0
        dropped = 0
        with self.lock:
            self.db.executemany("INSERT INTO q(data) VALUES (?)",
                                [(json.dumps(r, separators=(",", ":"), default=str),) for r in records])
            self._count += len(records)
            self.db.commit()
            # Größenbegrenzung: älteste Einträge verwerfen
            pc = self.db.execute("PRAGMA page_count").fetchone()[0]
            free = self.db.execute("PRAGMA freelist_count").fetchone()[0]
            ps = self.db.execute("PRAGMA page_size").fetchone()[0]
            used = (pc - free) * ps
            if used > self.max_bytes and self._count:
                n = max(int(self._count * (1 - self.max_bytes * 0.95 / used)), len(records))
                n = min(n, self._count)
                self.db.execute("DELETE FROM q WHERE id IN (SELECT id FROM q ORDER BY id LIMIT ?)", (n,))
                self._count -= n
                dropped = n
                self.db.commit()
        return dropped

    def peek(self, n: int) -> tuple[list[int], list[dict]]:
        with self.lock:
            rows = self.db.execute("SELECT id, data FROM q ORDER BY id LIMIT ?", (n,)).fetchall()
        return [r[0] for r in rows], [json.loads(r[1]) for r in rows]

    def remove_upto(self, last_id: int, n: int):
        with self.lock:
            cur = self.db.execute("DELETE FROM q WHERE id <= ?", (last_id,))
            self._count = max(0, self._count - (cur.rowcount if cur.rowcount >= 0 else n))
            self.db.commit()
            if self._count == 0:
                self.db.execute("PRAGMA wal_checkpoint(TRUNCATE)")

    def close(self):
        with self.lock:
            try:
                self.db.close()
            except Exception:
                pass
