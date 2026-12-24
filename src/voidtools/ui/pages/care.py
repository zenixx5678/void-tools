"""Страница «Оптимизация»: предпросмотр и безопасная очистка."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox, QHBoxLayout, QLabel, QProgressBar, QPushButton, QVBoxLayout, QWidget,
)

from voidtools import cleaner, system_info
from voidtools.config import Config
from voidtools.journal import Journal
from voidtools.ui.widgets import (
    Card, ConfirmDialog, Glyph, Page, SoftCard, Worker, clear_layout, label,
)


class CarePage(Page):
    journal_changed = Signal()
    toast = Signal(str, str)

    def __init__(self, config: Config, journal: Journal, parent: QWidget | None = None):
        super().__init__(parent, scrollable=True)
        self.config = config
        self.journal = journal
        self._scan: dict[str, dict[str, int]] | None = None
        self._worker: Worker | None = None
        self._busy = False
        self._loading = True

        header = self.make_header("Оптимизация", "Безопасная очистка: сначала предпросмотр, затем действие")
        self.scan_btn = QPushButton("Сканировать")
        self.scan_btn.setObjectName("ghost")
        self.scan_btn.setCursor(Qt.PointingHandCursor)
        self.scan_btn.clicked.connect(lambda: self.start_scan())
        header.addWidget(self.scan_btn)
        self.body.addLayout(header)

        banner = Card(object_name="banner", margins=(16, 12, 16, 12), spacing=0)
        banner_row = QHBoxLayout()
        banner_row.setSpacing(10)
        b_glyph = Glyph("i", "blue", size=28, radius=8)
        banner_row.addWidget(b_glyph)
        b_text = label(
            "VOID Tools не удаляет ничего без предпросмотра. Занятые системой файлы пропускаются, "
            "а корзина очищается только по вашему явному выбору.",
            "muted", wrap=True,
        )
        b_text.setStyleSheet("color: #A9C4E8;")
        banner_row.addWidget(b_text, 1)
        banner.body.addLayout(banner_row)
        self.body.addWidget(banner)

        card = Card(margins=(22, 20, 22, 20), spacing=12)
        card.body.addWidget(label("КАТЕГОРИИ ОЧИСТКИ", "statLabel"))
        self.rows: dict[str, dict] = {}
        order = ("temp", "thumbnails", "recycle", "dns")
        cats = {c["id"]: c for c in cleaner.CATEGORIES}
        for cid in order:
            cat = cats[cid]
            row_widget = SoftCard()
            row = QHBoxLayout(row_widget)
            row.setContentsMargins(14, 12, 16, 12)
            row.setSpacing(13)
            checkbox = QCheckBox()
            checkbox.setCursor(Qt.PointingHandCursor)
            checkbox.setChecked(cid != "recycle")
            checkbox.toggled.connect(self._update_footer)
            row.addWidget(checkbox)
            glyph = Glyph(cat["glyph"], cat["accent"], size=42, radius=11)
            row.addWidget(glyph)
            texts = QVBoxLayout()
            texts.setSpacing(2)
            texts.addWidget(label(cat["title"], "h3"))
            desc = label(cat["desc"], "small", wrap=True)
            desc.setStyleSheet("color: #7F7F9F;")
            texts.addWidget(desc)
            row.addLayout(texts, 1)
            size_label = label("—", "muted")
            size_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            size_label.setMinimumWidth(190)
            row.addWidget(size_label)
            card.body.addWidget(row_widget)
            self.rows[cid] = {"checkbox": checkbox, "size": size_label, "cat": cat}

        footer = QHBoxLayout()
        footer.setSpacing(14)
        self.footer_label = label("Выберите категории и нажмите «Сканировать»", "muted")
        footer.addWidget(self.footer_label)
        footer.addStretch(1)
        self.progress = QProgressBar()
        self.progress.setObjectName("barThin")
        self.progress.setRange(0, 0)
        self.progress.setFixedWidth(120)
        self.progress.setVisible(False)
        footer.addWidget(self.progress)
        self.clean_btn = QPushButton("Очистить выбранное")
        self.clean_btn.setObjectName("primary")
        self.clean_btn.setCursor(Qt.PointingHandCursor)
        self.clean_btn.setEnabled(False)
        self.clean_btn.clicked.connect(self._on_clean_clicked)
        footer.addWidget(self.clean_btn)
        card.body.addSpacing(4)
        card.body.addLayout(footer)
        self.body.addWidget(card)
        self.body.addStretch(1)

        self._loading = False
        self._update_footer()

    # ------------------------------------------------------------------ helpers
    def selected_ids(self) -> list[str]:
        return [cid for cid, info in self.rows.items() if info["checkbox"].isChecked()]

    def _set_scan_labels(self, text: str, only: list[str] | None = None) -> None:
        for cid, info in self.rows.items():
            if only is None or cid in only:
                info["size"].setText(text)

    def _selected_estimate(self) -> tuple[int, int]:
        total_bytes = 0
        total_count = 0
        if self._scan:
            for cid in self.selected_ids():
                data = self._scan.get(cid, {})
                total_bytes += int(data.get("bytes", 0))
                total_count += int(data.get("count", 0))
        return total_bytes, total_count

    def _update_footer(self) -> None:
        if self._loading:
            return
        selected = self.selected_ids()
        if self._busy:
            self.clean_btn.setEnabled(False)
            return
        if not selected:
            self.footer_label.setText("Выберите хотя бы одну категорию")
        elif self._scan is None:
            self.footer_label.setText("Нажмите «Сканировать», чтобы оценить объём")
        else:
            size, count = self._selected_estimate()
            self.footer_label.setText(f"К очистке: {system_info.format_bytes(size)} · объектов: {count}")
        self.clean_btn.setEnabled(bool(selected) and self._scan is not None)

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.progress.setVisible(busy)
        self.scan_btn.setEnabled(not busy)
        for info in self.rows.values():
            info["checkbox"].setEnabled(not busy)
        self._update_footer()

    # --------------------------------------------------------------------- scan
    def start_scan(self) -> None:
        if self._busy:
            return
        ids = self.selected_ids()
        if not ids:
            self.toast.emit("Выберите хотя бы одну категорию для сканирования", "warn")
            return
        age_hours = int(self.config.get("temp_min_age_hours", 24))
        self._set_busy(True)
        self._set_scan_labels("…", ids)
        self.footer_label.setText("Сканирование…")
        self.scan_btn.setText("Сканирование…")
        worker = Worker(cleaner.scan, ids, age_hours)
        worker.succeeded.connect(self._on_scan_done)
        worker.failed.connect(self._on_worker_failed)
        worker.finished.connect(worker.deleteLater)
        self._worker = worker
        worker.start()

    def _on_scan_done(self, result: object) -> None:
        self._scan = result if isinstance(result, dict) else {}
        self._set_busy(False)
        self.scan_btn.setText("Сканировать снова")
        for cid, info in self.rows.items():
            data = self._scan.get(cid, {})
            if cid == "dns":
                info["size"].setText("готово к сбросу")
                info["size"].setToolTip("Размер не оценивается: сбрасывается кэш доменных имён")
            elif cid == "recycle":
                count = int(data.get("count", 0))
                info["size"].setText("пусто" if count == 0 else
                                     f"{system_info.format_bytes(data.get('bytes', 0))} · {count} объектов")
            else:
                count = int(data.get("count", 0))
                info["size"].setText("0 Б" if count == 0 else
                                     f"{system_info.format_bytes(data.get('bytes', 0))} · {count} файлов")
        self._update_footer()

    # -------------------------------------------------------------------- clean
    def _on_clean_clicked(self) -> None:
        if self._busy or self._scan is None:
            return
        ids = self.selected_ids()
        if not ids:
            return
        size, count = self._selected_estimate()
        names = "\n".join(f"  •  {self.rows[cid]['cat']['title']}" for cid in ids)
        text = (
            f"Будут очищены категории:\n{names}\n\n"
            f"Освободится примерно {system_info.format_bytes(size)} ({count} объектов).\n"
        )
        if "recycle" in ids:
            text += "\nКорзина очищается безвозвратно — файлы из неё восстановить нельзя."
        if self.config.get("confirm_before_clean", True):
            ok = ConfirmDialog.ask(
                self, "Очистить выбранное?", text, confirm_text="Очистить",
                danger="recycle" in ids,
            )
            if not ok:
                return

        age_hours = int(self.config.get("temp_min_age_hours", 24))
        self._set_busy(True)
        self.footer_label.setText("Очистка…")
        self.clean_btn.setText("Очистка…")
        worker = Worker(cleaner.clean, ids, age_hours)
        worker.succeeded.connect(self._on_clean_done)
        worker.failed.connect(self._on_worker_failed)
        worker.finished.connect(worker.deleteLater)
        self._worker = worker
        worker.start()

    def _on_clean_done(self, result: object) -> None:
        report = result if isinstance(result, dict) else {}
        freed = int(report.get("bytes", 0))
        count = int(report.get("count", 0))
        errors = int(report.get("errors", 0))
        items = report.get("items", {}) if isinstance(report.get("items"), dict) else {}
        failed_cats = [cid for cid, data in items.items() if isinstance(data, dict) and data.get("ok") is False]

        detail = f"Освобождено {system_info.format_bytes(freed)} · удалено объектов: {count}"
        if errors:
            detail += f" · ошибок: {errors}"
        if failed_cats:
            detail += " · не выполнено: " + ", ".join(failed_cats)
        self.journal.add(
            "clean", "Очистка системы", detail=detail,
            meta={"bytes": freed, "count": count, "errors": errors, "items": items},
        )
        self.journal_changed.emit()

        # сбрасываем устаревшие размеры и запускаем повторный скан
        self._scan = None
        self._set_busy(False)
        self.clean_btn.setText("Очистить выбранное")
        self._set_scan_labels("—")
        kind = "ok" if freed > 0 or count > 0 or not failed_cats else "warn"
        if freed <= 0 and count == 0 and not failed_cats:
            self.toast.emit("Очистка завершена: всё уже чисто", "ok")
        else:
            message = f"Очистка завершена: освобождено {system_info.format_bytes(freed)}"
            if errors:
                message += f", пропущено занятых файлов: {errors}"
            self.toast.emit(message, kind)
        if self.selected_ids():
            self.start_scan()
        else:
            self._update_footer()

    def _on_worker_failed(self, message: str) -> None:
        self._set_busy(False)
        self.scan_btn.setText("Сканировать" if self._scan is None else "Сканировать снова")
        self.clean_btn.setText("Очистить выбранное")
        self._update_footer()
        self.toast.emit(f"Ошибка: {message}", "bad")

    def on_show(self) -> None:
        self._update_footer()
