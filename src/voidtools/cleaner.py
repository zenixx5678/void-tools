"""Безопасная очистка: предпросмотр (scan) и применение (clean)."""

from __future__ import annotations

import ctypes
import os
import subprocess
import time
from ctypes import wintypes
from pathlib import Path
from typing import Any, Callable

from voidtools.system_info import CREATE_NO_WINDOW

CATEGORIES: list[dict[str, str]] = [
    {
        "id": "temp",
        "title": "Временные файлы",
        "desc": "Файлы в %TEMP% старше заданного срока. Заблокированные системой пропускаются.",
        "glyph": "TMP",
        "accent": "violet",
    },
    {
        "id": "thumbnails",
        "title": "Кэш миниатюр",
        "desc": "Базы thumbcache_*.db Проводника. Windows пересоздаст их автоматически.",
        "glyph": "THM",
        "accent": "cyan",
    },
    {
        "id": "recycle",
        "title": "Корзина",
        "desc": "Безвозвратно освобождает всё, что находится в корзине.",
        "glyph": "REC",
        "accent": "amber",
    },
    {
        "id": "dns",
        "title": "DNS-кэш",
        "desc": "Сброс кэша доменных имён (ipconfig /flushdns). Безопасно и мгновенно.",
        "glyph": "DNS",
        "accent": "blue",
    },
]


# ------------------------------------------------------------------ recycle bin
class _SHQUERYRBINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("i64Size", ctypes.c_longlong),
        ("i64NumItems", ctypes.c_longlong),
    ]


def recycle_bin_info() -> tuple[int, int]:
    """(байты, количество элементов) в корзине; (0, 0) при недоступности."""
    if os.name != "nt":
        return 0, 0
    info = _SHQUERYRBINFO()
    info.cbSize = ctypes.sizeof(info)
    try:
        shell32 = ctypes.windll.shell32
        shell32.SHQueryRecycleBinW.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(_SHQUERYRBINFO)]
        shell32.SHQueryRecycleBinW.restype = ctypes.c_long
        hr = shell32.SHQueryRecycleBinW(None, ctypes.byref(info))
        if hr != 0:
            return 0, 0
        return int(info.i64Size), int(info.i64NumItems)
    except Exception:
        return 0, 0


def empty_recycle_bin() -> bool:
    if os.name != "nt":
        return False
    try:
        shell32 = ctypes.windll.shell32
        shell32.SHEmptyRecycleBinW.argtypes = [wintypes.HWND, wintypes.LPCWSTR, wintypes.DWORD]
        shell32.SHEmptyRecycleBinW.restype = ctypes.c_long
        flags = 0x00000001 | 0x00000002 | 0x00000004  # no confirm | no progress | no sound
        return shell32.SHEmptyRecycleBinW(None, None, flags) == 0
    except Exception:
        return False


def flush_dns() -> bool:
    try:
        result = subprocess.run(
            ["ipconfig", "/flushdns"],
            capture_output=True,
            text=True,
            timeout=30,
            creationflags=CREATE_NO_WINDOW,
        )
        return result.returncode == 0
    except Exception:
        return False


# ------------------------------------------------------------------ file scans
def _temp_root() -> Path | None:
    raw = os.environ.get("TEMP") or os.environ.get("TMP")
    if not raw:
        return None
    path = Path(raw)
    return path if path.is_dir() else None


def _iter_files(root: Path):
    for current, _dirs, files in os.walk(root):
        for name in files:
            yield Path(current) / name


def _temp_files(age_hours: int) -> list[tuple[Path, int]]:
    root = _temp_root()
    if root is None:
        return []
    cutoff = time.time() - age_hours * 3600
    result: list[tuple[Path, int]] = []
    for path in _iter_files(root):
        try:
            st = path.stat()
            if st.st_mtime <= cutoff and st.st_size >= 0:
                result.append((path, st.st_size))
        except OSError:
            continue
    return result


def _thumbnail_dir() -> Path | None:
    local = os.environ.get("LOCALAPPDATA")
    if not local:
        return None
    path = Path(local) / "Microsoft" / "Windows" / "Explorer"
    return path if path.is_dir() else None


def _thumbnail_files() -> list[tuple[Path, int]]:
    folder = _thumbnail_dir()
    if folder is None:
        return []
    result: list[tuple[Path, int]] = []
    try:
        for item in folder.iterdir():
            if item.is_file() and item.name.lower().startswith("thumbcache_") and item.suffix.lower() == ".db":
                try:
                    result.append((item, item.stat().st_size))
                except OSError:
                    continue
    except OSError:
        pass
    return result


# ----------------------------------------------------------------------- scan
def scan(category_ids: list[str] | None = None, age_hours: int = 24) -> dict[str, dict[str, int]]:
    """Предпросмотр: сколько места освободит каждая категория. Ничего не удаляет."""
    wanted = list(category_ids) if category_ids is not None else [c["id"] for c in CATEGORIES]
    out: dict[str, dict[str, int]] = {}
    for cid in wanted:
        if cid == "temp":
            files = _temp_files(age_hours)
            out[cid] = {"bytes": sum(size for _, size in files), "count": len(files)}
        elif cid == "thumbnails":
            files = _thumbnail_files()
            out[cid] = {"bytes": sum(size for _, size in files), "count": len(files)}
        elif cid == "recycle":
            size, count = recycle_bin_info()
            out[cid] = {"bytes": size, "count": count}
        elif cid == "dns":
            out[cid] = {"bytes": 0, "count": 1}
        else:
            out[cid] = {"bytes": 0, "count": 0}
    return out


# ---------------------------------------------------------------------- clean
def _unlink(path: Path) -> tuple[int, bool]:
    """Удалить файл. Возвращает (освобождено байт, была ли ошибка)."""
    try:
        size = path.stat().st_size
    except OSError:
        return 0, False
    try:
        path.unlink()
        return size, False
    except PermissionError:
        return 0, False  # файл занят — тихо пропускаем
    except OSError:
        return 0, True


def clean(category_ids: list[str], age_hours: int = 24,
          progress: Callable[[int, int, str], None] | None = None) -> dict[str, Any]:
    """Выполнить очистку выбранных категорий. Возвращает подробный отчёт."""
    report: dict[str, Any] = {"items": {}, "bytes": 0, "count": 0, "errors": 0}
    total_steps = len(category_ids)

    for index, cid in enumerate(category_ids):
        if progress:
            progress(index, total_steps, cid)
        item = {"bytes": 0, "count": 0, "errors": 0, "ok": True}

        if cid == "temp":
            for path, _size in _temp_files(age_hours):
                freed, error = _unlink(path)
                if freed:
                    item["bytes"] += freed
                    item["count"] += 1
                if error:
                    item["errors"] += 1
            # убрать пустые подпапки TEMP (кроме корня)
            root = _temp_root()
            if root is not None:
                for current, dirs, files in os.walk(root, topdown=False):
                    cur = Path(current)
                    if cur == root:
                        continue
                    try:
                        if not any(cur.iterdir()):
                            cur.rmdir()
                    except OSError:
                        pass

        elif cid == "thumbnails":
            for path, _size in _thumbnail_files():
                freed, error = _unlink(path)
                if freed:
                    item["bytes"] += freed
                    item["count"] += 1
                if error:
                    item["errors"] += 1

        elif cid == "recycle":
            size, count = recycle_bin_info()
            ok = empty_recycle_bin()
            item["ok"] = ok
            if ok:
                item["bytes"] = size
                item["count"] = count

        elif cid == "dns":
            ok = flush_dns()
            item["ok"] = ok

        else:
            item["ok"] = False

        report["items"][cid] = item
        report["bytes"] += item["bytes"]
        report["count"] += item["count"]
        report["errors"] += item["errors"]

    if progress:
        progress(total_steps, total_steps, "")
    return report
