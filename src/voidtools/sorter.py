"""Движок сортировки: план (dry-run), применение, отмена сессии."""

from __future__ import annotations

import fnmatch
import os
import re
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

from voidtools.journal import Journal

IGNORE_PATTERNS = [
    "*.tmp", "*.crdownload", "*.part", "*.download", "*.partial",
    "desktop.ini", "thumbs.db", ".ds_store", "~$*", "*.tmp.*",
]


def is_ignored(filename: str) -> bool:
    lower = filename.lower()
    return any(fnmatch.fnmatch(lower, pattern.lower()) for pattern in IGNORE_PATTERNS)


# ------------------------------------------------------------- content magic
_MAGIC: list[tuple[bytes, str]] = [
    (b"%PDF-", ".pdf"),
    (b"\x89PNG\r\n\x1a\n", ".png"),
    (b"\xff\xd8\xff", ".jpg"),
    (b"GIF87a", ".gif"),
    (b"GIF89a", ".gif"),
    (b"Rar!\x1a\x07", ".rar"),
    (b"7z\xbc\xaf\x27\x1c", ".7z"),
    (b"\x1f\x8b", ".gz"),
    (b"ID3", ".mp3"),
    (b"fLaC", ".flac"),
    (b"OggS", ".ogg"),
]
# Форматы-«контейнеры» (docx, xlsx, jar, apk…) тоже начинаются с PK, их не переопределяем.
_ZIP_LIKE_KEEP = {".docx", ".xlsx", ".pptx", ".odt", ".ods", ".odp", ".jar", ".apk", ".epub", ".zip"}


def detect_real_ext(path: str | os.PathLike) -> str | None:
    """Определить реальный тип по сигнатуре. Возвращает расширение или None."""
    try:
        with open(path, "rb") as handle:
            head = handle.read(16)
    except OSError:
        return None
    if not head:
        return None
    current = Path(path).suffix.lower()
    if head.startswith(b"RIFF") and head[8:12] == b"WEBP":
        return ".webp"
    if head.startswith(b"PK\x03\x04"):
        return None if current in _ZIP_LIKE_KEEP else ".zip"
    for signature, ext in _MAGIC:
        if head.startswith(signature):
            if ext == ".png" and current == ".png":
                return ext
            return ext
    return None


# ----------------------------------------------------------------- matching
def _size_mb(path: str) -> float:
    try:
        return os.path.getsize(path) / (1024 * 1024)
    except OSError:
        return 0.0


def _regex_any(patterns: list[str], text: str) -> bool:
    for pattern in patterns or []:
        try:
            if re.search(pattern, text, re.IGNORECASE):
                return True
        except re.error:
            continue
    return False


def _conditions_match(filename: str, path: str, conditions: dict[str, Any], real_ext: str | None) -> bool:
    logic = str(conditions.get("logic", "AND")).upper()
    checks: list[bool] = []
    lower = filename.lower()
    for cond in conditions.get("rules", []):
        ctype = cond.get("type", "")
        if ctype == "extension":
            exts = [e.lower() for e in cond.get("extensions", [])]
            target = (real_ext or Path(filename).suffix).lower()
            checks.append(target in exts)
        elif ctype == "name_contains":
            checks.append(any(str(k).lower() in lower for k in cond.get("keywords", [])))
        elif ctype == "regex":
            checks.append(_regex_any(cond.get("patterns", []), filename))
        elif ctype == "size_min":
            checks.append(_size_mb(path) >= float(cond.get("value", 0)))
        elif ctype == "size_max":
            checks.append(_size_mb(path) <= float(cond.get("value", float("inf"))))
        elif ctype == "not_extension":
            exts = [e.lower() for e in cond.get("extensions", [])]
            checks.append(not any(lower.endswith(e) for e in exts))
        else:
            checks.append(False)
    if not checks:
        return True
    return all(checks) if logic == "AND" else any(checks)


def match_rule(filename: str, path: str, rule: dict[str, Any], real_ext: str | None = None) -> bool:
    """Подходит ли файл под правило (без учёта default-PDF)."""
    if rule.get("is_default_pdf"):
        return False
    lower = filename.lower()
    extensions = [str(e).lower() for e in rule.get("extensions", [])]
    if real_ext:
        ext_ok = real_ext.lower() in extensions
    else:
        ext_ok = any(lower.endswith(e) for e in extensions)
    if extensions and not ext_ok:
        return False
    if "size_min_mb" in rule or "size_max_mb" in rule:
        size = _size_mb(path)
        if "size_min_mb" in rule and size < float(rule["size_min_mb"]):
            return False
        if "size_max_mb" in rule and size > float(rule["size_max_mb"]):
            return False
    conditions = rule.get("conditions")
    if conditions:
        return _conditions_match(filename, path, conditions, real_ext)
    keywords = rule.get("name_contains") or []
    regexes = rule.get("regex") or []
    if keywords or regexes:
        if any(str(k).lower() in lower for k in keywords):
            return True
        return _regex_any(regexes, filename)
    return True


def match_category(filename: str, path: str, rules: dict[str, dict[str, Any]],
                   real_ext: str | None = None) -> tuple[str, dict[str, Any]] | None:
    for category, rule in rules.items():
        if not isinstance(rule, dict):
            continue
        if match_rule(filename, path, rule, real_ext):
            return category, rule
    if filename.lower().endswith(".pdf") or (real_ext or "").lower() == ".pdf":
        for category, rule in rules.items():
            if isinstance(rule, dict) and rule.get("is_default_pdf"):
                return category, rule
    return None


def _folder_for(rule: dict[str, Any], category: str) -> str:
    return str(rule.get("folder") or category).strip().replace("\\", "/").strip("/") or category


# ----------------------------------------------------------------------- plan
def build_plan(folder: str, rules: dict[str, dict[str, Any]], *,
               sort_by_date: bool = False, content_detection: bool = False) -> dict[str, Any]:
    """Построить план перемещений, ничего не меняя на диске."""
    folder = os.path.abspath(folder)
    plan: dict[str, Any] = {
        "folder": folder,
        "exists": os.path.isdir(folder),
        "moves": [],
        "skipped": [],
        "total_bytes": 0,
    }
    if not os.path.isdir(folder):
        return plan

    try:
        entries = sorted(os.scandir(folder), key=lambda e: e.name.lower())
    except OSError:
        return plan

    for entry in entries:
        try:
            if not entry.is_file(follow_symlinks=False):
                continue
        except OSError:
            continue
        filename = entry.name
        source = os.path.join(folder, filename)
        if is_ignored(filename):
            plan["skipped"].append({"name": filename, "reason": "игнорируется"})
            continue
        try:
            size = entry.stat(follow_symlinks=False).st_size
        except OSError:
            size = 0
        real_ext = detect_real_ext(source) if content_detection else None
        match = match_category(filename, source, rules, real_ext)
        if match is None:
            plan["skipped"].append({"name": filename, "reason": "нет подходящего правила"})
            continue
        category, rule = match
        folder_name = _folder_for(rule, category)
        if sort_by_date:
            try:
                stamp = datetime.fromtimestamp(entry.stat(follow_symlinks=False).st_mtime)
                folder_name = os.path.join(folder_name, stamp.strftime("%Y-%m"))
            except OSError:
                pass
        dest_dir = os.path.join(folder, *folder_name.split("/"))
        dest = os.path.join(dest_dir, filename)
        conflict = os.path.exists(dest)
        plan["moves"].append({
            "name": filename,
            "source": source,
            "dest": dest,
            "dest_dir": dest_dir,
            "category": category,
            "size": size,
            "conflict": conflict,
            "real_ext": real_ext,
        })
        plan["total_bytes"] += size
    return plan


def execute_plan(plan: dict[str, Any]) -> dict[str, Any]:
    """Переместить файлы по плану, не трогая журнал. Возвращает список перемещений и ошибок."""
    moves: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    moved_bytes = 0

    for item in plan.get("moves", []):
        source = item["source"]
        dest_dir = item["dest_dir"]
        dest = item["dest"]
        try:
            os.makedirs(dest_dir, exist_ok=True)
            if os.path.exists(dest):
                base, ext = os.path.splitext(dest)
                counter = 1
                while os.path.exists(dest):
                    dest = f"{base}_{counter}{ext}"
                    counter += 1
            if os.path.normcase(os.path.abspath(source)) == os.path.normcase(os.path.abspath(dest)):
                continue
            shutil.move(source, dest)
            moves.append({"src": source, "dst": dest, "name": item["name"], "category": item["category"]})
            moved_bytes += int(item.get("size", 0))
        except Exception as exc:  # noqa: BLE001
            errors.append({"name": item.get("name", ""), "error": str(exc)})
    return {"moves": moves, "errors": errors, "bytes": moved_bytes}


def apply_plan(plan: dict[str, Any], journal: Journal) -> dict[str, Any]:
    """Выполнить план: переместить файлы и записать сессию в журнал."""
    folder = plan.get("folder", "")
    outcome = execute_plan(plan)
    moves, errors, moved_bytes = outcome["moves"], outcome["errors"], outcome["bytes"]

    detail = f"Перемещено файлов: {len(moves)}"
    if errors:
        detail += f", ошибок: {len(errors)}"
    entry = journal.add(
        "sort",
        f"Сортировка: {folder}",
        detail=detail,
        meta={
            "folder": folder,
            "moved": len(moves),
            "errors": len(errors),
            "skipped": len(plan.get("skipped", [])),
            "bytes": moved_bytes,
        },
        moves=moves,
    )
    return {"moved": len(moves), "errors": errors, "entry": entry, "bytes": moved_bytes}


# ----------------------------------------------------------------------- undo
def undo_last_sort(journal: Journal) -> dict[str, Any] | None:
    """Отменить последнюю сортировку (вернуть файлы на прежние места)."""
    entry = journal.last_undoable_sort()
    if entry is None:
        return None
    restored = 0
    failed = 0
    remaining: list[dict[str, Any]] = []
    for move in reversed(entry.get("moves", [])):
        src, dst = move.get("src", ""), move.get("dst", "")
        try:
            if dst and os.path.exists(dst):
                if os.path.exists(src):
                    remaining.append(move)
                    failed += 1
                    continue
                os.makedirs(os.path.dirname(src), exist_ok=True)
                shutil.move(dst, src)
                restored += 1
            else:
                failed += 1  # файл уже перемещён/удалён пользователем
        except Exception:  # noqa: BLE001
            remaining.append(move)
            failed += 1
    remaining.reverse()
    entry["moves"] = remaining
    entry["undone"] = not remaining
    journal.update(entry)

    folder = entry.get("meta", {}).get("folder", "")
    detail = f"Возвращено файлов: {restored}"
    if failed:
        detail += f", не удалось: {failed}"
    journal.add("undo", f"Отмена сортировки: {folder}", detail=detail,
                meta={"restored": restored, "failed": failed, "ref": entry.get("id")})
    return {"restored": restored, "failed": failed, "entry": entry}
