"""Страница «Настройки»: параметры сортировки, очистки, данные и «О программе»."""

from __future__ import annotations

import os

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QCheckBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSpinBox,
    QVBoxLayout, QWidget,
)

from voidtools import __version__, system_info
from voidtools.config import Config
from voidtools.paths import asset, data_dir, is_portable
from voidtools.ui.widgets import (
    Card, ConfirmDialog, Page, Pill, label, rounded_pixmap,
)


class SettingsPage(Page):
    settings_changed = Signal()
    folder_changed = Signal(str)
    toast = Signal(str, str)

    def __init__(self, config: Config, parent: QWidget | None = None):
        super().__init__(parent, scrollable=True)
        self.config = config
        self._loading = True

        self.body.addLayout(self.make_header(
            "Настройки", "Поведение сортировки, очистки и хранение данных",
        ))

        # ---------------------------------------------------------------- sorting
        sort_card = Card(margins=(22, 20, 22, 20), spacing=12)
        sort_card.body.addWidget(label("СОРТИРОВКА", "statLabel"))
        sort_card.body.addWidget(label("Папка по умолчанию", "h3"))
        folder_row = QHBoxLayout()
        folder_row.setSpacing(10)
        self.folder_edit = QLineEdit()
        self.folder_edit.setPlaceholderText("Например, C:\\Users\\Имя\\Downloads")
        self.folder_edit.editingFinished.connect(self._on_folder_committed)
        folder_row.addWidget(self.folder_edit, 1)
        browse_btn = QPushButton("Обзор…")
        browse_btn.setObjectName("ghost")
        browse_btn.setCursor(Qt.PointingHandCursor)
        browse_btn.clicked.connect(self._browse_folder)
        folder_row.addWidget(browse_btn)
        sort_card.body.addLayout(folder_row)
        self.date_cb = QCheckBox("Добавлять подпапку по дате изменения файла (ГГГГ-ММ)")
        self.date_cb.toggled.connect(self._on_date_toggled)
        sort_card.body.addWidget(self.date_cb)
        self.magic_cb = QCheckBox("Определять реальный тип файла по сигнатуре (магические байты)")
        self.magic_cb.toggled.connect(self._on_magic_toggled)
        sort_card.body.addWidget(self.magic_cb)
        sort_card.body.addWidget(label(
            "Определение по сигнатуре помогает, если расширение файла переименовано или отсутствует. "
            "Файлы-контейнеры (docx, xlsx, pptx, apk и др.) не переопределяются.",
            "small", wrap=True,
        ))
        self.body.addWidget(sort_card)

        # ---------------------------------------------------------------- cleaning
        clean_card = Card(margins=(22, 20, 22, 20), spacing=12)
        clean_card.body.addWidget(label("ОЧИСТКА", "statLabel"))
        age_row = QHBoxLayout()
        age_row.setSpacing(10)
        age_row.addWidget(label("Считать временные файлы устаревшими старше", "h3"))
        age_row.addStretch(1)
        self.age_spin = QSpinBox()
        self.age_spin.setRange(1, 720)
        self.age_spin.setSuffix(" ч")
        self.age_spin.setFixedWidth(110)
        self.age_spin.valueChanged.connect(self._on_age_changed)
        age_row.addWidget(self.age_spin)
        clean_card.body.addLayout(age_row)
        clean_card.body.addWidget(label(
            "Свежие файлы в TEMP не трогаются: их могут использовать установщики и приложения, запущенные прямо сейчас.",
            "small", wrap=True,
        ))
        self.confirm_cb = QCheckBox("Спрашивать подтверждение перед очисткой")
        self.confirm_cb.toggled.connect(self._on_confirm_toggled)
        clean_card.body.addSpacing(4)
        clean_card.body.addWidget(self.confirm_cb)
        self.body.addWidget(clean_card)

        # -------------------------------------------------------------------- data
        data_card = Card(margins=(22, 20, 22, 20), spacing=12)
        data_head = QHBoxLayout()
        data_head.addWidget(label("ДАННЫЕ", "statLabel"))
        data_head.addStretch(1)
        self.portable_pill = Pill("Портативный режим" if is_portable() else "Обычный режим", "accent" if is_portable() else "muted")
        data_head.addWidget(self.portable_pill)
        data_card.body.addLayout(data_head)
        self.data_path = label(str(data_dir()), "mono", wrap=True)
        self.data_path.setTextInteractionFlags(Qt.TextSelectableByMouse)
        data_card.body.addWidget(self.data_path)
        data_card.body.addWidget(label(
            "Здесь хранятся settings.json, rules.json и journal.json. "
            "Для портативного режима создайте файл portable.flag рядом с VOID Tools.exe — данные будут лежать в папке data рядом с программой.",
            "small", wrap=True,
        ))
        data_row = QHBoxLayout()
        data_row.setSpacing(10)
        open_btn = QPushButton("Открыть папку")
        open_btn.setObjectName("ghost")
        open_btn.setCursor(Qt.PointingHandCursor)
        open_btn.clicked.connect(lambda: system_info.open_in_explorer(data_dir()))
        reset_btn = QPushButton("Сбросить настройки")
        reset_btn.setObjectName("ghost")
        reset_btn.setCursor(Qt.PointingHandCursor)
        reset_btn.clicked.connect(self._on_reset_clicked)
        data_row.addWidget(open_btn)
        data_row.addWidget(reset_btn)
        data_row.addStretch(1)
        data_card.body.addLayout(data_row)
        self.body.addWidget(data_card)

        # ------------------------------------------------------------------- about
        about_card = Card(object_name="cardAccent", margins=(22, 20, 22, 20), spacing=12)
        about_row = QHBoxLayout()
        about_row.setSpacing(16)
        icon_label = QLabel()
        icon_label.setFixedSize(64, 64)
        icon_label.setPixmap(rounded_pixmap(str(asset("icon.png")), 64, 16))
        about_row.addWidget(icon_label, 0, Qt.AlignTop)
        about_text = QVBoxLayout()
        about_text.setSpacing(4)
        about_text.addWidget(label("VOID Tools", "h2"))
        about_text.addWidget(label(f"Версия {__version__} · оптимизация и порядок в одном приложении", "muted"))
        about_text.addWidget(label(
            "Безопасная очистка, живые метрики системы, умная сортировка файлов по правилам с предпросмотром, "
            "отменой операций и единым журналом. Всё работает локально: приложение не отправляет данные в сеть.",
            "small", wrap=True,
        ))
        about_row.addLayout(about_text, 1)
        about_card.body.addLayout(about_row)
        self.body.addWidget(about_card)
        self.body.addStretch(1)

        self.reload()

    # ------------------------------------------------------------------- reload
    def reload(self) -> None:
        self._loading = True
        folder = str(self.config.get("downloads_dir") or "").strip() or system_info.downloads_dir()
        self.folder_edit.setText(folder)
        self.date_cb.setChecked(bool(self.config.get("sort_by_date")))
        self.magic_cb.setChecked(bool(self.config.get("content_detection")))
        self.age_spin.setValue(int(self.config.get("temp_min_age_hours", 24)))
        self.confirm_cb.setChecked(bool(self.config.get("confirm_before_clean", True)))
        self._loading = False

    def on_show(self) -> None:
        self.reload()

    # ---------------------------------------------------------------- handlers
    def _on_folder_committed(self) -> None:
        if self._loading:
            return
        folder = self.folder_edit.text().strip().strip('"')
        if not folder or not os.path.isdir(folder):
            self._loading = True
            self.folder_edit.setText(str(self.config.get("downloads_dir") or "") or system_info.downloads_dir())
            self._loading = False
            self.toast.emit("Папка не найдена — значение не сохранено", "warn")
            return
        folder = os.path.abspath(folder)
        if folder == str(self.config.get("downloads_dir") or ""):
            return
        self.config.set("downloads_dir", folder)
        self._loading = True
        self.folder_edit.setText(folder)
        self._loading = False
        self.folder_changed.emit(folder)
        self.toast.emit("Папка по умолчанию сохранена", "ok")

    def _browse_folder(self) -> None:
        start = self.folder_edit.text().strip() or system_info.downloads_dir()
        chosen = QFileDialog.getExistingDirectory(self, "Выберите папку по умолчанию", start)
        if chosen:
            self.folder_edit.setText(os.path.normpath(chosen))
            self._on_folder_committed()

    def _on_date_toggled(self, checked: bool) -> None:
        if self._loading:
            return
        self.config.set("sort_by_date", bool(checked))
        self.settings_changed.emit()

    def _on_magic_toggled(self, checked: bool) -> None:
        if self._loading:
            return
        self.config.set("content_detection", bool(checked))
        self.settings_changed.emit()

    def _on_age_changed(self, value: int) -> None:
        if self._loading:
            return
        self.config.set("temp_min_age_hours", int(value))
        self.settings_changed.emit()

    def _on_confirm_toggled(self, checked: bool) -> None:
        if self._loading:
            return
        self.config.set("confirm_before_clean", bool(checked))
        self.settings_changed.emit()

    def _on_reset_clicked(self) -> None:
        if not ConfirmDialog.ask(
            self, "Сбросить настройки?",
            "Параметры сортировки, очистки и поведения окна вернутся к значениям по умолчанию. "
            "Правила сортировки и журнал операций останутся без изменений, автозапуск Windows тоже не изменится.",
            confirm_text="Сбросить", danger=True,
        ):
            return
        self.config.reset()
        self.config.data["autostart"] = system_info.autostart_enabled()
        self.config.save()
        self.reload()
        self.settings_changed.emit()
        self.folder_changed.emit(self.folder_edit.text())
        self.toast.emit("Настройки сброшены к значениям по умолчанию", "ok")
