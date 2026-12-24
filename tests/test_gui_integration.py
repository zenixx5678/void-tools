"""Интеграционные проверки GUI: реальный главный цикл, фоновые задачи и файлы в песочнице."""

from __future__ import annotations

import os
import time

import pytest
from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication, QDialog

from voidtools import cleaner, sorter
from voidtools.config import Config
from voidtools.journal import Journal
from voidtools.rules import RulesManager
from voidtools.ui.main_window import MainWindow
from voidtools.ui.pages import care as care_mod
from voidtools.ui.pages import flow as flow_mod
from voidtools.ui.pages.rules import RuleDialog
from voidtools.ui.theme import stylesheet


@pytest.fixture(scope="module")
def qt_app():
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    app.setStyleSheet(stylesheet())
    yield app


def pump(ms: int = 30) -> None:
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def wait_until(predicate, timeout: float = 10.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        QApplication.processEvents(QEventLoop.AllEvents, 40)
        try:
            if predicate():
                return True
        except Exception:
            pass
        time.sleep(0.02)
    return bool(predicate())


@pytest.fixture
def window(qt_app, tmp_path, monkeypatch):
    data = tmp_path / "data"
    demo = tmp_path / "Downloads"
    demo.mkdir()
    temp_root = tmp_path / "TempRoot"
    temp_root.mkdir()
    local = tmp_path / "LocalAppData"
    (local / "Microsoft" / "Windows" / "Explorer").mkdir(parents=True)
    monkeypatch.setenv("TEMP", str(temp_root))
    monkeypatch.setenv("TMP", str(temp_root))
    monkeypatch.setenv("LOCALAPPDATA", str(local))

    config = Config(data / "settings.json")
    config.set("downloads_dir", str(demo))
    config.set("confirm_before_clean", True)
    journal = Journal(data / "journal.json")
    rules = RulesManager(data / "rules.json")
    win = MainWindow(config, journal, rules)
    win.show()
    pump(250)
    yield win, demo, temp_root, journal, config
    win._quitting = True
    win.close()
    pump(150)


def test_navigation_and_dashboard(window):
    win, *_ = window
    for key in ("dashboard", "care", "flow", "rules", "automation", "journal", "settings"):
        win.go(key)
        pump(120)
        assert win.stack.currentWidget() is win.pages[key]
        assert win.nav_buttons[key].isChecked()
        assert not [b for k, b in win.nav_buttons.items() if k != key and b.isChecked()]


def test_flow_preview_sort_and_undo_cycle(window, monkeypatch):
    win, demo, _temp, journal, config = window
    (demo / "photo.jpg").write_bytes(b"img")
    (demo / "notes.txt").write_bytes(b"txt")
    (demo / "clip.mp4").write_bytes(b"vid")
    (demo / "partial.crdownload").write_bytes(b"tmp")

    monkeypatch.setattr(flow_mod.ConfirmDialog, "ask", staticmethod(lambda *a, **k: True))
    win.go("flow")
    flow = win.flow
    flow.path_edit.setText(str(demo))
    flow._on_path_edited(str(demo))
    flow.start_preview()
    assert wait_until(lambda: not flow._busy and flow._plan is not None)
    assert flow.table.rowCount() == 3
    assert flow.sort_btn.isEnabled()
    assert not (demo / "Images").exists() or not any((demo / "Images").iterdir())
    assert "К перемещению: 3" in flow.pill_moves.text()

    flow.start_sort()
    assert wait_until(lambda: any(e["kind"] == "sort" for e in journal.entries) and not flow._busy)
    assert (demo / "Images" / "photo.jpg").exists()
    assert (demo / "Documents" / "notes.txt").exists()
    assert (demo / "Videos" / "clip.mp4").exists()
    assert (demo / "partial.crdownload").exists()
    sort_entry = journal.last_undoable_sort()
    assert sort_entry and len(sort_entry["moves"]) == 3
    assert sort_entry["detail"] == "Перемещено файлов: 3"
    assert flow.undo_btn.isEnabled()
    assert wait_until(lambda: not flow._busy and flow.table.rowCount() == 0)

    flow._on_undo_clicked()
    assert wait_until(lambda: (demo / "photo.jpg").exists() and any(e["kind"] == "undo" for e in journal.entries))
    assert wait_until(lambda: not flow._busy)
    assert (demo / "notes.txt").exists() and (demo / "clip.mp4").exists()
    assert journal.last_undoable_sort() is None
    assert not flow.undo_btn.isEnabled()

    win.go("journal")
    pump(150)
    assert win.journal_page.table.rowCount() == 2
    assert win.journal_page.table.item(0, 1).text() == "Отмена"
    assert win.journal_page.table.item(1, 1).text() == "Сортировка"


def test_preview_invalidated_by_folder_or_rules(window):
    win, demo, _temp, _journal, config = window
    (demo / "photo.jpg").write_bytes(b"img")
    win.go("flow")
    flow = win.flow
    flow.start_preview()
    assert wait_until(lambda: not flow._busy and flow._plan is not None)
    assert flow.sort_btn.isEnabled()
    flow._on_path_edited("D:/some/other")
    assert flow._plan is None and not flow.sort_btn.isEnabled()
    flow.path_edit.setText(str(demo))
    flow.start_preview()
    assert wait_until(lambda: not flow._busy and flow._plan is not None)
    win.rules_page.rules_changed.emit()
    assert flow._plan is None and not flow.sort_btn.isEnabled()


def test_care_scan_and_clean(window, monkeypatch):
    win, _demo, temp_root, journal, _config = window
    win.go("care")
    care = win.care
    old = time.time() - 48 * 3600
    old_file = temp_root / "old.tmp"
    old_file.write_bytes(b"a" * 2048)
    os.utime(old_file, (old, old))
    fresh_file = temp_root / "fresh.tmp"
    fresh_file.write_bytes(b"b" * 100)
    explorer = os.path.join(os.environ["LOCALAPPDATA"], "Microsoft", "Windows", "Explorer")
    thumb = os.path.join(explorer, "thumbcache_256.db")
    with open(thumb, "wb") as handle:
        handle.write(b"t" * 512)

    monkeypatch.setattr(care_mod.ConfirmDialog, "ask", staticmethod(lambda *a, **k: True))
    monkeypatch.setattr(care_mod.cleaner, "flush_dns", lambda: True)
    monkeypatch.setattr(care_mod.cleaner, "recycle_bin_info", lambda: (0, 0))
    monkeypatch.setattr(care_mod.cleaner, "empty_recycle_bin", lambda: True)

    # по умолчанию корзина не выбрана
    assert "recycle" not in care.selected_ids()
    care.start_scan()
    assert wait_until(lambda: not care._busy and care._scan is not None)
    assert care.clean_btn.isEnabled()
    assert care._scan["temp"]["count"] == 1 and care._scan["temp"]["bytes"] == 2048
    assert care._scan["thumbnails"]["bytes"] == 512

    care._on_clean_clicked()
    assert wait_until(lambda: any(e["kind"] == "clean" for e in journal.entries) and not care._busy and care._scan is not None)
    assert not old_file.exists()
    assert fresh_file.exists()
    assert not os.path.exists(thumb)
    entry = [e for e in journal.entries if e["kind"] == "clean"][-1]
    assert "Освобождено" in entry["detail"]
    assert entry["meta"]["bytes"] == 2560
    # после очистки размеры обновились автоматически
    assert care._scan["temp"]["count"] == 0


def test_automation_timer_and_tick(window):
    win, demo, _temp, journal, config = window
    (demo / "song.mp3").write_bytes(b"audio")
    (demo / "data.csv").write_bytes(b"1,2,3")
    config.set("auto_sort_enabled", True)
    config.set("auto_sort_minutes", 7)
    win.restart_auto_timer()
    assert win.auto_timer.isActive()
    assert abs(win.auto_timer.remainingTime() - 7 * 60_000) < 3000

    win._auto_sort_tick()
    assert wait_until(lambda: not win.auto_busy and any(e["kind"] == "sort" and "Автосортировка" in e["title"] for e in journal.entries))
    assert (demo / "Audio" / "song.mp3").exists()
    assert (demo / "Documents" / "Spreadsheets" / "data.csv").exists()
    assert win.auto_timer.isActive()  # таймер перезапущен после прохода
    assert win.auto_timer.remainingTime() > 6 * 60_000

    # повторный запуск без новых файлов ничего не добавляет в журнал
    count_before = len(journal.entries)
    win._auto_sort_tick()
    assert wait_until(lambda: not win.auto_busy)
    pump(200)
    assert len(journal.entries) == count_before

    config.set("auto_sort_enabled", False)
    win.restart_auto_timer()
    assert not win.auto_timer.isActive()


def test_settings_folder_propagates_to_flow_and_invalidates(window, tmp_path):
    win, demo, _temp, _journal, config = window
    (demo / "photo.jpg").write_bytes(b"img")
    win.go("flow")
    win.flow.start_preview()
    assert wait_until(lambda: not win.flow._busy and win.flow._plan is not None)

    other = tmp_path / "OtherDownloads"
    other.mkdir()
    win.go("settings")
    page = win.settings_page
    page.folder_edit.setText(str(other))
    page._on_folder_committed()
    assert config.get("downloads_dir") == str(other)
    assert win.flow.path_edit.text() == str(other)
    assert win.flow._plan is None

    page.date_cb.setChecked(True)
    assert config.get("sort_by_date") is True
    page.magic_cb.setChecked(True)
    assert config.get("content_detection") is True
    page.age_spin.setValue(6)
    assert config.get("temp_min_age_hours") == 6
    page.confirm_cb.setChecked(False)
    assert config.get("confirm_before_clean") is False

    # некорректный путь не сохраняется
    page.folder_edit.setText("Z:/definitely/not/here")
    page._on_folder_committed()
    assert config.get("downloads_dir") == str(other)


def test_rule_dialog_validates_and_builds_rule(qt_app):
    dialog = RuleDialog(None, None, {"folder": "", "extensions": [], "name_contains": [], "regex": []})
    dialog.ed_cat.setText("Design")
    dialog.ed_folder.setText("Design/Assets")
    dialog.ed_ext.setText("psd, .AI")
    dialog.ed_kw.setText("logo, иконка")
    dialog.ed_regex.setPlainText("(?i)brand")
    dialog.ed_min.setText("2")
    dialog._try_accept()
    assert dialog.result() == QDialog.Accepted
    assert dialog.result_rule is not None
    category, rule = dialog.result_rule
    assert category == "Design"
    assert rule["folder"] == "Design/Assets"
    assert rule["extensions"] == [".psd", ".ai"]
    assert rule["name_contains"] == ["logo", "иконка"]
    assert rule["regex"] == ["(?i)brand"]
    assert rule["size_min_mb"] == 2
    assert "size_max_mb" not in rule
    dialog.deleteLater()

    bad = RuleDialog(None, None, {"folder": "", "extensions": [], "name_contains": [], "regex": []})
    bad.ed_cat.setText("X")
    bad.ed_folder.setText("X")
    bad._try_accept()  # нет расширений
    assert bad.result_rule is None
    assert bad.error_label.isVisible() or bad.error_label.text()
    bad.ed_ext.setText(".txt")
    bad.ed_regex.setPlainText("(unclosed")
    bad._try_accept()
    assert bad.result_rule is None
    assert "регулярн" in bad.error_label.text().lower()
    bad.ed_regex.setPlainText("ok")
    bad.ed_min.setText("5")
    bad.ed_max.setText("2")
    bad._try_accept()
    assert bad.result_rule is None
    bad.ed_min.setText("abc")
    bad.ed_max.setText("")
    bad._try_accept()
    assert bad.result_rule is None
    bad.deleteLater()


def test_rules_page_crud_and_flow_invalidation(window):
    win, demo, _temp, _journal, _config = window
    (demo / "photo.jpg").write_bytes(b"img")
    win.go("flow")
    win.flow.start_preview()
    assert wait_until(lambda: not win.flow._busy and win.flow._plan is not None)

    rules_page = win.rules_page
    rules_page.rules.set_rule("Design", {"folder": "Design", "extensions": [".psd"], "name_contains": [], "regex": []})
    rules_page.refresh()
    rules_page.rules_changed.emit()
    assert win.flow._plan is None
    rows = {rules_page.table.item(r, 0).text() for r in range(rules_page.table.rowCount())}
    assert "Design" in rows

    # удаление выбранного правила через страницу (подтверждение — да)
    import voidtools.ui.pages.rules as rules_mod
    original_ask = rules_mod.ConfirmDialog.ask
    rules_mod.ConfirmDialog.ask = staticmethod(lambda *a, **k: True)
    try:
        for row in range(rules_page.table.rowCount()):
            if rules_page.table.item(row, 0).text() == "Design":
                rules_page.table.selectRow(row)
                break
        rules_page._delete_rule()
    finally:
        rules_mod.ConfirmDialog.ask = original_ask
    assert rules_page.rules.get("Design") is None
