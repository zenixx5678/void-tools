"""Точка входа VOID Tools."""

from __future__ import annotations

import argparse
import os
import sys
import traceback


def _parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="VOID Tools", add_help=True)
    parser.add_argument("--portable", action="store_true", help="хранить данные в папке data рядом с приложением")
    parser.add_argument("--minimized", action="store_true", help="запуститься свёрнутым в трей")
    parser.add_argument("--data-dir", default=None, help="свой каталог для settings/rules/journal")
    parser.add_argument("--version", action="store_true", help="показать версию и выйти")
    args, _unknown = parser.parse_known_args(argv)
    return args


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    args = _parse_args(argv)

    from voidtools import __version__

    if args.version:
        try:
            sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
        except Exception:
            pass
        print(f"VOID Tools {__version__}")
        return 0

    if args.portable:
        os.environ["VOIDTOOLS_PORTABLE"] = "1"
    if args.data_dir:
        os.environ["VOIDTOOLS_DATA_DIR"] = os.path.abspath(args.data_dir)

    from PySide6.QtCore import Qt
    from PySide6.QtGui import QFont, QFontDatabase, QIcon
    from PySide6.QtWidgets import QApplication, QMessageBox, QSystemTrayIcon

    from voidtools.config import Config
    from voidtools.journal import Journal
    from voidtools.paths import data_dir, icon_path
    from voidtools.rules import RulesManager
    from voidtools.ui.main_window import MainWindow
    from voidtools.ui.theme import stylesheet

    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("VOIDTools.VOIDTools.1")
        except Exception:
            pass

    QApplication.setApplicationName("VOID Tools")
    QApplication.setApplicationDisplayName("VOID Tools")
    QApplication.setOrganizationName("VOID Tools")
    QApplication.setApplicationVersion(__version__)

    app = QApplication(sys.argv[:1])
    app.setStyle("Fusion")
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(QIcon(str(icon_path())))

    families = set(QFontDatabase.families())
    family = "Segoe UI Variable Text" if "Segoe UI Variable Text" in families else "Segoe UI"
    app.setFont(QFont(family, 10))
    app.setStyleSheet(stylesheet())

    def _excepthook(exc_type, exc, tb) -> None:  # noqa: ANN001
        text = "".join(traceback.format_exception(exc_type, exc, tb))
        try:
            with open(data_dir() / "error.log", "a", encoding="utf-8") as handle:
                handle.write(text + "\n")
        except Exception:
            pass
        try:
            if sys.__stderr__ is not None:
                sys.__stderr__.write(text)
        except Exception:
            pass
        try:
            QMessageBox.critical(
                None, "VOID Tools — непредвиденная ошибка",
                f"Произошла ошибка:\n{exc}\n\nПодробности сохранены в error.log в папке данных приложения.",
            )
        except Exception:
            pass

    sys.excepthook = _excepthook

    config = Config()
    journal = Journal()
    rules = RulesManager()
    window = MainWindow(config, journal, rules)

    if args.minimized and window.tray is not None:
        window.tray.showMessage(
            "VOID Tools", "Приложение запущено в фоне и готово к работе. Открыть окно можно из значка в трее.",
            QSystemTrayIcon.Information, 4000,
        )
    else:
        window.show()

    return int(app.exec())


if __name__ == "__main__":
    raise SystemExit(main())
