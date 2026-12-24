"""Страница «Правила»: просмотр и редактирование правил сортировки."""

from __future__ import annotations

import copy
import re

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView, QDialog, QFormLayout, QHBoxLayout, QHeaderView, QLineEdit,
    QPlainTextEdit, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from voidtools.rules import RulesManager
from voidtools.ui.widgets import Card, ConfirmDialog, Page, label

_EXT_RE = re.compile(r"^\.[a-z0-9][a-z0-9.+_-]*$")


class RuleDialog(QDialog):
    """Диалог добавления/редактирования правила."""

    def __init__(self, parent: QWidget | None, category: str | None = None, rule: dict | None = None):
        super().__init__(parent)
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.setModal(True)
        self.setFixedWidth(540)
        self._editing = category is not None
        self._original: dict = copy.deepcopy(rule or {})
        self.result_rule: tuple[str, dict] | None = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        card = Card(self, "card", margins=(26, 22, 26, 20), spacing=12)
        outer.addWidget(card)
        card.body.addWidget(label("Изменить правило" if self._editing else "Новое правило", "h2"))
        if self._editing and self._original.get("is_default_pdf"):
            card.body.addWidget(label(
                "Это правило запасное для PDF: под него попадают PDF-файлы, не подошедшие другим правилам.",
                "small", wrap=True,
            ))

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignLeft | Qt.AlignTop)
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(10)
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)

        self.ed_cat = QLineEdit(category or "")
        self.ed_cat.setPlaceholderText("Например, Design")
        if self._editing:
            self.ed_cat.setEnabled(False)
        self.ed_folder = QLineEdit(str(self._original.get("folder", "")))
        self.ed_folder.setPlaceholderText("Например, Design/Assets")
        self.ed_ext = QLineEdit(", ".join(self._original.get("extensions", []) or []))
        self.ed_ext.setPlaceholderText(".psd, .ai, .fig")
        self.ed_kw = QLineEdit(", ".join(self._original.get("name_contains", []) or []))
        self.ed_kw.setPlaceholderText("Необязательно: invoice, договор")
        self.ed_regex = QPlainTextEdit("\n".join(self._original.get("regex", []) or []))
        self.ed_regex.setPlaceholderText("Необязательно: по одному выражению в строке")
        self.ed_regex.setFixedHeight(70)
        self.ed_min = QLineEdit(str(self._original["size_min_mb"]) if "size_min_mb" in self._original else "")
        self.ed_min.setPlaceholderText("Необязательно, МБ")
        self.ed_max = QLineEdit(str(self._original["size_max_mb"]) if "size_max_mb" in self._original else "")
        self.ed_max.setPlaceholderText("Необязательно, МБ")

        form.addRow(label("Категория", "muted"), self.ed_cat)
        form.addRow(label("Папка", "muted"), self.ed_folder)
        form.addRow(label("Расширения", "muted"), self.ed_ext)
        form.addRow(label("Ключевые слова", "muted"), self.ed_kw)
        form.addRow(label("Регулярные выражения", "muted"), self.ed_regex)
        form.addRow(label("Мин. размер", "muted"), self.ed_min)
        form.addRow(label("Макс. размер", "muted"), self.ed_max)
        card.body.addLayout(form)

        card.body.addWidget(label(
            "Расширения — через запятую. Если заданы ключевые слова или регулярные выражения, "
            "файл должен совпасть хотя бы с одним из них (после проверки расширения и размера).",
            "small", wrap=True,
        ))
        self.error_label = label("", "small", wrap=True)
        self.error_label.setStyleSheet("color: #FDA4AF;")
        self.error_label.setVisible(False)
        card.body.addWidget(self.error_label)

        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        buttons.addStretch(1)
        cancel = QPushButton("Отмена")
        cancel.setObjectName("ghost")
        cancel.setCursor(Qt.PointingHandCursor)
        cancel.clicked.connect(self.reject)
        save = QPushButton("Сохранить")
        save.setObjectName("primary")
        save.setCursor(Qt.PointingHandCursor)
        save.setDefault(True)
        save.clicked.connect(self._try_accept)
        buttons.addWidget(cancel)
        buttons.addWidget(save)
        card.body.addLayout(buttons)

    def _fail(self, message: str) -> None:
        self.error_label.setText(message)
        self.error_label.setVisible(True)

    def _try_accept(self) -> None:
        category = self.ed_cat.text().strip()
        if not category:
            return self._fail("Укажите название категории.")
        parent = self.parent()
        if not self._editing and parent is not None and hasattr(parent, "rules") and category in parent.rules.all():
            return self._fail(f"Категория «{category}» уже существует — выберите другое имя.")
        folder = self.ed_folder.text().strip().replace("\\", "/").strip("/")
        if not folder:
            return self._fail("Укажите папку назначения (можно с вложенностью: Design/Assets).")
        if ".." in folder.split("/") or ":" in folder:
            return self._fail("Папка назначения должна быть относительной и без «..».")

        raw_exts = self.ed_ext.text().replace(";", ",").split(",")
        extensions: list[str] = []
        for raw in raw_exts:
            ext = raw.strip().lower()
            if not ext:
                continue
            if not ext.startswith("."):
                ext = "." + ext
            if not _EXT_RE.match(ext):
                return self._fail(f"Некорректное расширение: «{raw.strip()}». Пример: .psd, .ai")
            if ext not in extensions:
                extensions.append(ext)
        if not extensions:
            return self._fail("Укажите хотя бы одно расширение — иначе правило затронет все файлы.")

        keywords = [k.strip() for k in self.ed_kw.text().split(",") if k.strip()]
        regexes = [line.strip() for line in self.ed_regex.toPlainText().splitlines() if line.strip()]
        for pattern in regexes:
            try:
                re.compile(pattern)
            except re.error as exc:
                return self._fail(f"Ошибка в регулярном выражении «{pattern}»: {exc}")

        def parse_size(text: str, field: str) -> float | None:
            text = text.strip().replace(",", ".")
            if not text:
                return None
            try:
                value = float(text)
            except ValueError:
                raise ValueError(f"Поле «{field}» должно быть числом (например, 5 или 2.5).")
            if value < 0:
                raise ValueError(f"Поле «{field}» не может быть отрицательным.")
            return value

        try:
            size_min = parse_size(self.ed_min.text(), "Мин. размер")
            size_max = parse_size(self.ed_max.text(), "Макс. размер")
        except ValueError as exc:
            return self._fail(str(exc))
        if size_min is not None and size_max is not None and size_min > size_max:
            return self._fail("Минимальный размер не может быть больше максимального.")

        rule = copy.deepcopy(self._original)
        rule["folder"] = folder
        rule["extensions"] = extensions
        rule["name_contains"] = keywords
        rule["regex"] = regexes
        rule.pop("size_min_mb", None)
        rule.pop("size_max_mb", None)
        if size_min is not None:
            rule["size_min_mb"] = int(size_min) if float(size_min).is_integer() else size_min
        if size_max is not None:
            rule["size_max_mb"] = int(size_max) if float(size_max).is_integer() else size_max
        if not self._editing:
            rule.pop("is_default_pdf", None)
        self.result_rule = (category, rule)
        self.accept()


class RulesPage(Page):
    rules_changed = Signal()
    toast = Signal(str, str)

    def __init__(self, rules: RulesManager, parent: QWidget | None = None):
        super().__init__(parent, scrollable=True)
        self.rules = rules
        self._order: list[str] = []

        header = self.make_header(
            "Правила", "Как VOID Tools раскладывает файлы по папкам. Правила проверяются по порядку.",
        )
        self.add_btn = QPushButton("＋  Добавить правило")
        self.add_btn.setObjectName("primary")
        self.add_btn.setCursor(Qt.PointingHandCursor)
        self.add_btn.clicked.connect(self._add_rule)
        header.addWidget(self.add_btn)
        self.body.addLayout(header)

        banner = Card(object_name="banner", margins=(16, 12, 16, 12), spacing=0)
        banner_text = label(
            "Правило срабатывает, если совпало расширение (или реальный тип файла при включённом определении по сигнатуре) "
            "и условия по имени/размеру. PDF без совпадений попадает в правило «PDF по умолчанию». "
            "Игнорируемые файлы (.tmp, .crdownload и др.) не сортируются.",
            "muted", wrap=True,
        )
        banner_text.setStyleSheet("color: #A9C4E8;")
        banner.body.addWidget(banner_text)
        self.body.addWidget(banner)

        card = Card(margins=(10, 10, 10, 10), spacing=8)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["КАТЕГОРИЯ", "ПАПКА", "РАСШИРЕНИЯ", "УСЛОВИЯ"])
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
        self.table.itemSelectionChanged.connect(self._update_buttons)
        self.table.cellDoubleClicked.connect(lambda *_: self._edit_rule())
        self.table.setMinimumHeight(420)
        card.body.addWidget(self.table)

        toolbar = QHBoxLayout()
        toolbar.setContentsMargins(8, 2, 8, 6)
        toolbar.setSpacing(8)
        self.edit_btn = QPushButton("Изменить")
        self.edit_btn.setObjectName("ghost")
        self.edit_btn.clicked.connect(self._edit_rule)
        self.delete_btn = QPushButton("Удалить")
        self.delete_btn.setObjectName("ghost")
        self.delete_btn.clicked.connect(self._delete_rule)
        self.reset_btn = QPushButton("Сбросить к значениям по умолчанию")
        self.reset_btn.setObjectName("ghost")
        self.reset_btn.clicked.connect(self._reset_rules)
        toolbar.addWidget(self.edit_btn)
        toolbar.addWidget(self.delete_btn)
        toolbar.addStretch(1)
        toolbar.addWidget(self.reset_btn)
        card.body.addLayout(toolbar)
        self.body.addWidget(card)
        self.body.addStretch(1)

        self.refresh()

    # ------------------------------------------------------------------ helpers
    def _selected_category(self) -> str | None:
        rows = self.table.selectionModel().selectedRows() if self.table.selectionModel() else []
        if not rows:
            return None
        index = rows[0].row()
        if 0 <= index < len(self._order):
            return self._order[index]
        return None

    def _update_buttons(self) -> None:
        has_selection = self._selected_category() is not None
        self.edit_btn.setEnabled(has_selection)
        self.delete_btn.setEnabled(has_selection)

    @staticmethod
    def _conditions_text(rule: dict) -> str:
        parts: list[str] = []
        if rule.get("is_default_pdf"):
            parts.append("PDF по умолчанию")
        if "size_min_mb" in rule:
            parts.append(f"размер ≥ {rule['size_min_mb']} МБ")
        if "size_max_mb" in rule:
            parts.append(f"размер ≤ {rule['size_max_mb']} МБ")
        keywords = rule.get("name_contains") or []
        if keywords:
            shown = ", ".join(str(k) for k in keywords[:4])
            if len(keywords) > 4:
                shown += f" +{len(keywords) - 4}"
            parts.append(f"слова: {shown}")
        regexes = rule.get("regex") or []
        if regexes:
            parts.append(f"regex: {len(regexes)}")
        if rule.get("conditions"):
            parts.append("вложенные условия")
        return " · ".join(parts) if parts else "—"

    def refresh(self) -> None:
        self.rules.load()
        self._order = list(self.rules.all().keys())
        self.table.setRowCount(len(self._order))
        accent = QColor("#C4B5FD")
        dim = QColor("#8A8AA8")
        for row, category in enumerate(self._order):
            rule = self.rules.get(category) or {}
            cat_item = QTableWidgetItem(category)
            cat_item.setForeground(accent)
            folder_item = QTableWidgetItem(str(rule.get("folder", "—")))
            exts = ", ".join(rule.get("extensions", []) or [])
            ext_item = QTableWidgetItem(exts if exts else "—")
            ext_item.setToolTip(exts)
            cond_item = QTableWidgetItem(self._conditions_text(rule))
            cond_item.setForeground(dim)
            cond_item.setToolTip(cond_item.text())
            for column, cell in enumerate((cat_item, folder_item, ext_item, cond_item)):
                self.table.setItem(row, column, cell)
        self._update_buttons()

    # ------------------------------------------------------------------ actions
    def _add_rule(self) -> None:
        dialog = RuleDialog(self, None, {"folder": "", "extensions": [], "name_contains": [], "regex": []})
        if dialog.exec() != QDialog.Accepted or not dialog.result_rule:
            return
        category, rule = dialog.result_rule
        if category in self.rules.all():
            self.toast.emit(f"Категория «{category}» уже существует", "warn")
            return
        self.rules.set_rule(category, rule)
        self.refresh()
        self.rules_changed.emit()
        self.toast.emit(f"Правило «{category}» добавлено", "ok")

    def _edit_rule(self) -> None:
        category = self._selected_category()
        if not category:
            self.toast.emit("Выберите правило в таблице", "muted")
            return
        rule = self.rules.get(category)
        if not rule:
            return
        dialog = RuleDialog(self, category, rule)
        if dialog.exec() != QDialog.Accepted or not dialog.result_rule:
            return
        new_category, new_rule = dialog.result_rule
        if new_category != category:
            self.rules.remove(category)
        self.rules.set_rule(new_category, new_rule)
        self.refresh()
        self.rules_changed.emit()
        self.toast.emit(f"Правило «{new_category}» сохранено", "ok")

    def _delete_rule(self) -> None:
        category = self._selected_category()
        if not category:
            return
        rule = self.rules.get(category) or {}
        extra = ""
        if rule.get("is_default_pdf"):
            extra = "\n\nЭто запасное правило для PDF: файлы без совпадений перестанут сортироваться."
        if not ConfirmDialog.ask(
            self, f"Удалить правило «{category}»?",
            "Файлы, которые подходили под это правило, перестанут сортироваться или попадут под другие правила." + extra,
            confirm_text="Удалить", danger=True,
        ):
            return
        self.rules.remove(category)
        self.refresh()
        self.rules_changed.emit()
        self.toast.emit(f"Правило «{category}» удалено", "ok")

    def _reset_rules(self) -> None:
        if not ConfirmDialog.ask(
            self, "Сбросить правила?",
            "Все ваши изменения в правилах будут заменены набором по умолчанию. Это действие нельзя отменить.",
            confirm_text="Сбросить", danger=True,
        ):
            return
        self.rules.reset()
        self.refresh()
        self.rules_changed.emit()
        self.toast.emit("Правила сброшены к значениям по умолчанию", "ok")

    def on_show(self) -> None:
        self.refresh()
