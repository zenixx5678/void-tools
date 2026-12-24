"""Страница «Обзор»: живые метрики, оценка состояния, последние операции."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QAbstractItemView, QFrame, QHBoxLayout, QHeaderView, QLabel, QProgressBar,
    QPushButton, QSizePolicy, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from voidtools import system_info
from voidtools.config import Config
from voidtools.journal import Journal
from voidtools.paths import asset
from voidtools.ui.widgets import (
    Card, Glyph, Page, Pill, SoftCard, label, style_bar,
)


class DashboardPage(Page):
    navigate = Signal(str)

    def __init__(self, config: Config, journal: Journal, parent: QWidget | None = None):
        super().__init__(parent, scrollable=True)
        self.config = config
        self.journal = journal
        self._tick = 0

        self.body.addLayout(self.make_header(
            "Обзор", "Состояние компьютера и последние действия VOID Tools"
        ))

        # ------------------------------------------------------------ stat cards
        stats_row = QHBoxLayout()
        stats_row.setSpacing(14)
        self.card_cpu = self._stat_card("Процессор", "CPU")
        self.card_ram = self._stat_card("Оперативная память", "RAM")
        self.card_disk = self._stat_card("Системный диск", "DISK")
        self.card_uptime = self._stat_card("Аптайм", "UP")
        for card in (self.card_cpu, self.card_ram, self.card_disk, self.card_uptime):
            stats_row.addWidget(card, 1)
        self.body.addLayout(stats_row)

        # ------------------------------------------------------------ hero row
        hero_row = QHBoxLayout()
        hero_row.setSpacing(14)

        hero = Card(object_name="cardAccent", margins=(24, 20, 24, 22), spacing=12)
        hero.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        hero_top = QHBoxLayout()
        hero_top.addWidget(label("СОСТОЯНИЕ СИСТЕМЫ", "statLabel"))
        hero_top.addStretch(1)
        self.health_pill = Pill("Оценка…", "accent")
        hero_top.addWidget(self.health_pill)
        hero.body.addLayout(hero_top)

        score_row = QHBoxLayout()
        score_row.setSpacing(10)
        self.score_value = label("—", "heroValue")
        score_row.addWidget(self.score_value)
        score_suffix = label("/ 100", "muted")
        score_suffix.setContentsMargins(0, 0, 0, 10)
        score_row.addWidget(score_suffix, 0, Qt.AlignBottom)
        score_row.addStretch(1)
        hero.body.addLayout(score_row)
        self.score_bar = QProgressBar()
        self.score_bar.setObjectName("barThin")
        self.score_bar.setRange(0, 100)
        self.score_bar.setTextVisible(False)
        hero.body.addWidget(self.score_bar)
        self.score_hint = label("", "muted", wrap=True)
        hero.body.addWidget(self.score_hint)
        hero.body.addStretch(1)

        actions = QHBoxLayout()
        actions.setSpacing(10)
        btn_clean = QPushButton("Быстрая очистка")
        btn_clean.setObjectName("primary")
        btn_clean.setCursor(Qt.PointingHandCursor)
        btn_clean.clicked.connect(lambda: self.navigate.emit("care"))
        btn_sort = QPushButton("Сортировать Загрузки")
        btn_sort.setObjectName("ghost")
        btn_sort.setCursor(Qt.PointingHandCursor)
        btn_sort.clicked.connect(lambda: self.navigate.emit("flow"))
        btn_auto = QPushButton("Автоматизация")
        btn_auto.setObjectName("ghost")
        btn_auto.setCursor(Qt.PointingHandCursor)
        btn_auto.clicked.connect(lambda: self.navigate.emit("automation"))
        for btn in (btn_clean, btn_sort, btn_auto):
            actions.addWidget(btn)
        actions.addStretch(1)
        hero.body.addLayout(actions)
        hero_row.addWidget(hero, 11)

        recent_card = Card(margins=(20, 18, 20, 18), spacing=10)
        recent_head = QHBoxLayout()
        recent_head.addWidget(label("ПОСЛЕДНИЕ ОПЕРАЦИИ", "statLabel"))
        recent_head.addStretch(1)
        btn_journal = QPushButton("Весь журнал →")
        btn_journal.setObjectName("linkBtn")
        btn_journal.setCursor(Qt.PointingHandCursor)
        btn_journal.clicked.connect(lambda: self.navigate.emit("journal"))
        recent_head.addWidget(btn_journal)
        recent_card.body.addLayout(recent_head)
        self.recent_box = QVBoxLayout()
        self.recent_box.setSpacing(8)
        recent_card.body.addLayout(self.recent_box)
        recent_card.body.addStretch(1)
        recent_card.setMinimumHeight(300)
        hero_row.addWidget(recent_card, 9)

        self.body.addLayout(hero_row)

        # ------------------------------------------------------------ bottom row
        bottom_row = QHBoxLayout()
        bottom_row.setSpacing(14)

        drives_card = Card(margins=(20, 18, 20, 18), spacing=10)
        drives_card.body.addWidget(label("ДИСКИ", "statLabel"))
        self.drives_box = QVBoxLayout()
        self.drives_box.setSpacing(12)
        drives_card.body.addLayout(self.drives_box)
        drives_card.body.addStretch(1)
        bottom_row.addWidget(drives_card, 1)

        proc_card = Card(margins=(20, 18, 20, 14), spacing=8)
        proc_card.body.addWidget(label("АКТИВНЫЕ ПРОЦЕССЫ · ТОП ПО ПАМЯТИ", "statLabel"))
        self.proc_table = QTableWidget(0, 3)
        self.proc_table.setHorizontalHeaderLabels(["ПРОЦЕСС", "PID", "ПАМЯТЬ"])
        self.proc_table.verticalHeader().setVisible(False)
        self.proc_table.setShowGrid(False)
        self.proc_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.proc_table.setSelectionMode(QAbstractItemView.NoSelection)
        self.proc_table.setFocusPolicy(Qt.NoFocus)
        self.proc_table.setAlternatingRowColors(True)
        self.proc_table.setFixedHeight(206)
        header = self.proc_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setFixedHeight(32)
        self.proc_table.verticalHeader().setDefaultSectionSize(31)
        proc_card.body.addWidget(self.proc_table)
        bottom_row.addWidget(proc_card, 1)

        self.body.addLayout(bottom_row)
        self.body.addStretch(1)

        self._timer = QTimer(self)
        self._timer.setInterval(1500)
        self._timer.timeout.connect(self._tick_update)

    # ------------------------------------------------------------------ helpers
    def _stat_card(self, title: str, _key: str) -> "StatWidget":
        return StatWidget(title, self)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self._timer.start()
        self.refresh()

    def hideEvent(self, event) -> None:  # noqa: N802
        super().hideEvent(event)
        self._timer.stop()

    def _tick_update(self) -> None:
        self._tick += 1
        self._refresh_metrics()
        if self._tick % 2 == 0:
            self._refresh_processes()
        self._refresh_recent()
        if self._tick % 4 == 0:
            self._refresh_drives()

    def refresh(self) -> None:
        self._refresh_metrics()
        self._refresh_processes()
        self._refresh_recent()
        self._refresh_drives()

    # ------------------------------------------------------------------ metrics
    def _refresh_metrics(self) -> None:
        try:
            m = system_info.snapshot()
        except Exception:
            return
        logical = system_info.psutil.cpu_count(logical=True) or 0
        physical = system_info.psutil.cpu_count(logical=False) or logical
        self.card_cpu.update_values(
            f"{m['cpu']:.0f}%", f"{physical} ядер · {logical} потоков" if physical else "загрузка CPU",
            m["cpu"],
        )
        self.card_ram.update_values(
            system_info.format_bytes(m["ram_used"]),
            f"из {system_info.format_bytes(m['ram_total'])} · {m['ram_percent']:.0f}%",
            m["ram_percent"],
        )
        self.card_disk.update_values(
            f"{m['disk_percent']:.0f}%",
            f"свободно {system_info.format_bytes(max(0, m['disk_total'] - m['disk_used']))} из {system_info.format_bytes(m['disk_total'])}",
            m["disk_percent"],
        )
        self.card_uptime.update_values(
            system_info.format_uptime(m["uptime"]), f"{m['processes']} процессов в системе", m["ram_percent"],
            bar_force="barCyan",
        )
        self.card_uptime.bar.setValue(min(100, int(m["uptime"] / 86400 * 100)) if m["uptime"] else 0)

        score, title, level = system_info.health(m)
        self.score_value.setText(str(score))
        self.score_bar.setValue(score)
        self.health_pill.setText(title)
        self.health_pill.set_kind(level)
        hints = {
            "ok": "Система работает стабильно. Загляните в «Оптимизацию», чтобы освободить место, и в «Сортировку», чтобы навести порядок в загрузках.",
            "warn": "Есть заметная нагрузка на ресурсы. Проверьте очистку и список автозагрузки — часто этого достаточно.",
            "bad": "Высокая нагрузка на процессор, память или диск. Начните с очистки и проверьте тяжёлые процессы.",
        }
        self.score_hint.setText(hints.get(level, ""))

    def _refresh_recent(self) -> None:
        from voidtools.ui.widgets import clear_layout
        clear_layout(self.recent_box)
        entries = self.journal.all()[:5]
        if not entries:
            empty = label("Пока нет операций.\nЗапустите сортировку или очистку — результаты появятся здесь.", "muted", wrap=True)
            empty.setAlignment(Qt.AlignCenter)
            empty.setMinimumHeight(150)
            self.recent_box.addWidget(empty)
            return
        kind_meta = {
            "sort": ("SRT", "violet"),
            "clean": ("CLN", "cyan"),
            "undo": ("UND", "amber"),
        }
        for entry in entries:
            glyph_text, accent = kind_meta.get(entry.get("kind", ""), ("LOG", "blue"))
            row_card = SoftCard()
            row = QHBoxLayout(row_card)
            row.setContentsMargins(12, 10, 12, 10)
            row.setSpacing(11)
            glyph = Glyph(glyph_text, accent, size=36, radius=9)
            row.addWidget(glyph)
            column = QVBoxLayout()
            column.setSpacing(2)
            title_text = str(entry.get("title", ""))
            elided = self.fontMetrics().elidedText(title_text, Qt.ElideMiddle, 300)
            title = label(elided, "h3")
            title.setToolTip(title_text)
            title.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            detail = label(str(entry.get("detail", "")), "small")
            detail.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            detail_text = str(entry.get("detail", ""))
            detail.setToolTip(detail_text)
            column.addWidget(title)
            column.addWidget(detail)
            row.addLayout(column, 1)
            time_label = label(system_info.format_time(str(entry.get("ts", ""))), "small")
            row.addWidget(time_label, 0, Qt.AlignTop)
            self.recent_box.addWidget(row_card)

    def _refresh_drives(self) -> None:
        from voidtools.ui.widgets import clear_layout
        clear_layout(self.drives_box)
        try:
            items = system_info.drives()
        except Exception:
            items = []
        if not items:
            self.drives_box.addWidget(label("Диски не найдены", "muted"))
            return
        for drive in items:
            row = QWidget()
            lay = QVBoxLayout(row)
            lay.setContentsMargins(0, 0, 0, 0)
            lay.setSpacing(6)
            top = QHBoxLayout()
            top.setSpacing(10)
            letter = Glyph(f"{drive['letter']}:", "cyan", size=34, radius=9)
            top.addWidget(letter)
            top.addWidget(label(f"Диск {drive['letter']}:", "h3"))
            top.addStretch(1)
            top.addWidget(label(
                f"{drive['percent']:.0f}% · свободно {system_info.format_bytes(drive['free'])} из {system_info.format_bytes(drive['total'])}",
                "small",
            ))
            lay.addLayout(top)
            bar = QProgressBar()
            bar.setObjectName("barThin")
            bar.setRange(0, 100)
            bar.setTextVisible(False)
            bar.setValue(int(drive["percent"]))
            if drive["letter"].upper() == "C":
                lay.addWidget(bar)
            else:
                lay.addWidget(bar)
            self.drives_box.addWidget(row)

    # ---------------------------------------------------------------- processes
    def _refresh_processes(self) -> None:
        try:
            procs = system_info.top_processes(5)
        except Exception:
            procs = []
        self.proc_table.setRowCount(len(procs))
        for row, proc in enumerate(procs):
            name_item = QTableWidgetItem(str(proc["name"]))
            pid_item = QTableWidgetItem(str(proc["pid"]))
            pid_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            ram_item = QTableWidgetItem(system_info.format_bytes(proc["ram"]))
            ram_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.proc_table.setItem(row, 0, name_item)
            self.proc_table.setItem(row, 1, pid_item)
            self.proc_table.setItem(row, 2, ram_item)


class StatWidget(Card):
    def __init__(self, title: str, parent: QWidget | None = None):
        super().__init__(parent, margins=(18, 15, 18, 15), spacing=5)
        self.setMinimumHeight(128)
        self.body.addWidget(label(title.upper(), "statLabel"))
        self.value = label("—", "statValue")
        self.body.addWidget(self.value)
        self.sub = label("", "statSub")
        self.body.addWidget(self.sub)
        self.body.addStretch(1)
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setTextVisible(False)
        style_bar(self.bar, 0)
        self.body.addWidget(self.bar)

    def update_values(self, value: str, sub: str, percent: float, bar_force: str | None = None) -> None:
        self.value.setText(value)
        self.sub.setText(sub)
        style_bar(self.bar, percent, force=bar_force)
