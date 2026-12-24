"""Пути к ресурсам и данным приложения (работает из исходников и из .exe)."""

from __future__ import annotations

import os
import sys
from pathlib import Path


def project_root() -> Path:
    """Каталог рядом с exe (frozen) или корень репозитория (dev)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def resource_root() -> Path:
    """Каталог, внутри которого лежит папка assets (в onefile это _MEIPASS)."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    return Path(__file__).resolve().parents[2]


def asset(*parts: str) -> Path:
    rel = Path(*parts)
    candidate = resource_root() / "assets" / rel
    if candidate.exists():
        return candidate
    return project_root() / "assets" / rel


def is_portable() -> bool:
    if os.environ.get("VOIDTOOLS_PORTABLE") == "1":
        return True
    return (project_root() / "portable.flag").exists()


def data_dir() -> Path:
    override = os.environ.get("VOIDTOOLS_DATA_DIR")
    if override:
        path = Path(override)
    elif is_portable():
        path = project_root() / "data"
    else:
        base = os.environ.get("APPDATA") or str(Path.home())
        path = Path(base) / "VOID Tools"
    path.mkdir(parents=True, exist_ok=True)
    return path


def icon_path(filename: str = "void.ico") -> Path:
    return asset(filename)
