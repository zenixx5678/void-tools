"""Общие виджеты интерфейса VOID Tools."""

from __future__ import annotations

from typing import Any, Callable

from PySide6.QtCore import QPoint, QRectF, QSize, Qt, QThread, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import (
    QApplication, QDialog, QFrame, QHBoxLayout, QLabel, QProgressBar, QPushButton,
    QSizePolicy, QVBoxLayout, QWidget,
)

from voidtools.paths import asset


# --------------------------------------------------------------------- helpers
def rounded_pixmap(path: str | None, size: int, radius: int | None = None) -> QPixmap:
    """Загрузить картинку, вписать в квадрат size×size и скруглить углы."""
    source = QPixmap(path) if path else QPixmap()
    result = QPixmap(size, size)
    result.fill(Qt.transparent)
    if source.isNull():
        return result
    scaled = source.scaled(size, size, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
    painter = QPainter(result)
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
    path_ = QPainterPath()
    r = float(size / 2 if radius is None else radius)
    path_.addRoundedRect(QRectF(0, 0, size, size), r, r)
    painter.setClipPath(path_)
    x = (size - scaled.width()) // 2
    y = (size - scaled.height()) // 2
    painter.drawPixmap(x, y, scaled)
    painter.end()
    return result


def label(text: str = "", object_name: str | None = None, wrap: bool = False) -> QLabel:
    widget = QLabel(text)
    if object_name:
        widget.setObjectName(object_name)
    widget.setWordWrap(wrap)
    return widget


def clear_layout(layout) -> None:
    while layout.count():
        item = layout.takeAt(0)
        widget = item.widget()
        if widget is not None:
            widget.deleteLater()
        elif item.layout() is not None:
            clear_layout(item.layout())


class Card(QFrame):
    def __init__(self, parent: QWidget | None = None, object_name: str = "card", margins: tuple[int, int, int, int] = (20, 18, 20, 18), spacing: int = 12):
        super().__init__(parent)
        self.setObjectName(object_name)
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(*margins)
        self.body.setSpacing(spacing)


class SoftCard(QFrame):
    def __init__(self, parent: QWidget | None = None, object_name: str = "softCard"):
        super().__init__(parent)
        self.setObjectName(object_name)


class Pill(QLabel):
    def __init__(self, text: str = "", kind: str = "muted"):
        super().__init__(text)
        self.set_kind(kind)

    def set_kind(self, kind: str) -> None:
        mapping = {"ok": "pillOk", "warn": "pillWarn", "bad": "pillBad", "accent": "pillAccent", "muted": "pillMuted"}
        self.setObjectName(mapping.get(kind, "pillMuted"))
        self.style().unpolish(self)
        self.style().polish(self)


class Glyph(QLabel):
    def __init__(self, text: str, accent: str = "violet", size: int = 42, radius: int = 11):
        super().__init__(text)
        self.setObjectName(f"glyph{accent.capitalize()}")
        self.setAlignment(Qt.AlignCenter)
        self.setFixedSize(size, size)
        self.setProperty("radius", radius)


def style_bar(bar: QProgressBar, percent: float, force: str | None = None) -> None:
    if force:
        name = force
    elif percent >= 88:
        name = "barRose"
    elif percent >= 70:
        name = "barAmber"
    else:
        name = "barViolet"
    if bar.objectName() != name:
        bar.setObjectName(name)
        bar.style().unpolish(bar)
        bar.style().polish(bar)
    bar.setValue(int(max(0, min(100, round(percent)))))


# --------------------------------------------------------------------- stat card
class StatCard(Card):
    def __init__(self, title: str, parent: QWidget | None = None):
        super().__init__(parent, margins=(18, 15, 18, 15), spacing=6)
        self.setMinimumHeight(132)
        self.title = label(title.upper(), "statLabel")
        self.value = label("—", "statValue")
        self.sub = label("", "statSub")
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setRange(0, 100)
        style_bar(self.bar, 0)
        self.body.addWidget(self.title)
        self.body.addWidget(self.value)
        self.body.addWidget(self.sub)
        self.body.addStretch(1)
        self.body.addWidget(self.bar)

    def update_values(self, value: str, sub: str, percent: float, bar_force: str | None = None) -> None:
        self.value.setText(value)
        self.sub.setText(sub)
        style_bar(self.bar, percent, force=bar_force)


# ------------------------------------------------------------------- title bar
class TitleBar(QWidget):
    def __init__(self, window: QWidget, title: str = "VOID Tools", parent: QWidget | None = None):
        super().__init__(parent)
        self._window = window
        self._drag_offset: QPoint | None = None
        self.setObjectName("titleBar")
        self.setFixedHeight(44)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(22, 0, 12, 0)
        layout.setSpacing(8)

        caption = label(title, "titleCaption")
        layout.addWidget(caption)
        layout.addStretch(1)

        self.btn_min = QPushButton("—")
        self.btn_min.setObjectName("windowBtn")
        self.btn_min.setFixedSize(38, 30)
        self.btn_min.setToolTip("Свернуть")
        self.btn_min.clicked.connect(self._window.showMinimized)

        self.btn_max = QPushButton("□")
        self.btn_max.setObjectName("windowBtn")
        self.btn_max.setFixedSize(38, 30)
        self.btn_max.setToolTip("Развернуть")
        self.btn_max.clicked.connect(self.toggle_maximize)

        self.btn_close = QPushButton("✕")
        self.btn_close.setObjectName("windowBtnClose")
        self.btn_close.setFixedSize(38, 30)
        self.btn_close.setToolTip("Закрыть")
        self.btn_close.clicked.connect(self._window.close)

        for btn in (self.btn_min, self.btn_max, self.btn_close):
            layout.addWidget(btn)

    def toggle_maximize(self) -> None:
        if self._window.isMaximized():
            self._window.showNormal()
        else:
            self._window.showMaximized()
        self._sync_max_button()

    def _sync_max_button(self) -> None:
        self.btn_max.setText("❐" if self._window.isMaximized() else "□")
        self.btn_max.setToolTip("Восстановить" if self._window.isMaximized() else "Развернуть")

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.LeftButton:
            handle = self._window.windowHandle()
            if self._window.isMaximized():
                self._drag_offset = event.globalPosition().toPoint()
            elif handle is not None and handle.startSystemMove():
                self._drag_offset = event.globalPosition().toPoint()
            else:
                self._drag_offset = event.globalPosition().toPoint() - self._window.frameGeometry().topLeft()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._drag_offset is not None and event.buttons() & Qt.LeftButton and self._window.isMaximized():
            # вытаскиваем окно из максимизированного состояния вслед за курсором
            global_pos = event.globalPosition().toPoint()
            if (global_pos - self._drag_offset).manhattanLength() > 12:
                ratio = 0.5
                normal = self._window.normalGeometry()
                self._window.showNormal()
                new_x = int(global_pos.x() - normal.width() * ratio)
                new_y = int(global_pos.y() - 20)
                self._window.move(max(0, new_x), max(0, new_y))
                self._drag_offset = None
                self._sync_max_button()
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        self._drag_offset = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.LeftButton:
            self.toggle_maximize()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)


# ------------------------------------------------------------------- workers
class Worker(QThread):
    """Выполняет функцию в фоне и сообщает результат сигналами."""

    succeeded = Signal(object)
    failed = Signal(str)

    def __init__(self, fn: Callable[..., Any], *args: Any, **kwargs: Any):
        super().__init__()
        self._fn = fn
        self._args = args
        self._kwargs = kwargs

    def run(self) -> None:  # noqa: D401
        try:
            result = self._fn(*self._args, **self._kwargs)
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(str(exc))
            return
        self.succeeded.emit(result)


# ------------------------------------------------------------------- dialog
class ConfirmDialog(QDialog):
    def __init__(self, parent: QWidget | None, title: str, text: str, confirm_text: str = "Подтвердить",
                 cancel_text: str = "Отмена", danger: bool = False, width: int = 460):
        super().__init__(parent)
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.setModal(True)
        self.setAttribute(Qt.WA_TranslucentBackground, False)
        self.setFixedWidth(width)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        card = Card(self, "card", margins=(26, 24, 26, 22), spacing=12)
        outer.addWidget(card)

        title_label = label(title, "h2", wrap=True)
        text_label = label(text, "muted", wrap=True)
        text_label.setStyleSheet("color: #A9A9C6; font-size: 10pt;")
        card.body.addWidget(title_label)
        card.body.addWidget(text_label)
        card.body.addSpacing(6)

        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        buttons.addStretch(1)
        cancel = QPushButton(cancel_text)
        cancel.setObjectName("ghost")
        cancel.setCursor(Qt.PointingHandCursor)
        cancel.clicked.connect(self.reject)
        ok = QPushButton(confirm_text)
        ok.setObjectName("danger" if danger else "primary")
        ok.setCursor(Qt.PointingHandCursor)
        ok.setDefault(True)
        ok.clicked.connect(self.accept)
        buttons.addWidget(cancel)
        buttons.addWidget(ok)
        card.body.addLayout(buttons)

    @staticmethod
    def ask(parent: QWidget | None, title: str, text: str, confirm_text: str = "Подтвердить",
            cancel_text: str = "Отмена", danger: bool = False) -> bool:
        dialog = ConfirmDialog(parent, title, text, confirm_text, cancel_text, danger)
        return dialog.exec() == QDialog.Accepted


# ------------------------------------------------------------------- page base
class Page(QWidget):
    """Страница приложения: заголовок и содержимое (опционально с прокруткой)."""

    def __init__(self, parent: QWidget | None = None, scrollable: bool = True):
        super().__init__(parent)
        self.setObjectName("pageBody")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        if scrollable:
            from PySide6.QtWidgets import QScrollArea
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QFrame.NoFrame)
            scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            content = QWidget()
            content.setObjectName("scrollBody")
            self.body = QVBoxLayout(content)
            self.body.setContentsMargins(34, 12, 34, 30)
            self.body.setSpacing(16)
            scroll.setWidget(content)
            outer.addWidget(scroll)
            self.scroll = scroll
        else:
            self.body = outer
            self.body.setContentsMargins(34, 12, 34, 26)
            self.body.setSpacing(16)
            self.scroll = None

        self.title_label: QLabel | None = None
        self.subtitle_label: QLabel | None = None
        self.header_actions: QHBoxLayout | None = None

    def make_header(self, title: str, subtitle: str) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(12)
        column = QVBoxLayout()
        column.setSpacing(4)
        self.title_label = label(title, "h1")
        self.subtitle_label = label(subtitle, "muted")
        column.addWidget(self.title_label)
        column.addWidget(self.subtitle_label)
        row.addLayout(column)
        row.addStretch(1)
        self.header_actions = QHBoxLayout()
        self.header_actions.setSpacing(8)
        row.addLayout(self.header_actions)
        return row

    def on_show(self) -> None:  # вызывается при переходе на страницу
        pass
