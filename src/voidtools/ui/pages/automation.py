"""Страница «Автоматизация»: автосортировка по таймеру, автозапуск, трей."""

from __future__ import annotations

import math
import os

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QCheckBox, QHBoxLayout, QLabel, QPushButton, QSpinBox, QVBoxLayout, QWidget,
)

from voidtools import system_info
from voidtools.config import Config
from voidtools.ui.widgets import Card, Page, Pill, label


class AutomationPage(Page):
    settings_changed = Signal()
    toast = Signal(str, str)

    def __init__(self, config: Config, controller: QWidget, parent: QWidget | None = None):
        super().__init__(parent, scrollable=True)
        self.config = config
        self.controller = controller
        self._loading = True

        self.body.addLayout(self.make_header(
            "Автоматизация", "VOID Tools может раскладывать файлы сам — по расписанию и в фоне",
        ))

        # ------------------------------------------------------------ auto-sort
        auto_card = Card(margins=(22, 20, 22, 20), spacing=12)
        top = QHBoxLayout()
        top.setSpacing(10)
        top.addWidget(label("АВТОСОРТИРОВКА", "statLabel"))
        top.addStretch(1)
        self.state_pill = Pill("Выключена", "muted")
        top.addWidget(self.state_pill)
        auto_card.body.addLayout(top)
        auto_card.body.addWidget(label(
            "Периодически проверяет папку и раскладывает новые файлы по правилам. "
            "Если перемещать нечего, запуск проходит тихо и не засоряет журнал.",
            "muted", wrap=True,
        ))

        controls = QHBoxLayout()
        controls.setSpacing(10)
        self.auto_cb = QCheckBox("Включить автосортировку")
        self.auto_cb.toggled.connect(self._on_auto_toggled)
        controls.addWidget(self.auto_cb)
        controls.addStretch(1)
        controls.addWidget(label("Проверять каждые", "muted"))
        self.interval = QSpinBox()
        self.interval.setRange(1, 1440)
        self.interval.setSuffix(" мин")
        self.interval.setFixedWidth(120)
        self.interval.valueChanged.connect(self._on_interval_changed)
        controls.addWidget(self.interval)
        auto_card.body.addLayout(controls)

        self.folder_label = label("", "small", wrap=True)
        auto_card.body.addWidget(self.folder_label)
        self.next_label = label("", "muted")
        auto_card.body.addWidget(self.next_label)
        self.body.addWidget(auto_card)

        # -------------------------------------------------------------- startup
        sys_card = Card(margins=(22, 20, 22, 20), spacing=12)
        sys_card.body.addWidget(label("СИСТЕМА", "statLabel"))
        self.autostart_cb = QCheckBox("Запускать VOID Tools при входе в Windows")
        self.autostart_cb.toggled.connect(self._on_autostart_toggled)
        sys_card.body.addWidget(self.autostart_cb)
        sys_card.body.addWidget(label(
            "Добавляет приложение в автозагрузку текущего пользователя (реестр HKCU, раздел Run) "
            "с запуском в свёрнутом в трей виде. Отключение полностью убирает запись.",
            "small", wrap=True,
        ))
        self.tray_cb = QCheckBox("Сворачивать в трей при закрытии окна")
        self.tray_cb.toggled.connect(self._on_tray_toggled)
        sys_card.body.addSpacing(6)
        sys_card.body.addWidget(self.tray_cb)
        sys_card.body.addWidget(label(
            "Приложение продолжит работать в фоне: автосортировка по таймеру останется активной. "
            "Выйти полностью можно через меню значка в трее.",
            "small", wrap=True,
        ))
        self.body.addWidget(sys_card)

        # ---------------------------------------------------------------- howto
        how_card = Card(margins=(22, 18, 22, 18), spacing=8)
        how_card.body.addWidget(label("КАК ЭТО РАБОТАЕТ", "statLabel"))
        for text in (
            "Автосортировка использует те же правила и папку, что и страница «Сортировка» (по умолчанию — «Загрузки»).",
            "Таймер запускается после завершения предыдущего прохода, поэтому длинные сортировки не накладываются друг на друга.",
            "Каждая автосортировка, которая действительно переместила файлы, попадает в журнал и может быть отменена последней кнопкой отмены.",
            "Если приложение было запущено свёрнутым (автозапуск), окно можно открыть из значка в трее.",
        ):
            row = QHBoxLayout()
            row.setSpacing(10)
            dot = QLabel("•")
            dot.setStyleSheet("color: #8B5CF6; font-size: 14pt; font-weight: 700;")
            dot.setFixedWidth(12)
            row.addWidget(dot, 0, Qt.AlignTop)
            row.addWidget(label(text, "muted", wrap=True), 1)
            how_card.body.addLayout(row)
        self.body.addWidget(how_card)
        self.body.addStretch(1)

        self._status_timer = QTimer(self)
        self._status_timer.setInterval(1000)
        self._status_timer.timeout.connect(self._refresh_status)
        self.reload()

    # ------------------------------------------------------------------- reload
    def reload(self) -> None:
        self._loading = True
        self.auto_cb.setChecked(bool(self.config.get("auto_sort_enabled")))
        self.interval.setValue(int(self.config.get("auto_sort_minutes", 30)))
        self.autostart_cb.setChecked(system_info.autostart_enabled())
        self.tray_cb.setChecked(bool(self.config.get("minimize_to_tray", True)))
        self._loading = False
        self._refresh_status()

    def _folder(self) -> str:
        folder = str(self.config.get("downloads_dir") or "").strip()
        if not folder or not os.path.isdir(folder):
            folder = system_info.downloads_dir()
        return folder

    def _refresh_status(self) -> None:
        self.folder_label.setText(f"Папка: {self._folder()}")
        if not self.config.get("auto_sort_enabled"):
            self.state_pill.setText("Выключена")
            self.state_pill.set_kind("muted")
            self.next_label.setText("Автосортировка выключена — включите её, чтобы файлы раскладывались сами.")
            return
        self.state_pill.setText("Включена")
        self.state_pill.set_kind("accent")
        if getattr(self.controller, "auto_busy", False):
            self.next_label.setText("Сортировка выполняется…")
            return
        timer = getattr(self.controller, "auto_timer", None)
        if timer is not None and timer.isActive():
            remaining = max(0, int(timer.remainingTime()))
            minutes = math.ceil(remaining / 60000)
            if remaining <= 0:
                self.next_label.setText("Запуск вот-вот начнётся…")
            elif minutes <= 1:
                self.next_label.setText("Следующий запуск — меньше чем через минуту")
            else:
                self.next_label.setText(f"Следующий запуск — примерно через {minutes} мин")
        else:
            self.next_label.setText("Ожидание запуска…")

    # ----------------------------------------------------------------- handlers
    def _on_auto_toggled(self, checked: bool) -> None:
        if self._loading:
            return
        self.config.set("auto_sort_enabled", bool(checked))
        self.settings_changed.emit()
        self._refresh_status()
        self.toast.emit(
            "Автосортировка включена: файлы будут раскладываться автоматически" if checked
            else "Автосортировка выключена", "ok" if checked else "muted",
        )

    def _on_interval_changed(self, value: int) -> None:
        if self._loading:
            return
        self.config.set("auto_sort_minutes", int(value))
        self.settings_changed.emit()
        self._refresh_status()

    def _on_autostart_toggled(self, checked: bool) -> None:
        if self._loading:
            return
        ok, message = system_info.set_autostart(bool(checked))
        if ok:
            self.config.set("autostart", bool(checked))
            self.toast.emit(message, "ok")
        else:
            self._loading = True
            self.autostart_cb.setChecked(system_info.autostart_enabled())
            self._loading = False
            self.toast.emit(message, "bad")

    def _on_tray_toggled(self, checked: bool) -> None:
        if self._loading:
            return
        self.config.set("minimize_to_tray", bool(checked))

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self.reload()
        self._status_timer.start()

    def hideEvent(self, event) -> None:  # noqa: N802
        super().hideEvent(event)
        self._status_timer.stop()

    def on_show(self) -> None:
        self.reload()
