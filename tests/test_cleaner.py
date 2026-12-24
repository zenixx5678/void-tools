import os
import time

from voidtools import cleaner, system_info


def test_format_bytes():
    assert system_info.format_bytes(0) == "0 Б"
    assert system_info.format_bytes(512) == "512 Б"
    assert system_info.format_bytes(1536) == "1,5 КБ"
    assert system_info.format_bytes(5 * 1024 * 1024).endswith("МБ")
    assert system_info.format_bytes(3 * 1024 ** 3).endswith("ГБ")
    assert system_info.format_bytes(2 * 1024 ** 4).endswith("ТБ")


def test_format_uptime():
    assert system_info.format_uptime(59) == "0 мин"
    assert system_info.format_uptime(3660) == "1 ч 1 мин"
    assert system_info.format_uptime(90061) == "1 д 1 ч"


def test_format_time_does_not_crash():
    assert system_info.format_time("2026-01-02T03:04:05")
    assert system_info.format_time("garbage") == "garbage"


def _prepare_temp(tmp_path, monkeypatch):
    temp_root = tmp_path / "TempRoot"
    temp_root.mkdir()
    old = time.time() - 48 * 3600
    fresh = time.time()
    f_old = temp_root / "old.tmp"
    f_old.write_bytes(b"a" * 1000)
    os.utime(f_old, (old, old))
    sub = temp_root / "sub"
    sub.mkdir()
    f_sub = sub / "nested.log"
    f_sub.write_bytes(b"b" * 2000)
    os.utime(f_sub, (old, old))
    f_new = temp_root / "fresh.tmp"
    f_new.write_bytes(b"c" * 3000)
    os.utime(f_new, (fresh, fresh))
    monkeypatch.setenv("TEMP", str(temp_root))
    monkeypatch.setenv("TMP", str(temp_root))
    return temp_root, temp_root, sub, f_new


def test_scan_temp_only_counts_old_files(tmp_path, monkeypatch):
    _root, _temp_root, _sub, _fresh = _prepare_temp(tmp_path, monkeypatch)
    result = cleaner.scan(["temp"], age_hours=24)
    assert result["temp"]["count"] == 2
    assert result["temp"]["bytes"] == 3000
    assert (tmp_path / "TempRoot" / "old.tmp").exists()  # scan ничего не удаляет


def test_clean_temp_removes_only_old_files_and_empty_subdirs(tmp_path, monkeypatch):
    _root, temp_root, sub, fresh = _prepare_temp(tmp_path, monkeypatch)
    report = cleaner.clean(["temp"], age_hours=24)
    assert report["items"]["temp"]["ok"] is True
    assert report["items"]["temp"]["count"] == 2
    assert report["bytes"] == 3000
    assert not (temp_root / "old.tmp").exists()
    assert not (sub / "nested.log").exists()
    assert not sub.exists()  # пустая подпапка убрана
    assert fresh.exists()  # свежий файл не тронут
    assert temp_root.exists()  # корень TEMP не удаляем


def test_scan_thumbnails_uses_localappdata(tmp_path, monkeypatch):
    explorer = tmp_path / "Microsoft" / "Windows" / "Explorer"
    explorer.mkdir(parents=True)
    (explorer / "thumbcache_256.db").write_bytes(b"a" * 100)
    (explorer / "thumbcache_96.db").write_bytes(b"b" * 50)
    (explorer / "iconcache_256.db").write_bytes(b"c" * 70)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    result = cleaner.scan(["thumbnails"])
    assert result["thumbnails"]["count"] == 2
    assert result["thumbnails"]["bytes"] == 150


def test_clean_thumbnails_ignores_iconcache(tmp_path, monkeypatch):
    explorer = tmp_path / "Microsoft" / "Windows" / "Explorer"
    explorer.mkdir(parents=True)
    thumb = explorer / "thumbcache_256.db"
    thumb.write_bytes(b"a" * 100)
    icon = explorer / "iconcache_256.db"
    icon.write_bytes(b"c" * 70)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    report = cleaner.clean(["thumbnails"])
    assert report["items"]["thumbnails"]["count"] == 1
    assert not thumb.exists()
    assert icon.exists()


def test_clean_dns_and_recycle_are_mocked(monkeypatch):
    calls = []
    monkeypatch.setattr(cleaner, "flush_dns", lambda: calls.append("dns") or True)
    monkeypatch.setattr(cleaner, "empty_recycle_bin", lambda: calls.append("recycle") or True)
    monkeypatch.setattr(cleaner, "recycle_bin_info", lambda: (4096, 3))
    report = cleaner.clean(["recycle", "dns"])
    assert report["items"]["recycle"]["bytes"] == 4096
    assert report["items"]["recycle"]["count"] == 3
    assert report["items"]["dns"]["ok"] is True
    assert calls == ["recycle", "dns"]


def test_categories_metadata_complete():
    ids = [c["id"] for c in cleaner.CATEGORIES]
    assert ids == ["temp", "thumbnails", "recycle", "dns"]
    for cat in cleaner.CATEGORIES:
        assert cat["title"] and cat["desc"] and cat["glyph"] and cat["accent"]
