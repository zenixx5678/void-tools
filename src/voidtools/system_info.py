"""Системная информация Windows: метрики, диски, процессы, автозагрузка."""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import psutil

from voidtools.paths import project_root

CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0


# --------------------------------------------------------------------- format
def format_bytes(value: float | int | None) -> str:
    try:
        number = float(value or 0)
    except (TypeError, ValueError):
        return "0 Б"
    if number < 1024:
        return f"{int(number)} Б"
    for unit in ("КБ", "МБ", "ГБ", "ТБ"):
        number /= 1024.0
        if number < 1024 or unit == "ТБ":
            if number >= 100:
                return f"{number:.0f} {unit}"
            return f"{number:.1f}".replace(".", ",") + f" {unit}"
    return f"{number:.1f} {unit}"


def format_uptime(seconds: float) -> str:
    seconds = max(0, int(seconds))
    days, rem = divmod(seconds, 86400)
    hours, rem = divmod(rem, 3600)
    minutes = rem // 60
    if days:
        return f"{days} д {hours} ч"
    if hours:
        return f"{hours} ч {minutes} мин"
    return f"{minutes} мин"


def format_time(iso: str) -> str:
    try:
        dt = datetime.fromisoformat(iso)
    except Exception:
        return iso
    now = datetime.now()
    if dt.date() == now.date():
        return "сегодня, " + dt.strftime("%H:%M")
    if dt.year == now.year:
        return dt.strftime("%d.%m, %H:%M")
    return dt.strftime("%d.%m.%Y, %H:%M")


from datetime import datetime  # noqa: E402  (нужен для format_time)


# -------------------------------------------------------------------- metrics
def system_drive() -> str:
    root = os.environ.get("SystemDrive", "C:")
    return root + "\\" if not root.endswith("\\") else root


def snapshot() -> dict[str, Any]:
    """Быстрый снимок состояния ПК (без блокирующих вызовов)."""
    cpu = psutil.cpu_percent(interval=None)
    vm = psutil.virtual_memory()
    try:
        du = psutil.disk_usage(system_drive())
        disk_used, disk_total, disk_percent = du.used, du.total, du.percent
    except OSError:
        disk_used = disk_total = 0
        disk_percent = 0.0
    try:
        boot = psutil.boot_time()
        uptime = time.time() - boot
    except Exception:
        uptime = 0.0
    return {
        "cpu": cpu,
        "ram_used": vm.used,
        "ram_total": vm.total,
        "ram_percent": vm.percent,
        "disk_used": disk_used,
        "disk_total": disk_total,
        "disk_percent": disk_percent,
        "uptime": uptime,
        "processes": len(psutil.pids()),
    }


def health(metrics: dict[str, Any]) -> tuple[int, str, str]:
    """Оценка состояния: (балл 0-100, ярлык, уровень)."""
    score = 100.0
    cpu, ram, disk = metrics["cpu"], metrics["ram_percent"], metrics["disk_percent"]
    if cpu > 70:
        score -= min(20, (cpu - 70) * 0.5)
    if ram > 75:
        score -= min(25, (ram - 75) * 0.8)
    if disk > 85:
        score -= min(30, (disk - 85) * 1.5)
    score_i = max(0, min(100, int(round(score))))
    if score_i >= 80:
        return score_i, "Отлично", "ok"
    if score_i >= 55:
        return score_i, "Хорошо", "warn"
    return score_i, "Требует внимания", "bad"


def drives() -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    if os.name != "nt":
        return result
    for letter in "CDEFGHIJKLMNOPQRSTUVWXYZ":
        path = f"{letter}:\\"
        if not os.path.exists(path):
            continue
        try:
            usage = psutil.disk_usage(path)
            if usage.total <= 0:
                continue
            result.append({
                "letter": letter,
                "total": usage.total,
                "used": usage.used,
                "free": usage.free,
                "percent": round(usage.percent, 1),
            })
        except OSError:
            continue
    return result


def top_processes(limit: int = 5) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for proc in psutil.process_iter(["pid", "name", "memory_info"]):
        try:
            info = proc.info
            name = info.get("name") or "?"
            rss = info["memory_info"].rss if info.get("memory_info") else 0
            items.append({"pid": info["pid"], "name": name, "ram": rss})
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue
    items.sort(key=lambda p: p["ram"], reverse=True)
    return items[:limit]


# --------------------------------------------------------------- known folders
def downloads_dir() -> str:
    if os.name == "nt":
        try:
            import winreg
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders",
            ) as key:
                value, _ = winreg.QueryValueEx(key, "{374DE290-123F-4565-9164-39C4925E467B}")
                path = Path(os.path.expandvars(value))
                if path.is_dir():
                    return str(path)
        except Exception:
            pass
    fallback = Path.home() / "Downloads"
    return str(fallback)


# ------------------------------------------------------------------- startup
def startup_entries() -> list[dict[str, str]]:
    """Список автозагрузки (только чтение, ничего не меняем)."""
    entries: list[dict[str, str]] = []
    if os.name != "nt":
        return entries
    try:
        import winreg
    except ImportError:
        return entries

    registry_locations = [
        ("HKCU", winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run"),
        ("HKLM", winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Run"),
        ("HKLM (32-bit)", winreg.HKEY_LOCAL_MACHINE, r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Run"),
    ]
    for label, hive, subkey in registry_locations:
        try:
            with winreg.OpenKey(hive, subkey, 0, winreg.KEY_READ) as key:
                index = 0
                while True:
                    try:
                        name, value, _ = winreg.EnumValue(key, index)
                    except OSError:
                        break
                    index += 1
                    if not name or not isinstance(value, str):
                        continue
                    entries.append({"name": name, "command": value, "source": f"Реестр · {label}"})
        except OSError:
            continue

    folders = [
        ("Папка автозагрузки", Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"),
        ("Общая автозагрузка", Path(os.environ.get("PROGRAMDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"),
    ]
    for label, folder in folders:
        try:
            if not folder.is_dir():
                continue
            for item in sorted(folder.iterdir(), key=lambda p: p.name.lower()):
                if item.is_file():
                    entries.append({"name": item.stem, "command": str(item), "source": label})
        except OSError:
            continue
    return entries


def _autostart_command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --minimized'
    entry = project_root() / "run_void.py"
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    exe = pythonw if pythonw.exists() else Path(sys.executable)
    return f'"{exe}" "{entry}" --minimized'


def autostart_enabled() -> bool:
    if os.name != "nt":
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run") as key:
            winreg.QueryValueEx(key, "VOID Tools")
            return True
    except OSError:
        return False
    except Exception:
        return False


def set_autostart(enabled: bool) -> tuple[bool, str]:
    if os.name != "nt":
        return False, "Автозапуск поддерживается только в Windows"
    try:
        import winreg
        subkey = r"Software\Microsoft\Windows\CurrentVersion\Run"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, subkey, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                winreg.SetValueEx(key, "VOID Tools", 0, winreg.REG_SZ, _autostart_command())
            else:
                try:
                    winreg.DeleteValue(key, "VOID Tools")
                except FileNotFoundError:
                    pass
        return True, "Автозапуск включён" if enabled else "Автозапуск выключен"
    except Exception as exc:
        return False, f"Не удалось изменить автозапуск: {exc}"


def open_in_explorer(path: str | Path) -> None:
    target = str(path)
    try:
        if os.path.isdir(target):
            os.startfile(target)  # type: ignore[attr-defined]
        else:
            subprocess.Popen(["explorer", "/select,", target])
    except Exception:
        pass
