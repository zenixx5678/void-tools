"""Главное окно VOID Tools: сайдбар, страницы, трей, тосты, автосортировка."""

from __future__ import annotations

import copy
import os
import sys

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QAction, QColor, QIcon, QPixmap
from PySide6.QtWidgets import (
    QApplication, QFrame, QHBoxLayout, QLabel, QMainWindow, QMenu, QPushButton,
    QSizeGrip, QStackedWidget, QSystemTrayIcon, QVBoxLayout, QWidget,
)

from voidtools import __version__, sorter, system_info
from voidtools.config import Config
from voidtools.journal import Journal
from voidtools.paths import asset, icon_path, is_portable
from voidtools.rules import RulesManager
from voidtools.ui.pages.automation import AutomationPage
from voidtools.ui.pages.care import CarePage
from voidtools.ui.pages.dashboard import DashboardPage
from voidtools.ui.pages.flow import FlowPage
from voidtools.ui.pages.journal import JournalPage
from voidtools.ui.pages.rules import RulesPage
from voidtools.ui.pages.settings import SettingsPage
from voidtools.ui.widgets import TitleBar, Worker, label, rounded_pixmap

NAV_ITEMS = [
    ("dashboard", "Обзор"),
    ("care", "Оптимизация"),
    ("flow", "Сортировка"),
    ("rules", "Правила"),
    ("automation", "Автоматизация"),
    ("journal", "Журнал"),
    ("settings", "Настройки"),
]


class MainWindow(QMainWindow):
    def __init__(self, config: Config, journal: Journal, rules: RulesManager):
        super().__init__()
        self.config = config
        self.journal = journal
        self.rules = rules
        self._quitting = False
        self._toast: QWidget | None = None
        self._toast_token = 0
        self._auto_worker: Worker | None = None
        self.auto_busy = False
        self.tray: QSystemTrayIcon | None = None

        self.setWindowTitle("VOID Tools")
        self.setWindowIcon(QIcon(str(icon_path())))
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        self.setMinimumSize(1080, 700)
        self._restore_geometry()

        # ------------------------------------------------------------------ root
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        root_layout = QHBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        sidebar = self._build_sidebar()
        root_layout.addWidget(sidebar)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(0)
        self.title_bar = TitleBar(self, "VOID Tools  ·  центр управления компьютером")
        right_layout.addWidget(self.title_bar)

        # ----------------------------------------------------------------- pages
        self.dashboard = DashboardPage(config, journal)
        self.care = CarePage(config, journal)
        self.flow = FlowPage(config, journal, rules)
        self.rules_page = RulesPage(rules)
        self.automation = AutomationPage(config, self)
        self.journal_page = JournalPage(journal)
        self.settings_page = SettingsPage(config)

        self.pages = {
            "dashboard": self.dashboard,
            "care": self.care,
            "flow": self.flow,
            "rules": self.rules_page,
            "automation": self.automation,
            "journal": self.journal_page,
            "settings": self.settings_page,
        }

        self.stack = QStackedWidget()
        for page in self.pages.values():
            self.stack.addWidget(page)
        right_layout.addWidget(self.stack, 1)
        root_layout.addWidget(right, 1)

        # ------------------------------------------------------------- grip/resize
        self._grip = QSizeGrip(self)
        self._grip.setFixedSize(18, 18)
        self._grip.setToolTip("Потяните, чтобы изменить размер окна")
        self._grip.raise_()

        self._wire_signals()
        self._setup_tray()
        self._setup_auto_timer()
        self._setup_sidebar_health()

        self.go("dashboard")
        self._restore_folder_to_flow()

    # ------------------------------------------------------------------ sidebar
    def _build_sidebar(self) -> QWidget:
        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(238)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(16, 20, 14, 16)
        layout.setSpacing(4)

        logo_row = QHBoxLayout()
        logo_row.setContentsMargins(6, 0, 0, 0)
        logo_row.setSpacing(11)
        logo = QLabel()
        logo.setFixedSize(40, 40)
        logo.setPixmap(rounded_pixmap(str(asset("icon.png")), 40, 11))
        logo_row.addWidget(logo)
        logo_col = QVBoxLayout()
        logo_col.setSpacing(1)
        logo_col.addWidget(label("VOID", "appName"))
        logo_col.addWidget(label("TOOLS · PC CARE", "appTag"))
        logo_row.addLayout(logo_col)
        logo_row.addStretch(1)
        layout.addLayout(logo_row)
        layout.addSpacing(26)

        section = label("РАЗДЕЛЫ", "statLabel")
        section.setContentsMargins(12, 0, 0, 8)
        layout.addWidget(section)

        self.nav_buttons: dict[str, QPushButton] = {}
        self.nav_bars: dict[str, QFrame] = {}
        for key, title in NAV_ITEMS:
            row_widget = QWidget()
            row = QHBoxLayout(row_widget)
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(0)
            bar = QFrame()
            bar.setObjectName("navBarOff")
            bar.setFixedSize(3, 22)
            row.addWidget(bar)
            btn = QPushButton(title)
            btn.setObjectName("navBtn")
            btn.setCheckable(True)
            btn.setAutoExclusive(False)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setFixedHeight(42)
            btn.clicked.connect(lambda _checked=False, k=key: self.go(k))
            row.addWidget(btn, 1)
            layout.addWidget(row_widget)
            self.nav_buttons[key] = btn
            self.nav_bars[key] = bar

        layout.addStretch(1)

        side_card = QFrame()
        side_card.setObjectName("sidebarCard")
        card_layout = QVBoxLayout(side_card)
        card_layout.setContentsMargins(14, 12, 14, 12)
        card_layout.setSpacing(5)
        health_row = QHBoxLayout()
        health_row.setSpacing(7)
        self.side_dot = QLabel("●")
        self.side_dot.setStyleSheet("color: #34D399; font-size: 9pt;")
        health_row.addWidget(self.side_dot)
        self.side_health = label("Система в норме", "h3")
        health_row.addWidget(self.side_health)
        health_row.addStretch(1)
        card_layout.addLayout(health_row)
        mode = "портативный режим" if is_portable() else "локальные данные"
        card_layout.addWidget(label(f"Версия {__version__} · {mode}", "small"))
        layout.addWidget(side_card)
        return sidebar

    # ---------------------------------------------------------------- wiring
    def _wire_signals(self) -> None:
        self.dashboard.navigate.connect(self.go)
        self.care.journal_changed.connect(self._on_journal_changed)
        self.flow.journal_changed.connect(self._on_journal_changed)
        self.journal_page.journal_changed.connect(self._on_journal_changed)
        self.rules_page.rules_changed.connect(self.flow.invalidate_plan)
        self.automation.settings_changed.connect(self._on_settings_changed)
        self.settings_page.settings_changed.connect(self._on_settings_changed)
        self.settings_page.folder_changed.connect(self.flow.apply_folder)
        for page in self.pages.values():
            signal = getattr(page, "toast", None)
            if signal is not None:
                signal.connect(self.show_toast)

    def _restore_folder_to_flow(self) -> None:
        folder = str(self.config.get("downloads_dir") or "").strip()
        if folder and os.path.isdir(folder):
            self.flow.apply_folder(folder)

    # ------------------------------------------------------------------ geometry
    def _restore_geometry(self) -> None:
        width = int(self.config.get("window_w", 1300) or 1300)
        height = int(self.config.get("window_h", 840) or 840)
        screen = QApplication.primaryScreen()
        if screen is not None:
            available = screen.availableGeometry()
            width = max(1080, min(width, available.width()))
            height = max(700, min(height, available.height()))
            self.resize(width, height)
            self.move(
                available.x() + (available.width() - width) // 2,
                available.y() + (available.height() - height) // 2,
            )
        else:
            self.resize(width, height)

    def _save_window_state(self) -> None:
        try:
            if not self.isMaximized() and not self.isMinimized() and self.isVisible():
                self.config.data["window_w"] = max(1080, self.width())
                self.config.data["window_h"] = max(700, self.height())
                self.config.save()
        except Exception:
            pass

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if hasattr(self, "_grip"):
            self._grip.move(self.width() - self._grip.width() - 2, self.height() - self._grip.height() - 2)
            self._grip.raise_()

    def nativeEvent(self, eventType, message):  # noqa: N802
        """Ресайз за края окна без системной рамки (WM_NCHITTEST)."""
        try:
            if sys.platform == "win32" and eventType == b"windows_generic_MSG" and not self.isMaximized():
                import ctypes
                from ctypes import wintypes
                msg = wintypes.MSG.from_address(int(message))
                if msg.message == 0x0084:  # WM_NCHITTEST
                    x = ctypes.c_short(msg.lParam & 0xFFFF).value
                    y = ctypes.c_short((msg.lParam >> 16) & 0xFFFF).value
                    pos = self.mapFromGlobal(QPoint(x, y))
                    border = 6
                    left = pos.x() < border
                    right = pos.x() >= self.width() - border
                    top = pos.y() < border
                    bottom = pos.y() >= self.height() - border
                    hit = 0
                    if top and left:
                        hit = 13
                    elif top and right:
                        hit = 14
                    elif bottom and left:
                        hit = 16
                    elif bottom and right:
                        hit = 17
                    elif left:
                        hit = 10
                    elif right:
                        hit = 11
                    elif top:
                        hit = 12
                    elif bottom:
                        hit = 15
                    if hit:
                        return True, hit
        except Exception:
            pass
        return super().nativeEvent(eventType, message)

    # ----------------------------------------------------------------- navigation
    def go(self, key: str) -> None:
        page = self.pages.get(key)
        if page is None:
            return
        self.current_key = key
        self.stack.setCurrentWidget(page)
        for k, btn in self.nav_buttons.items():
            btn.setChecked(k == key)
        for k, bar in self.nav_bars.items():
            bar.setObjectName("navBar" if k == key else "navBarOff")
            bar.style().unpolish(bar)
            bar.style().polish(bar)
        try:
            page.on_show()
        except Exception:
            pass

    # --------------------------------------------------------------------- toast
    def show_toast(self, text: str, kind: str = "muted") -> None:
        self._toast_token += 1
        token = self._toast_token
        if self._toast is not None:
            try:
                self._toast.deleteLater()
            except Exception:
                pass
            self._toast = None
        names = {"ok": "toastOk", "warn": "toastWarn", "bad": "toastBad"}
        toast = QWidget(self)
        toast.setObjectName(names.get(kind, "toast"))
        toast.setAttribute(Qt.WA_StyledBackground, True)
        toast.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        lay = QHBoxLayout(toast)
        lay.setContentsMargins(20, 12, 20, 12)
        lay.setSpacing(10)
        dot_colors = {"ok": "#5EEAD4", "warn": "#FCD34D", "bad": "#FDA4AF"}
        if kind in dot_colors:
            dot = QLabel("●")
            dot.setStyleSheet(f"color: {dot_colors[kind]}; font-size: 9pt;")
            lay.addWidget(dot)
        text_label = QLabel(text)
        text_label.setObjectName("toastText")
        lay.addWidget(text_label)
        toast.adjustSize()
        max_width = max(320, self.width() - 140)
        if toast.width() > max_width:
            text_label.setWordWrap(True)
            text_label.setMaximumWidth(max_width - 70)
            toast.adjustSize()
        x = max(10, (self.width() - toast.width()) // 2)
        y = max(10, self.height() - toast.height() - 40)
        toast.move(x, y)
        toast.show()
        toast.raise_()
        self._toast = toast

        def _hide() -> None:
            if token == self._toast_token and self._toast is toast:
                toast.deleteLater()
                self._toast = None

        QTimer.singleShot(3600, _hide)

    # ---------------------------------------------------------------------- tray
    def _setup_tray(self) -> None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        icon = QIcon(str(icon_path()))
        self.tray = QSystemTrayIcon(icon, self)
        self.tray.setToolTip("VOID Tools — центр управления компьютером")
        menu = QMenu()
        act_open = QAction("Открыть VOID Tools", self)
        act_open.triggered.connect(self.restore_from_tray)
        menu.addAction(act_open)
        act_sort = QAction("Сортировать Загрузки", self)
        act_sort.triggered.connect(self._tray_sort_now)
        menu.addAction(act_sort)
        menu.addSeparator()
        act_quit = QAction("Выход", self)
        act_quit.triggered.connect(self.quit_app)
        menu.addAction(act_quit)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_activated)
        self._tray_menu = menu  # держим ссылку
        self.tray.show()

    def _on_tray_activated(self, reason) -> None:
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self.restore_from_tray()

    def restore_from_tray(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _tray_sort_now(self) -> None:
        self.restore_from_tray()
        self.go("flow")
        QTimer.singleShot(80, self.flow.start_preview)

    def notify(self, title: str, text: str, kind: str = "info") -> None:
        if self.isVisible() and not self.isMinimized():
            self.show_toast(text, kind)
            return
        if self.tray is not None:
            icon = QSystemTrayIcon.Warning if kind in ("warn", "bad") else QSystemTrayIcon.Information
            self.tray.showMessage(title, text, icon, 4000)

    # ---------------------------------------------------------------- automation
    def _setup_auto_timer(self) -> None:
        self.auto_timer = QTimer(self)
        self.auto_timer.setSingleShot(True)
        self.auto_timer.timeout.connect(self._auto_sort_tick)
        self.restart_auto_timer()

    def restart_auto_timer(self) -> None:
        self.auto_timer.stop()
        if self.config.get("auto_sort_enabled"):
            minutes = max(1, int(self.config.get("auto_sort_minutes", 30)))
            self.auto_timer.start(minutes * 60_000)

    def _auto_plan_input(self) -> tuple[str, dict, bool, bool] | None:
        folder = str(self.config.get("downloads_dir") or "").strip()
        if not folder or not os.path.isdir(folder):
            folder = system_info.downloads_dir()
        if not os.path.isdir(folder):
            return None
        rules_copy = copy.deepcopy(self.rules.all())
        sort_by_date = bool(self.config.get("sort_by_date", False))
        content_detection = bool(self.config.get("content_detection", False))
        return folder, rules_copy, sort_by_date, content_detection

    def _auto_sort_tick(self) -> None:
        if self.auto_busy:
            self.restart_auto_timer()
            return
        if self.flow._busy:
            # пользователь сейчас работает с сортировкой — попробуем чуть позже
            self.auto_timer.start(20_000)
            return
        prepared = self._auto_plan_input()
        if prepared is None:
            self.restart_auto_timer()
            return
        folder, rules_copy, sort_by_date, content_detection = prepared
        self.auto_busy = True

        def job() -> dict:
            plan = sorter.build_plan(
                folder, rules_copy, sort_by_date=sort_by_date, content_detection=content_detection,
            )
            if plan.get("exists") and plan.get("moves"):
                return {"plan": plan, "outcome": sorter.execute_plan(plan)}
            return {"plan": plan, "outcome": None}

        worker = Worker(job)
        worker.succeeded.connect(self._on_auto_done)
        worker.failed.connect(self._on_auto_failed)
        worker.finished.connect(worker.deleteLater)
        self._auto_worker = worker
        worker.start()

    def _on_auto_done(self, result: object) -> None:
        self.auto_busy = False
        data = result if isinstance(result, dict) else {}
        plan = data.get("plan") or {}
        outcome = data.get("outcome")
        folder = str(plan.get("folder", ""))
        if outcome and outcome.get("moves"):
            moves = outcome["moves"]
            errors = outcome.get("errors", [])
            moved_bytes = int(outcome.get("bytes", 0))
            detail = f"Автосортировка · перемещено файлов: {len(moves)}"
            if errors:
                detail += f", ошибок: {len(errors)}"
            self.journal.add(
                "sort", f"Автосортировка: {folder}", detail=detail,
                meta={
                    "folder": folder, "moved": len(moves), "errors": len(errors),
                    "skipped": len(plan.get("skipped", [])), "bytes": moved_bytes, "auto": True,
                },
                moves=moves,
            )
            self._on_journal_changed()
            message = f"Автосортировка: перемещено файлов — {len(moves)}"
            if errors:
                message += f", ошибок — {len(errors)}"
            self.notify("VOID Tools · автосортировка", message, "ok" if not errors else "warn")
        elif outcome is not None and outcome.get("errors"):
            self.notify("VOID Tools · автосортировка", "Не удалось переместить часть файлов. Подробности — в журнале.", "bad")
        # если перемещать было нечего — работаем тихо
        if not self.auto_timer.isActive():
            self.restart_auto_timer()

    def _on_auto_failed(self, message: str) -> None:
        self.auto_busy = False
        self.notify("VOID Tools · автосортировка", f"Ошибка автосортировки: {message}", "bad")
        if not self.auto_timer.isActive():
            self.restart_auto_timer()

    # ----------------------------------------------------------------- callbacks
    def _on_journal_changed(self) -> None:
        try:
            self.dashboard.refresh()
        except Exception:
            pass
        try:
            self.flow._refresh_undo()
        except Exception:
            pass
        try:
            self.journal_page._rebuild()
        except Exception:
            pass

    def _on_settings_changed(self) -> None:
        if not self.flow._busy:
            self.flow.invalidate_plan()
        self.restart_auto_timer()

    # --------------------------------------------------------------- sidebar info
    def _setup_sidebar_health(self) -> None:
        self._side_timer = QTimer(self)
        self._side_timer.setInterval(4000)
        self._side_timer.timeout.connect(self._refresh_sidebar_health)
        self._side_timer.start()

    def _refresh_sidebar_health(self) -> None:
        try:
            _score, title, level = system_info.health(system_info.snapshot())
        except Exception:
            return
        colors = {"ok": "#34D399", "warn": "#FCD34D", "bad": "#FB7185"}
        texts = {"ok": "Система в норме", "warn": "Заметная нагрузка", "bad": "Требует внимания"}
        self.side_dot.setStyleSheet(f"color: {colors.get(level, '#34D399')}; font-size: 9pt;")
        self.side_health.setText(texts.get(level, "Система в норме"))

    # --------------------------------------------------------------------- close
    def closeEvent(self, event) -> None:  # noqa: N802
        if self._quitting:
            self._save_window_state()
            event.accept()
            return
        if self.config.get("minimize_to_tray", True) and self.tray is not None and self.tray.isVisible():
            event.ignore()
            self._save_window_state()
            self.hide()
            if not self.config.get("tray_hint_shown", False):
                self.tray.showMessage(
                    "VOID Tools",
                    "Приложение свёрнуто в трей и продолжает работать. Выход — через меню значка в трее.",
                    QSystemTrayIcon.Information, 4000,
                )
                self.config.set("tray_hint_shown", True)
            return
        self.quit_app()

    def quit_app(self) -> None:
        if self._quitting:
            return
        self._quitting = True
        self._save_window_state()
        try:
            self.auto_timer.stop()
            self._side_timer.stop()
        except Exception:
            pass
        if self.tray is not None:
            self.tray.hide()
        QApplication.quit()
