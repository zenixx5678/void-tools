"""Страница «Сортировка»: dry-run предпросмотр, применение, отмена."""

from __future__ import annotations

import copy
import os

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView, QFileDialog, QHBoxLayout, QHeaderView, QLineEdit, QProgressBar,
    QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from voidtools import cleaner, sorter, system_info
from voidtools.config import Config
from voidtools.journal import Journal
from voidtools.rules import RulesManager
from voidtools.ui.widgets import Card, ConfirmDialog, Page, Pill, Worker, label

PLACEHOLDER_EMPTY = "Нажмите «Предпросмотр», чтобы увидеть будущие перемещения.\nФайлы при этом не изменяются."


class FlowPage(Page):
    journal_changed = Signal()
    toast = Signal(str, str)

    def __init__(self, config: Config, journal: Journal, rules: RulesManager, parent: QWidget | None = None):
        super().__init__(parent, scrollable=False)
        self.config = config
        self.journal = journal
        self.rules = rules
        self._busy = False
        self._plan: dict | None = None
        self._worker: Worker | None = None
        self._undo_entry_id: str | None = None

        header = self.make_header(
            "Сортировка", "Разложите файлы по категориям — с предпросмотром и отменой",
        )
        self.undo_btn = QPushButton("↶  Отменить последнюю")
        self.undo_btn.setObjectName("ghost")
        self.undo_btn.setCursor(Qt.PointingHandCursor)
        self.undo_btn.setToolTip("Вернуть файлы последней сортировки на прежние места")
        self.undo_btn.clicked.connect(self._on_undo_clicked)
        header.addWidget(self.undo_btn)
        self.body.addLayout(header)

        # ------------------------------------------------------------ path card
        path_card = Card(margins=(22, 18, 22, 18), spacing=12)
        path_card.body.addWidget(label("ПАПКА ДЛЯ СОРТИРОВКИ", "statLabel"))
        path_row = QHBoxLayout()
        path_row.setSpacing(10)
        self.path_edit = QLineEdit()
        self.path_edit.setPlaceholderText("Например, C:\\Users\\Имя\\Downloads")
        self.path_edit.setClearButtonEnabled(True)
        self.path_edit.textEdited.connect(self._on_path_edited)
        path_row.addWidget(self.path_edit, 1)
        self.browse_btn = QPushButton("Обзор…")
        self.browse_btn.setObjectName("ghost")
        self.browse_btn.setCursor(Qt.PointingHandCursor)
        self.browse_btn.clicked.connect(self._browse)
        path_row.addWidget(self.browse_btn)
        path_card.body.addLayout(path_row)
        path_card.body.addWidget(label(
            "Сортируются только файлы в корне выбранной папки; вложенные папки не затрагиваются. "
            "Временные и служебные файлы (например, .crdownload, .tmp) игнорируются.",
            "small", wrap=True,
        ))

        actions = QHBoxLayout()
        actions.setSpacing(10)
        self.status_label = label("Выберите папку и нажмите «Предпросмотр»", "muted")
        actions.addWidget(self.status_label, 1)
        self.progress = QProgressBar()
        self.progress.setObjectName("barThin")
        self.progress.setRange(0, 0)
        self.progress.setFixedWidth(110)
        self.progress.setVisible(False)
        actions.addWidget(self.progress)
        self.preview_btn = QPushButton("Предпросмотр")
        self.preview_btn.setObjectName("ghost")
        self.preview_btn.setCursor(Qt.PointingHandCursor)
        self.preview_btn.setToolTip("Построить план перемещений, ничего не меняя на диске")
        self.preview_btn.clicked.connect(self.start_preview)
        actions.addWidget(self.preview_btn)
        self.sort_btn = QPushButton("Сортировать")
        self.sort_btn.setObjectName("primary")
        self.sort_btn.setCursor(Qt.PointingHandCursor)
        self.sort_btn.setEnabled(False)
        self.sort_btn.clicked.connect(self.start_sort)
        actions.addWidget(self.sort_btn)
        path_card.body.addLayout(actions)
        self.body.addWidget(path_card)

        # --------------------------------------------------------------- summary
        summary = QHBoxLayout()
        summary.setSpacing(8)
        self.pill_moves = Pill("К перемещению: —", "accent")
        self.pill_skipped = Pill("Пропущено: —", "muted")
        self.pill_bytes = Pill("Объём: —", "muted")
        summary.addWidget(self.pill_moves)
        summary.addWidget(self.pill_skipped)
        summary.addWidget(self.pill_bytes)
        summary.addStretch(1)
        self.body.addLayout(summary)

        # ----------------------------------------------------------------- table
        table_card = Card(margins=(10, 10, 10, 10), spacing=0)
        self.placeholder = label(PLACEHOLDER_EMPTY, "muted", wrap=True)
        self.placeholder.setAlignment(Qt.AlignCenter)
        self.placeholder.setMinimumHeight(200)
        table_card.body.addWidget(self.placeholder)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["ФАЙЛ", "КАТЕГОРИЯ", "КУДА", "РАЗМЕР", "СТАТУС"])
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(36)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setFocusPolicy(Qt.NoFocus)
        hdr = self.table.horizontalHeader()
        hdr.setFixedHeight(36)
        hdr.setSectionResizeMode(0, QHeaderView.Stretch)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(2, QHeaderView.Stretch)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.table.setVisible(False)
        table_card.body.addWidget(self.table, 1)
        self.body.addWidget(table_card, 1)

        self._default_folder()

    # ------------------------------------------------------------------ helpers
    def _default_folder(self) -> None:
        folder = str(self.config.get("downloads_dir") or "").strip()
        if not folder or not os.path.isdir(folder):
            folder = system_info.downloads_dir()
        self.path_edit.blockSignals(True)
        self.path_edit.setText(folder)
        self.path_edit.blockSignals(False)
        self._invalidate_plan()

    def _browse(self) -> None:
        start = self.path_edit.text().strip() or system_info.downloads_dir()
        chosen = QFileDialog.getExistingDirectory(self, "Выберите папку для сортировки", start)
        if chosen:
            self.path_edit.setText(os.path.normpath(chosen))
            self._on_path_edited(self.path_edit.text())

    def _on_path_edited(self, _text: str = "") -> None:
        self._invalidate_plan()
        self.status_label.setText("Папка изменена — постройте новый предпросмотр")

    def _invalidate_plan(self) -> None:
        self._plan = None
        self.table.setRowCount(0)
        self.table.setVisible(False)
        self.placeholder.setText(PLACEHOLDER_EMPTY)
        self.placeholder.setVisible(True)
        self.pill_moves.setText("К перемещению: —")
        self.pill_skipped.setText("Пропущено: —")
        self.pill_bytes.setText("Объём: —")
        self.sort_btn.setEnabled(False)

    def _refresh_undo(self) -> None:
        entry = self.journal.last_undoable_sort()
        self.undo_btn.setEnabled(entry is not None and not self._busy)
        if entry is not None:
            folder = entry.get("meta", {}).get("folder", "")
            self.undo_btn.setToolTip(f"Вернуть файлы на место: {folder}")
        else:
            self.undo_btn.setToolTip("Нет сортировок, которые можно отменить")

    def _set_busy(self, busy: bool, status: str | None = None) -> None:
        self._busy = busy
        self.progress.setVisible(busy)
        self.preview_btn.setEnabled(not busy)
        self.browse_btn.setEnabled(not busy)
        self.path_edit.setEnabled(not busy)
        has_moves = bool(self._plan and self._plan.get("moves"))
        self.sort_btn.setEnabled(not busy and has_moves)
        self._refresh_undo()
        if status is not None:
            self.status_label.setText(status)

    def _window_busy_with_auto(self) -> bool:
        window = self.window()
        return bool(getattr(window, "auto_busy", False))

    def _options(self) -> tuple[bool, bool]:
        return bool(self.config.get("sort_by_date", False)), bool(self.config.get("content_detection", False))

    # ----------------------------------------------------------------- preview
    def start_preview(self) -> None:
        if self._busy:
            return
        if self._window_busy_with_auto():
            self.toast.emit("Сейчас идёт автосортировка — попробуйте через несколько секунд", "warn")
            return
        folder = self.path_edit.text().strip().strip('"')
        if not folder or not os.path.isdir(folder):
            self.toast.emit("Папка не найдена — проверьте путь", "bad")
            return
        folder = os.path.abspath(folder)
        if folder != str(self.config.get("downloads_dir") or ""):
            self.config.set("downloads_dir", folder)
        sort_by_date, content_detection = self._options()
        rules_copy = copy.deepcopy(self.rules.all())
        self._invalidate_plan()
        self._set_busy(True, "Строим план перемещений…")
        worker = Worker(
            sorter.build_plan, folder, rules_copy,
            sort_by_date=sort_by_date, content_detection=content_detection,
        )
        worker.succeeded.connect(self._on_preview_done)
        worker.failed.connect(self._on_worker_failed)
        worker.finished.connect(worker.deleteLater)
        self._worker = worker
        worker.start()

    def _on_preview_done(self, result: object) -> None:
        plan = result if isinstance(result, dict) else {}
        if not plan.get("exists"):
            self._invalidate_plan()
            self._set_busy(False, "Папка не найдена")
            self.toast.emit("Папка не найдена или недоступна", "bad")
            return
        self._plan = plan
        moves = plan.get("moves", [])
        skipped = plan.get("skipped", [])
        self.table.setRowCount(len(moves))
        accent = QColor("#C4B5FD")
        dim = QColor("#8A8AA8")
        amber = QColor("#FCD34D")
        for row, item in enumerate(moves):
            name_item = QTableWidgetItem(item["name"])
            name_item.setToolTip(item["source"])
            cat_item = QTableWidgetItem(item["category"])
            cat_item.setForeground(accent)
            rel_dir = os.path.relpath(item["dest_dir"], plan["folder"]).replace("\\", "/")
            dest_item = QTableWidgetItem(rel_dir)
            dest_item.setToolTip(item["dest"])
            size_item = QTableWidgetItem(system_info.format_bytes(item.get("size", 0)))
            size_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            status_text = "Конфликт имён" if item.get("conflict") else "OK"
            status_item = QTableWidgetItem(status_text)
            status_item.setForeground(amber if item.get("conflict") else dim)
            status_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            for column, cell in enumerate((name_item, cat_item, dest_item, size_item, status_item)):
                self.table.setItem(row, column, cell)

        self.pill_moves.setText(f"К перемещению: {len(moves)}")
        self.pill_skipped.setText(f"Пропущено: {len(skipped)}")
        self.pill_bytes.setText(f"Объём: {system_info.format_bytes(plan.get('total_bytes', 0))}")

        if moves:
            self.placeholder.setVisible(False)
            self.table.setVisible(True)
            self._set_busy(False, "План готов — проверьте перемещения и нажмите «Сортировать»")
        else:
            self.placeholder.setText("Подходящих для сортировки файлов нет: папка уже разложена или ни один файл не подошёл под правила.")
            self.placeholder.setVisible(True)
            self.table.setVisible(False)
            self._set_busy(False, "Перемещать нечего")

    # -------------------------------------------------------------------- sort
    def start_sort(self) -> None:
        if self._busy or not self._plan:
            return
        plan = self._plan
        moves = plan.get("moves", [])
        if not moves:
            return
        if self._window_busy_with_auto():
            self.toast.emit("Сейчас идёт автосортировка — попробуйте через несколько секунд", "warn")
            return
        total = int(plan.get("total_bytes", 0))
        text = (
            f"Будет перемещено файлов: {len(moves)} (объём {system_info.format_bytes(total)}).\n\n"
            f"Папка: {plan.get('folder', '')}\n"
            "При совпадении имён к файлу добавится суффикс _1, _2…\n\n"
            "Операцию можно отменить кнопкой «Отменить последнюю»."
        )
        if not ConfirmDialog.ask(self, "Переместить файлы?", text, confirm_text="Переместить"):
            return
        self._set_busy(True, "Перемещаем файлы…")
        worker = Worker(sorter.apply_plan, plan, self.journal)
        worker.succeeded.connect(self._on_sort_done)
        worker.failed.connect(self._on_worker_failed)
        worker.finished.connect(worker.deleteLater)
        self._worker = worker
        worker.start()

    def _on_sort_done(self, result: object) -> None:
        data = result if isinstance(result, dict) else {}
        moved = int(data.get("moved", 0))
        errors = data.get("errors", []) or []
        self._invalidate_plan()
        self._set_busy(False, "Готово")
        self.journal_changed.emit()
        if moved:
            message = f"Сортировка завершена: перемещено файлов — {moved}"
            if errors:
                message += f", ошибок — {len(errors)}"
            self.toast.emit(message, "ok" if not errors else "warn")
        else:
            self.toast.emit("Не удалось переместить файлы" + (f": {errors[0]['error']}" if errors else ""), "bad")
        # показываем актуальное состояние папки
        self.start_preview()

    # -------------------------------------------------------------------- undo
    def _on_undo_clicked(self) -> None:
        if self._busy:
            return
        entry = self.journal.last_undoable_sort()
        if entry is None:
            self.toast.emit("Нет сортировок, которые можно отменить", "muted")
            return
        folder = entry.get("meta", {}).get("folder", "")
        count = len(entry.get("moves", []))
        text = (
            f"Файлы ({count} шт.) будут возвращены на прежние места.\n\n"
            f"Из папки: {folder}\n\n"
            "Если файл уже изменён или перемещён вручную, он останется на месте."
        )
        if not ConfirmDialog.ask(self, "Отменить последнюю сортировку?", text,
                                 confirm_text="Вернуть файлы", cancel_text="Не отменять"):
            return
        self._set_busy(True, "Возвращаем файлы…")
        worker = Worker(sorter.undo_last_sort, self.journal)
        worker.succeeded.connect(self._on_undo_done)
        worker.failed.connect(self._on_worker_failed)
        worker.finished.connect(worker.deleteLater)
        self._worker = worker
        worker.start()

    def _on_undo_done(self, result: object) -> None:
        data = result if isinstance(result, dict) else {}
        restored = int(data.get("restored", 0))
        failed = int(data.get("failed", 0))
        entry = data.get("entry") or {}
        self._invalidate_plan()
        self._set_busy(False, "Отмена выполнена")
        self.journal_changed.emit()
        if restored and not failed:
            self.toast.emit(f"Файлы возвращены на прежние места: {restored}", "ok")
        elif restored and failed:
            self.toast.emit(f"Возвращено файлов: {restored}, не удалось вернуть: {failed}", "warn")
        elif failed:
            self.toast.emit(f"Не удалось вернуть файлы: {failed}. Возможно, они уже перемещены или удалены", "warn")
        else:
            self.toast.emit("Отменять нечего", "muted")
        folder = str(entry.get("meta", {}).get("folder", ""))
        if folder and os.path.isdir(folder) and os.path.normcase(os.path.abspath(folder)) == os.path.normcase(os.path.abspath(self.path_edit.text().strip())):
            self.start_preview()
        else:
            self._refresh_undo()

    # ------------------------------------------------------------------ errors
    def _on_worker_failed(self, message: str) -> None:
        self._set_busy(False, "Произошла ошибка")
        self.toast.emit(f"Ошибка: {message}", "bad")

    # ------------------------------------------------------------------- hooks
    def apply_folder(self, folder: str) -> None:
        """Сменить папку по умолчанию (вызывается из настроек)."""
        if self._busy or not folder:
            return
        self.path_edit.blockSignals(True)
        self.path_edit.setText(folder)
        self.path_edit.blockSignals(False)
        self._invalidate_plan()
        self.status_label.setText("Папка по умолчанию изменена — постройте предпросмотр")

    def invalidate_plan(self) -> None:
        if not self._busy:
            self._invalidate_plan()
            self._refresh_undo()

    def on_show(self) -> None:
        if not self.path_edit.text().strip():
            self._default_folder()
        self._refresh_undo()
