"""Тема VOID: палитра и глобальная таблица стилей."""

from __future__ import annotations

from voidtools.paths import asset

COLORS = {
    "bg": "#07070E",
    "sidebar": "#0A0A13",
    "card": "#10101C",
    "card_border": "#1C1C30",
    "text": "#ECECF5",
    "muted": "#8A8AA8",
    "violet": "#8B5CF6",
    "cyan": "#22D3EE",
    "blue": "#3B82F6",
    "amber": "#F59E0B",
    "rose": "#FB7185",
    "green": "#34D399",
}

_QSS = r"""
* {
    font-family: "Segoe UI Variable Text", "Segoe UI", sans-serif;
    font-size: 10pt;
    color: #E4E4F0;
    outline: none;
}
QWidget#root { background-color: #07070E; }
QWidget#sidebar { background-color: #0A0A13; border-right: 1px solid #141426; }
QWidget#titleBar { background-color: #07070E; }
QWidget#pageBody { background-color: transparent; }
QScrollArea { background: transparent; border: none; }
QWidget#scrollBody { background: transparent; }

/* ---------- typography ---------- */
QLabel { background: transparent; }
QLabel#appName { font-family: "Bahnschrift", "Segoe UI Variable Display", "Segoe UI"; font-size: 16pt; font-weight: 700; letter-spacing: 4px; color: #FFFFFF; }
QLabel#appTag { font-size: 7.5pt; font-weight: 600; letter-spacing: 2.5px; color: #6C6C8E; }
QLabel#titleCaption { font-size: 8.5pt; color: #6A6A88; letter-spacing: 0.5px; }
QLabel#h1 { font-family: "Segoe UI Variable Display", "Segoe UI"; font-size: 24pt; font-weight: 700; color: #FFFFFF; }
QLabel#h2 { font-size: 13pt; font-weight: 600; color: #FFFFFF; }
QLabel#h3 { font-size: 10.5pt; font-weight: 600; color: #F2F2FB; }
QLabel#muted { color: #8A8AA8; font-size: 9.5pt; }
QLabel#small { color: #7C7C9C; font-size: 8.5pt; }
QLabel#statLabel { color: #8585A6; font-size: 8pt; font-weight: 700; letter-spacing: 1.2px; }
QLabel#statValue { font-family: "Segoe UI Variable Display", "Segoe UI"; font-size: 23pt; font-weight: 700; color: #FFFFFF; }
QLabel#statSub { color: #8A8AA8; font-size: 9pt; }
QLabel#heroValue { font-family: "Segoe UI Variable Display", "Segoe UI"; font-size: 34pt; font-weight: 700; color: #FFFFFF; }
QLabel#mono { font-family: "Cascadia Mono", "Consolas", monospace; font-size: 9pt; color: #B9B9D6; }

/* ---------- containers ---------- */
QFrame#card { background-color: #10101C; border: 1px solid #1C1C30; border-radius: 16px; }
QFrame#cardAccent {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #14112A, stop:0.55 #100F1E, stop:1 #0C1420);
    border: 1px solid #2A2352; border-radius: 16px;
}
QFrame#softCard { background-color: #0C0C17; border: 1px solid #19192C; border-radius: 12px; }
QFrame#softCardHover { background-color: #12121F; border: 1px solid #26263F; border-radius: 12px; }
QFrame#banner { background-color: #0D1524; border: 1px solid #1B3150; border-radius: 12px; }
QFrame#vline { background-color: #1A1A2C; max-width: 1px; min-width: 1px; border: none; }
QFrame#hline { background-color: #19192C; max-height: 1px; min-height: 1px; border: none; }

/* ---------- sidebar nav ---------- */
QPushButton#navBtn {
    text-align: left; padding: 11px 14px; border: none; border-radius: 10px;
    background: transparent; color: #9696B6; font-size: 10.5pt; font-weight: 500;
}
QPushButton#navBtn:hover { background-color: #10101E; color: #E4E4F0; }
QPushButton#navBtn:checked { background-color: #17162E; color: #FFFFFF; font-weight: 600; }
QFrame#navBar { background-color: #8B5CF6; border-radius: 2px; max-width: 3px; min-width: 3px; }
QFrame#navBarOff { background-color: transparent; max-width: 3px; min-width: 3px; }
QFrame#sidebarCard { background-color: #0E0E1B; border: 1px solid #1A1A2E; border-radius: 12px; }

/* ---------- buttons ---------- */
QPushButton { font-size: 10pt; }
QPushButton#primary {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #7C3AED, stop:1 #2563EB);
    color: #FFFFFF; border: none; border-radius: 10px; padding: 10px 20px; font-weight: 600;
}
QPushButton#primary:hover {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #8B4CF7, stop:1 #3B7BF6);
}
QPushButton#primary:pressed { background-color: #5B2AC2; }
QPushButton#primary:disabled { background-color: #181828; color: #56567A; }
QPushButton#ghost {
    background-color: #121222; color: #C9C9E4; border: 1px solid #23233C; border-radius: 10px; padding: 9px 16px; font-weight: 500;
}
QPushButton#ghost:hover { background-color: #191933; border-color: #35355C; color: #FFFFFF; }
QPushButton#ghost:pressed { background-color: #101020; }
QPushButton#ghost:disabled { color: #4E4E6C; border-color: #191929; background-color: #0D0D18; }
QPushButton#danger {
    background-color: #3A1522; color: #FF8FA3; border: 1px solid #5E2436; border-radius: 10px; padding: 10px 20px; font-weight: 600;
}
QPushButton#danger:hover { background-color: #4A1B2B; color: #FFB3C1; }
QPushButton#linkBtn { background: transparent; border: none; color: #9B8CFF; padding: 2px 0; font-weight: 600; text-align: left; }
QPushButton#linkBtn:hover { color: #C4BBFF; }
QPushButton#linkBtn:disabled { color: #4C4C6C; }
QPushButton#windowBtn { background: transparent; border: none; border-radius: 8px; color: #9A9AB8; font-size: 11pt; padding: 0; }
QPushButton#windowBtn:hover { background-color: #18182B; color: #FFFFFF; }
QPushButton#windowBtnClose { background: transparent; border: none; border-radius: 8px; color: #9A9AB8; font-size: 11pt; padding: 0; }
QPushButton#windowBtnClose:hover { background-color: #C42B3C; color: #FFFFFF; }
QPushButton#rowBtn { background-color: #121222; border: 1px solid #23233C; border-radius: 8px; padding: 5px 12px; color: #C9C9E4; font-size: 9pt; }
QPushButton#rowBtn:hover { background-color: #1C1C36; border-color: #3A3A64; color: #FFFFFF; }

/* ---------- badges & glyphs ---------- */
QLabel#pill { border-radius: 10px; padding: 3px 10px; font-size: 8.5pt; font-weight: 600; }
QLabel#pillOk { background-color: #0E2A22; color: #5EEAD4; border: 1px solid #174A3B; border-radius: 10px; padding: 3px 10px; font-size: 8.5pt; font-weight: 600; }
QLabel#pillWarn { background-color: #2B2110; color: #FCD34D; border: 1px solid #4D3A14; border-radius: 10px; padding: 3px 10px; font-size: 8.5pt; font-weight: 600; }
QLabel#pillBad { background-color: #2E131C; color: #FDA4AF; border: 1px solid #52202F; border-radius: 10px; padding: 3px 10px; font-size: 8.5pt; font-weight: 600; }
QLabel#pillAccent { background-color: #1A1740; color: #C4B5FD; border: 1px solid #312B6B; border-radius: 10px; padding: 3px 10px; font-size: 8.5pt; font-weight: 600; }
QLabel#pillMuted { background-color: #141422; color: #8A8AA8; border: 1px solid #1F1F35; border-radius: 10px; padding: 3px 10px; font-size: 8.5pt; font-weight: 600; }
QLabel#glyphViolet { background-color: #1D1740; color: #B9A5FF; border: 1px solid #33297A; border-radius: 11px; font-size: 8pt; font-weight: 700; letter-spacing: 0.5px; }
QLabel#glyphCyan { background-color: #0D2833; color: #67E8F9; border: 1px solid #164756; border-radius: 11px; font-size: 8pt; font-weight: 700; letter-spacing: 0.5px; }
QLabel#glyphAmber { background-color: #2B2110; color: #FCD34D; border: 1px solid #4D3A14; border-radius: 11px; font-size: 8pt; font-weight: 700; letter-spacing: 0.5px; }
QLabel#glyphBlue { background-color: #101F3D; color: #93C5FD; border: 1px solid #1C3765; border-radius: 11px; font-size: 8pt; font-weight: 700; letter-spacing: 0.5px; }
QLabel#glyphRose { background-color: #2E131C; color: #FDA4AF; border: 1px solid #52202F; border-radius: 11px; font-size: 8pt; font-weight: 700; letter-spacing: 0.5px; }
QLabel#bigGlyphViolet { background-color: #1B1640; color: #C4B5FD; border: 1px solid #352C7C; border-radius: 14px; font-size: 12pt; font-weight: 700; }

/* ---------- progress ---------- */
QProgressBar { background-color: #1A1A2C; border: none; border-radius: 4px; min-height: 8px; max-height: 8px; text-align: center; color: transparent; }
QProgressBar#barViolet::chunk { border-radius: 4px; background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #8B5CF6, stop:1 #22D3EE); }
QProgressBar#barAmber::chunk { border-radius: 4px; background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #F59E0B, stop:1 #FBBF24); }
QProgressBar#barRose::chunk { border-radius: 4px; background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #E11D48, stop:1 #FB7185); }
QProgressBar#barCyan::chunk { border-radius: 4px; background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0EA5E9, stop:1 #22D3EE); }
QProgressBar#barThin { max-height: 5px; min-height: 5px; border-radius: 3px; background-color: #161628; }
QProgressBar#barThin::chunk { border-radius: 3px; background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #8B5CF6, stop:1 #22D3EE); }

/* ---------- inputs ---------- */
QLineEdit, QComboBox, QSpinBox, QPlainTextEdit {
    background-color: #0B0B16; border: 1px solid #22223A; border-radius: 9px; padding: 8px 11px; color: #ECECF5;
    selection-background-color: #6D3FE0; selection-color: #FFFFFF;
}
QLineEdit:hover, QComboBox:hover, QSpinBox:hover, QPlainTextEdit:hover { border-color: #2E2E4E; }
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QPlainTextEdit:focus { border: 1px solid #6D4AE0; }
QLineEdit:disabled, QSpinBox:disabled { color: #5C5C7C; }
QComboBox::drop-down { border: none; width: 26px; }
QComboBox::down-arrow { image: url(__CHEVRON__); width: 12px; height: 12px; margin-right: 10px; }
QComboBox QAbstractItemView { background-color: #121220; border: 1px solid #262642; border-radius: 8px; padding: 4px; selection-background-color: #241F4D; selection-color: #FFFFFF; outline: 0; }
QSpinBox::up-button, QSpinBox::down-button { width: 0; height: 0; border: none; }

QCheckBox { spacing: 9px; color: #D9D9EA; background: transparent; }
QCheckBox::indicator { width: 18px; height: 18px; border-radius: 5px; border: 1px solid #34344F; background-color: #0C0C18; }
QCheckBox::indicator:hover { border-color: #5B4BC4; }
QCheckBox::indicator:checked { background-color: #7C3AED; border-color: #8B5CF6; image: url(__CHECK__); }
QCheckBox:disabled { color: #575778; }
QCheckBox::indicator:disabled { border-color: #1C1C2E; background-color: #0E0E1A; }

/* ---------- tables ---------- */
QTableWidget { background-color: transparent; border: none; gridline-color: transparent; outline: 0; selection-background-color: #191733; selection-color: #FFFFFF; alternate-background-color: #0D0D19; }
QTableWidget::item { padding: 7px 10px; border: none; border-bottom: 1px solid #16162A; color: #D6D6E8; }
QTableWidget::item:selected { background-color: #191733; color: #FFFFFF; }
QHeaderView { background-color: transparent; border: none; }
QHeaderView::section { background-color: #0D0D19; color: #7F7F9F; border: none; padding: 9px 10px; font-size: 8pt; font-weight: 700; letter-spacing: 0.8px; }
QTableCornerButton::section { background-color: #0D0D19; border: none; }

/* ---------- scrollbars ---------- */
QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background-color: #252540; border-radius: 3px; min-height: 32px; }
QScrollBar::handle:vertical:hover { background-color: #3A3A62; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; background: transparent; border: none; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 2px; }
QScrollBar::handle:horizontal { background-color: #252540; border-radius: 3px; min-width: 32px; }
QScrollBar::handle:horizontal:hover { background-color: #3A3A62; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; background: transparent; border: none; }
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal { background: transparent; }

/* ---------- misc ---------- */
QToolTip { background-color: #171728; color: #ECECF5; border: 1px solid #2A2A45; padding: 6px 8px; border-radius: 6px; }
QDialog { background-color: #10101C; }
QMenu { background-color: #121220; border: 1px solid #262642; border-radius: 8px; padding: 6px; }
QMenu::item { padding: 7px 22px 7px 14px; border-radius: 6px; color: #D9D9EA; }
QMenu::item:selected { background-color: #211C48; color: #FFFFFF; }
QMenu::separator { height: 1px; background: #22223A; margin: 5px 8px; }
QSplitter::handle { background: transparent; }
QSizeGrip { width: 14px; height: 14px; background: transparent; image: none; }
QWidget#toast { background-color: #1A1A30; border: 1px solid #33335A; border-radius: 12px; }
QWidget#toastOk { background-color: #0F2A24; border: 1px solid #1E5446; border-radius: 12px; }
QWidget#toastWarn { background-color: #2B2110; border: 1px solid #5A4318; border-radius: 12px; }
QWidget#toastBad { background-color: #32141E; border: 1px solid #642636; border-radius: 12px; }
QLabel#toastText { color: #F1F1FA; font-size: 10pt; font-weight: 500; }
"""


def stylesheet() -> str:
    return _QSS.replace("__CHECK__", asset("check.png").as_posix()).replace("__CHEVRON__", asset("chevron.png").as_posix())
