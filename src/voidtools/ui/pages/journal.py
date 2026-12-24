"""Страница «Журнал»: единая история операций и отмена сортировок."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QHBoxLayout, QHeaderView, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from voidtools import sorter, system_info
from voidtools.journal import Journal
from voidtools.ui.widgets import Card, ConfirmDialog, Page, Worker, label

_KIND_TITLES = {"sort": "Сортировка", "clean": "Очистка", "undo": "Отмена"}
_KIND_COLORS = {"sort": "#C4B5FD", "clean": "#67E8F9", "undo": "#FCD34D"}


class JournalPage(Page):
    journal_changed = Signal()
    toast = Signal(str, str)

    def __init__(self, journal: Journal, parent: QWidget | None = None):
        super().__init__(parent, scrollable=False)
        self.journal = journal
        self._worker: Worker | None = None
        self._busy = False

        header = self.make_header("Журнал", "Единая история сортировок, очисток и отмен")
        self.undo_btn = QPushButton("↶  Отменить сортировку")
        self.undo_btn.setObjectName("ghost")
        self.undo_btn.setCursor(Qt.PointingHandCursor)
        self.undo_btn.clicked.connect(self._on_undo_clicked)
        header.addWidget(self.undo_btn)
        self.clear_btn = QPushButton("Очистить журнал")
        self.clear_btn.setObjectName("ghost")
        self.clear_btn.setCursor(Qt.PointingHandCursor)
        self.clear_btn.clicked.connect(self._on_clear_clicked)
        header.addWidget(self.clear_btn)
        self.body.addLayout(header)

        filter_row = QHBoxLayout()
        filter_row.setSpacing(10)
        filter_row.addWidget(label("Показать:", "muted"))
        self.filter_combo = QComboBox()
        self.filter_combo.addItem("Все события", "all")
        self.filter_combo.addItem("Сортировка", "sort")
        self.filter_combo.addItem("Очистка", "clean")
        self.filter_combo.addItem("Отмена", "undo")
        self.filter_combo.setFixedWidth(190)
        self.filter_combo.currentIndexChanged.connect(self._rebuild)
        filter_row.addWidget(self.filter_combo)
        filter_row.addStretch(1)
        self.count_label = label("", "small")
        filter_row.addWidget(self.count_label)
        self.body.addLayout(filter_row)

        card = Card(margins=(10, 10, 10, 10), spacing=0)
        self.placeholder = label(
            "Журнал пока пуст.\nЗапустите сортировку или очистку — здесь появится история операций.",
            "muted", wrap=True,
        )
        self.placeholder.setAlignment(Qt.AlignCenter)
        self.placeholder.setMinimumHeight(260)
        card.body.addWidget(self.placeholder)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["ВРЕМЯ", "ТИП", "СОБЫТИЕ", "ИТОГ", "СТАТУС"])
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(38)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setFocusPolicy(Qt.NoFocus)
        hdr = self.table.horizontalHeader()
        hdr.setFixedHeight(36)
        hdr.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(2, QHeaderView.Stretch)
        hdr.setSectionResizeMode(3, QHeaderView.Stretch)
        hdr.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.table.cellDoubleClicked.connect(self._show_details)
        self.table.setVisible(False)
        card.body.addWidget(self.table, 1)
        self.body.addWidget(card, 1)

        # показываем таблицу внутри карточки на всю доступную высоту
        self.placeholder.setMinimumHeight(320)
        self.table.setMinimumHeight(320)

    # ------------------------------------------------------------------ helpers
    def _filtered(self) -> list[dict]:
        kind = self.filter_combo.currentData()
        entries = self.journal.all()
        if kind and kind != "all":
            entries = [e for e in entries if e.get("kind") == kind]
        return entries

    def _update_buttons(self) -> None:
        self.undo_btn.setEnabled(not self._busy and self.journal.last_undoable_sort() is not None)
        self.clear_btn.setEnabled(not self._busy and bool(self.journal.entries))

    def _rebuild(self) -> None:
        entries = self._filtered()
        self.table.setRowCount(len(entries))
        dim = QColor("#8A8AA8")
        for row, entry in enumerate(entries):
            kind = str(entry.get("kind", ""))
            time_item = QTableWidgetItem(system_info.format_time(str(entry.get("ts", ""))))
            time_item.setForeground(dim)
            type_item = QTableWidgetItem(_KIND_TITLES.get(kind, kind))
            type_item.setForeground(QColor(_KIND_COLORS.get(kind, "#C4B5FD")))
            title_item = QTableWidgetItem(str(entry.get("title", "")))
            title_item.setToolTip(str(entry.get("title", "")))
            detail_item = QTableWidgetItem(str(entry.get("detail", "")))
            detail_item.setToolTip(str(entry.get("detail", "")))
            detail_item.setForeground(QColor("#B9B9D6"))

            if kind == "sort":
                if entry.get("undone"):
                    status_text, status_color = "отменено", "#FCD34D"
                else:
                    status_text, status_color = "в журнале", "#8A8AA8"
            elif kind == "clean":
                status_text, status_color = "выполнено", "#5EEAD4"
            else:
                status_text, status_color = "—", "#8A8AA8"
            status_item = QTableWidgetItem(status_text)
            status_item.setForeground(QColor(status_color))
            status_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            for column, cell in enumerate((time_item, type_item, title_item, detail_item, status_item)):
                self.table.setItem(row, column, cell)

        has_rows = bool(entries)
        self.table.setVisible(has_rows)
        self.placeholder.setVisible(not has_rows)
        if not has_rows:
            self.placeholder.setText(
                "По этому фильтру событий нет." if self.journal.entries
                else "Журнал пока пуст.\nЗапустите сортировку или очистку — здесь появится история операций."
            )
        total = len(self.journal.entries)
        self.count_label.setText(f"Показано {len(entries)} из {total}")
        self._update_buttons()

    def _show_details(self, row: int, _column: int) -> None:
        entries = self._filtered()
        if not (0 <= row < len(entries)):
            return
        entry = entries[row]
        self.toast.emit(f"{entry.get('title', '')} — {entry.get('detail', '')}", "muted")

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self._update_buttons()

    # ------------------------------------------------------------------ actions
    def _on_undo_clicked(self) -> None:
        if self._busy:
            return
        if getattr(self.window(), "auto_busy", False):
            self.toast.emit("Сейчас идёт автосортировка — попробуйте через несколько секунд", "warn")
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
        self._set_busy(True)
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
        self._set_busy(False)
        self._rebuild()
        self.journal_changed.emit()
        if restored and not failed:
            self.toast.emit(f"Файлы возвращены на прежние места: {restored}", "ok")
        elif restored and failed:
            self.toast.emit(f"Возвращено файлов: {restored}, не удалось вернуть: {failed}", "warn")
        else:
            self.toast.emit("Не удалось вернуть файлы: возможно, они уже перемещены или удалены", "warn")

    def _on_clear_clicked(self) -> None:
        if self._busy or not self.journal.entries:
            return
        if not ConfirmDialog.ask(
            self, "Очистить журнал?",
            "История операций будет удалена. Отменить уже выполненные сортировки через журнал станет нельзя, "
            "а сами файлы останутся на местах.",
            confirm_text="Очистить", danger=True,
        ):
            return
        self.journal.clear()
        self._rebuild()
        self.journal_changed.emit()
        self.toast.emit("Журнал очищен", "ok")

    def _on_worker_failed(self, message: str) -> None:
        self._set_busy(False)
        self._rebuild()
        self.toast.emit(f"Ошибка: {message}", "bad")

    def on_show(self) -> None:
        self._rebuild()
