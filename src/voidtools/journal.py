"""Единый журнал операций: сортировки, очистка, отмены."""

from __future__ import annotations

import json
import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from voidtools.paths import data_dir

MAX_ENTRIES = 500


class Journal:
    def __init__(self, path: str | os.PathLike | None = None):
        self.path = Path(path) if path else data_dir() / "journal.json"
        self.entries: list[dict[str, Any]] = []
        self.load()

    def load(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        try:
            if self.path.exists():
                text = self.path.read_text(encoding="utf-8").strip()
                data = json.loads(text) if text else []
                if isinstance(data, list):
                    self.entries = [e for e in data if isinstance(e, dict)]
        except Exception:
            self.entries = []

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        tmp.write_text(json.dumps(self.entries[-MAX_ENTRIES:], indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.path)

    # ------------------------------------------------------------------- api
    def add(self, kind: str, title: str, detail: str = "", meta: dict[str, Any] | None = None,
            moves: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        entry: dict[str, Any] = {
            "id": uuid.uuid4().hex[:12],
            "ts": datetime.now().isoformat(timespec="seconds"),
            "kind": kind,
            "title": title,
            "detail": detail,
            "meta": meta or {},
            "moves": moves or [],
            "undone": False,
        }
        self.entries.append(entry)
        self.entries = self.entries[-MAX_ENTRIES:]
        self.save()
        return entry

    def update(self, entry: dict[str, Any]) -> None:
        for i, existing in enumerate(self.entries):
            if existing.get("id") == entry.get("id"):
                self.entries[i] = entry
                break
        self.save()

    def all(self, newest_first: bool = True) -> list[dict[str, Any]]:
        items = list(self.entries)
        return list(reversed(items)) if newest_first else items

    def last_undoable_sort(self) -> dict[str, Any] | None:
        for entry in reversed(self.entries):
            if entry.get("kind") == "sort" and not entry.get("undone") and entry.get("moves"):
                return entry
        return None

    def clear(self) -> None:
        self.entries = []
        self.save()
