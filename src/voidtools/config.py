"""Настройки приложения: одна JSON-схема, валидация и атомарная запись."""

from __future__ import annotations

import copy
import json
import os
import sys
from pathlib import Path
from typing import Any

from voidtools.paths import data_dir

DEFAULTS: dict[str, Any] = {
    "downloads_dir": "",
    "sort_by_date": False,
    "content_detection": False,
    "confirm_before_clean": True,
    "minimize_to_tray": True,
    "autostart": False,
    "auto_sort_enabled": False,
    "auto_sort_minutes": 30,
    "temp_min_age_hours": 24,
    "window_w": 1300,
    "window_h": 840,
    "tray_hint_shown": False,
}

_INTS = {"auto_sort_minutes", "temp_min_age_hours", "window_w", "window_h"}
_BOOLS = {"sort_by_date", "content_detection", "confirm_before_clean",
          "minimize_to_tray", "autostart", "auto_sort_enabled", "tray_hint_shown"}


class Config:
    def __init__(self, path: str | os.PathLike | None = None):
        self.path = Path(path) if path else data_dir() / "settings.json"
        self.data: dict[str, Any] = copy.deepcopy(DEFAULTS)
        self.load()

    # ------------------------------------------------------------------ load
    def load(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        raw: dict[str, Any] = {}
        if self.path.exists():
            try:
                text = self.path.read_text(encoding="utf-8").strip()
                if text:
                    parsed = json.loads(text)
                    if isinstance(parsed, dict):
                        raw = parsed
            except Exception:
                backup = self.path.with_suffix(".corrupt.json")
                try:
                    os.replace(self.path, backup)
                except OSError:
                    pass
                raw = {}
        merged = copy.deepcopy(DEFAULTS)
        for key, value in raw.items():
            if key not in DEFAULTS:
                continue
            default = DEFAULTS[key]
            try:
                if isinstance(default, bool):
                    if isinstance(value, bool):
                        merged[key] = value
                elif isinstance(default, int):
                    if isinstance(value, (int, float)) and not isinstance(value, bool):
                        merged[key] = int(value)
                elif isinstance(default, str):
                    if isinstance(value, str):
                        merged[key] = value
            except Exception:
                pass
        merged["auto_sort_minutes"] = max(1, min(1440, int(merged["auto_sort_minutes"])))
        merged["temp_min_age_hours"] = max(1, min(720, int(merged["temp_min_age_hours"])))
        self.data = merged
        if not self.path.exists():
            self.save()

    # ------------------------------------------------------------------ save
    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        tmp.write_text(json.dumps(self.data, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.path)

    # ------------------------------------------------------------------- api
    def get(self, key: str, default: Any = None) -> Any:
        return self.data.get(key, DEFAULTS.get(key, default))

    def set(self, key: str, value: Any, save: bool = True) -> None:
        self.data[key] = value
        if save:
            self.save()

    def update(self, values: dict[str, Any], save: bool = True) -> None:
        self.data.update(values)
        if save:
            self.save()

    def reset(self) -> None:
        self.data = copy.deepcopy(DEFAULTS)
        self.save()


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))
