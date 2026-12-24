"""Dev-скрипт: открыть окно VOID Tools, пройтись по страницам и сохранить скриншоты.

Запуск:  python scripts/screenshot.py [--out DIR] [--data DIR] [--demo DIR]
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

parser = argparse.ArgumentParser()
parser.add_argument("--out", default=str(ROOT / "screenshots"))
parser.add_argument("--data", default=str(ROOT / ".tmptest" / "shotdata"))
parser.add_argument("--pages", default="dashboard,care,flow,rules,automation,journal,settings")
parser.add_argument("--demo", default="")
parser.add_argument("--demo-sort", action="store_true")
args = parser.parse_args()

os.environ["VOIDTOOLS_DATA_DIR"] = args.data
out_dir = Path(args.out)
out_dir.mkdir(parents=True, exist_ok=True)
(Path(args.data) / "journal.json").unlink(missing_ok=True)

from PySide6.QtCore import QEventLoop, QTimer  # noqa: E402
from PySide6.QtGui import QFont  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication(sys.argv[:1])
app.setStyle("Fusion")
app.setFont(QFont("Segoe UI", 10))

from voidtools.config import Config  # noqa: E402
from voidtools.journal import Journal  # noqa: E402
from voidtools.rules import RulesManager  # noqa: E402
from voidtools.ui.main_window import MainWindow  # noqa: E402
from voidtools.ui.theme import stylesheet  # noqa: E402

app.setStyleSheet(stylesheet())
config = Config()
config.set("confirm_before_clean", True, save=False)
journal = Journal()
rules = RulesManager()
window = MainWindow(config, journal, rules)
window.resize(1300, 840)
window.show()


def wait(ms: int) -> None:
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


wait(1400)

if args.demo:
    window.go("flow")
    window.flow.path_edit.setText(os.path.abspath(args.demo))
    window.flow.start_preview()
    wait(1200)

pages = [p.strip() for p in args.pages.split(",") if p.strip()]
sorted_once = False
for page in pages:
    if page == "journal" and args.demo_sort and not sorted_once:
        # выполняем настоящую сортировку демо-папки, чтобы в журнале появились записи
        _flow = window.flow
        _flow_mod = sys.modules[type(_flow).__module__]
        _flow_mod.ConfirmDialog.ask = staticmethod(lambda *a, **k: True)
        window.go("flow")
        _flow.path_edit.setText(os.path.abspath(args.demo))
        _flow.start_preview()
        wait(1200)
        _flow.start_sort()
        wait(2200)
        sorted_once = True
    window.go(page)
    if page == "care" and not window.care._scan:
        window.care.start_scan()
        wait(1600)
    wait(900)
    pixmap = window.grab()
    target = out_dir / f"{page}.png"
    pixmap.save(str(target))
    print("saved", target, pixmap.width(), pixmap.height())

window._quitting = True
window.close()
app.quit()
