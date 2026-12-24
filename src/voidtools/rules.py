"""Правила сортировки: значения по умолчанию, загрузка, сохранение, CRUD."""

from __future__ import annotations

import copy
import json
import os
from pathlib import Path
from typing import Any

from voidtools.paths import data_dir

DEFAULT_RULES: dict[str, dict[str, Any]] = {
    "Images": {
        "folder": "Images",
        "extensions": [".jpg", ".jpeg", ".png", ".gif", ".bmp", ".svg", ".webp", ".ico", ".tiff", ".raw", ".heic"],
        "name_contains": [], "regex": [],
    },
    "Videos": {
        "folder": "Videos",
        "extensions": [".mp4", ".avi", ".mkv", ".mov", ".wmv", ".flv", ".webm", ".m4v", ".ts", ".mpg", ".mpeg"],
        "name_contains": [], "regex": [],
    },
    "Documents": {
        "folder": "Documents",
        "extensions": [".doc", ".docx", ".txt", ".odt", ".rtf", ".pages", ".md"],
        "name_contains": [], "regex": [],
    },
    "Spreadsheets": {
        "folder": "Documents/Spreadsheets",
        "extensions": [".xls", ".xlsx", ".csv", ".ods", ".numbers"],
        "name_contains": [], "regex": [],
    },
    "Presentations": {
        "folder": "Documents/Presentations",
        "extensions": [".ppt", ".pptx", ".odp", ".key"],
        "name_contains": [], "regex": [],
    },
    "Books": {
        "folder": "Books",
        "extensions": [".epub", ".fb2", ".mobi", ".djvu", ".azw3"],
        "name_contains": [], "regex": [],
    },
    "PDF_Books": {
        "folder": "PDF/Books",
        "extensions": [".pdf"],
        "name_contains": ["book", "книга", "учебник", "tutorial", "guide", "manual"],
        "regex": [r"(?i)(book|guide|tutorial|manual|учебник)"],
        "size_min_mb": 5,
    },
    "PDF_Articles": {
        "folder": "PDF/Articles",
        "extensions": [".pdf"],
        "name_contains": ["article", "статья", "paper", "journal"],
        "regex": [r"(?i)(article|paper|journal|статья)"],
        "size_max_mb": 5,
    },
    "PDF_Scans": {
        "folder": "PDF/Scans",
        "extensions": [".pdf"],
        "name_contains": ["scan", "скан", "copy", "копия"],
        "regex": [r"(?i)(scan|скан|copy)"],
    },
    "PDF_Forms": {
        "folder": "PDF/Forms",
        "extensions": [".pdf"],
        "name_contains": ["form", "форма", "заявление", "договор", "contract", "invoice", "receipt"],
        "regex": [r"(?i)(form|заявка|заявление|договор|contract|invoice|receipt|счет)"],
    },
    "PDF_Other": {
        "folder": "PDF/Other",
        "extensions": [".pdf"],
        "name_contains": [], "regex": [],
        "is_default_pdf": True,
    },
    "Archives": {
        "folder": "Archives",
        "extensions": [".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz"],
        "name_contains": [], "regex": [],
    },
    "Audio": {
        "folder": "Audio",
        "extensions": [".mp3", ".wav", ".flac", ".aac", ".ogg", ".wma", ".m4a", ".opus"],
        "name_contains": [], "regex": [],
    },
    "Programs": {
        "folder": "Programs",
        "extensions": [".exe", ".msi", ".app", ".dmg", ".deb", ".rpm", ".apk"],
        "name_contains": [], "regex": [],
    },
    "Code": {
        "folder": "Code",
        "extensions": [".py", ".js", ".html", ".css", ".cpp", ".java", ".c", ".h", ".php", ".sql", ".json",
                       ".xml", ".yaml", ".yml", ".ts", ".jsx", ".tsx", ".go", ".rs", ".rb", ".sh", ".bat", ".ps1"],
        "name_contains": [], "regex": [],
    },
    "Fonts": {
        "folder": "Fonts",
        "extensions": [".ttf", ".otf", ".woff", ".woff2", ".eot"],
        "name_contains": [], "regex": [],
    },
    "Models3D": {
        "folder": "Models3D",
        "extensions": [".stl", ".obj", ".fbx", ".blend", ".3ds", ".dae", ".glb", ".gltf"],
        "name_contains": [], "regex": [],
    },
    "Subtitles": {
        "folder": "Subtitles",
        "extensions": [".srt", ".sub", ".ass", ".vtt", ".ssa"],
        "name_contains": [], "regex": [],
    },
    "ISO_DiscImages": {
        "folder": "ISO",
        "extensions": [".iso", ".img", ".vmdk", ".vhd", ".vhdx", ".bin", ".cue", ".nrg"],
        "name_contains": [], "regex": [],
    },
    "Torrents": {
        "folder": "Torrents",
        "extensions": [".torrent"],
        "name_contains": [], "regex": [],
    },
}


class RulesManager:
    def __init__(self, path: str | os.PathLike | None = None):
        self.path = Path(path) if path else data_dir() / "rules.json"
        self.rules: dict[str, dict[str, Any]] = {}
        self.load()

    def load(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self.rules = copy.deepcopy(DEFAULT_RULES)
            self.save()
            return
        try:
            text = self.path.read_text(encoding="utf-8").strip()
            data = json.loads(text) if text else {}
            if isinstance(data, dict) and data:
                self.rules = {str(k): v for k, v in data.items() if isinstance(v, dict)}
            else:
                self.rules = copy.deepcopy(DEFAULT_RULES)
                self.save()
        except Exception:
            backup = self.path.with_suffix(".corrupt.json")
            try:
                os.replace(self.path, backup)
            except OSError:
                pass
            self.rules = copy.deepcopy(DEFAULT_RULES)
            self.save()

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        tmp.write_text(json.dumps(self.rules, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.path)

    # ------------------------------------------------------------------- CRUD
    def all(self) -> dict[str, dict[str, Any]]:
        return self.rules

    def get(self, category: str) -> dict[str, Any] | None:
        return self.rules.get(category)

    def set_rule(self, category: str, rule: dict[str, Any]) -> None:
        self.rules[category] = rule
        self.save()

    def remove(self, category: str) -> bool:
        if category in self.rules:
            del self.rules[category]
            self.save()
            return True
        return False

    def reset(self) -> None:
        self.rules = copy.deepcopy(DEFAULT_RULES)
        self.save()
