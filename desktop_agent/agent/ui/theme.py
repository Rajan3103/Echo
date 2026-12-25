"""Colours and widget styles, taken from the web app (tailwind.config.ts and globals.css)."""
from PySide6.QtGui import QColor

BLUE = "#38bdf8"  # echo-blue
DARK = "#0B101E"  # echo-dark
DARKER = "#060913"  # echo-darker
TEXT = "#f8fafc"
MUTED = "#94a3b8"
RED = "#f87171"
PURPLE = "#c084fc"
AMBER = "#fbbf24"

STATE_COLORS = {"idle": BLUE, "listening": "#7dd3fc", "thinking": PURPLE, "speaking": BLUE, "error": RED}
TRANSCRIPT_COLORS = {"you": BLUE, "echo": TEXT, "action": MUTED, "notice": AMBER, "reminder": AMBER}

STYLE = f"""
* {{ font-family: "Inter", "Segoe UI"; font-size: 13px; color: {TEXT}; }}
QToolTip {{ background: {DARK}; color: {TEXT}; border: 1px solid #334155; padding: 4px; }}
QDialog, QMessageBox {{ background: {DARK}; }}
QLabel#title {{ color: {BLUE}; font-weight: 600; letter-spacing: 4px; font-size: 12px; }}
QLabel#badge {{ color: {AMBER}; border: 1px solid {AMBER}; border-radius: 6px; padding: 1px 6px; font-size: 10px; }}
QLabel#state {{ font-size: 15px; font-weight: 600; }}
QLabel#current, QLabel#hint {{ color: {MUTED}; font-size: 12px; }}
QPlainTextEdit, QListWidget {{ background: rgba(255,255,255,10); border: 1px solid rgba(255,255,255,20); border-radius: 12px;
    padding: 6px; selection-background-color: rgba(56,189,248,90); }}
QLineEdit, QComboBox, QDoubleSpinBox {{ background: #131a2c; border: 1px solid #293349; border-radius: 8px;
    padding: 6px 8px; selection-background-color: #1d6f94; }}
QLineEdit:focus, QComboBox:focus, QDoubleSpinBox:focus {{ border-color: {BLUE}; }}
QLineEdit:disabled, QComboBox:disabled, QDoubleSpinBox:disabled {{ color: #64748b; }}
QComboBox::drop-down {{ border: none; width: 26px; }}
QComboBox QAbstractItemView {{ background: #131a2c; border: 1px solid #293349; selection-background-color: #1d4e68; }}
QPushButton {{ background: rgba(255,255,255,13); border: 1px solid rgba(255,255,255,26); border-radius: 10px;
    padding: 7px 12px; }}
QPushButton:hover {{ border-color: {BLUE}; background: rgba(56,189,248,30); }}
QPushButton:focus {{ border-color: {BLUE}; }}
QPushButton:checked {{ color: {RED}; border-color: {RED}; }}
QPushButton:disabled {{ color: #64748b; border-color: rgba(255,255,255,13); }}
QPushButton#primary {{ background: {BLUE}; color: {DARKER}; font-weight: 600; border-color: {BLUE}; }}
QPushButton#primary:hover {{ background: #7dd3fc; }}
QPushButton#primary:disabled {{ background: #1d4e68; color: {MUTED}; border-color: #1d4e68; }}
QPushButton#icon {{ font-family: "Segoe Fluent Icons", "Segoe MDL2 Assets"; background: transparent; border: none;
    padding: 5px; color: {MUTED}; }}
QPushButton#icon:hover, QPushButton#icon:focus {{ color: {BLUE}; background: rgba(56,189,248,30); }}
QFrame#confirm {{ background: rgba(251,191,36,20); border: 1px solid {AMBER}; border-radius: 12px; }}
QFrame#confirm QLabel#confirmTitle {{ color: {AMBER}; font-weight: 600; }}
QProgressBar {{ background: #131a2c; border: 1px solid #293349; border-radius: 6px; max-height: 10px; }}
QProgressBar::chunk {{ background: {BLUE}; border-radius: 5px; }}
QTabWidget::pane {{ border: 1px solid #1e293b; border-radius: 10px; }}
QTabBar::tab {{ padding: 8px 14px; color: {MUTED}; border-bottom: 2px solid transparent; }}
QTabBar::tab:selected {{ color: {BLUE}; border-bottom-color: {BLUE}; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: none; }}
QScrollBar:vertical {{ background: transparent; width: 8px; }}
QScrollBar::handle:vertical {{ background: #334155; border-radius: 4px; min-height: 24px; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QMenu {{ background: {DARK}; border: 1px solid #293349; padding: 4px; }}
QMenu::item {{ padding: 6px 20px; border-radius: 6px; }}
QMenu::item:selected {{ background: #1d4e68; }}
QMenu::item:disabled {{ color: #64748b; }}
"""


def color(name: str, opacity: float = 1) -> QColor:
    result = QColor(name)
    result.setAlphaF(max(0.0, min(1.0, opacity)))
    return result
