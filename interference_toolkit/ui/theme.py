"""The shared look: the Cells Interfered Wedge design, for its window and for the side panels.

Follows the QGIS theme. Every colour is written once, in its dark version; LIGHT_MAP gives the light one.
"""
import os
import tempfile

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QGuiApplication, QPalette
from qgis.PyQt.QtWidgets import QDialog, QInputDialog
from qgis.utils import iface

STYLE_DARK = """
QWidget#win { background: #070d1a; color: #e8eef9; }
QLabel { color: #e8eef9; }
QLabel#title { font-size: 20px; font-weight: bold; }
QLabel#tag { color: #8da2c0; }
QPushButton { padding: 7px 14px; border: 1px solid #2c3f63; border-radius: 8px; background: #121f3a; color: #e8eef9; }
QPushButton:hover { border-color: #7cb342; background: #17264a; }
QPushButton:disabled { color: #5a6d8c; border-color: #1d2b47; }
QPushButton#primary { background: #4b7d29; border-color: #7cb342; color: white; font-weight: bold; padding: 8px 22px; }
QPushButton#primary:hover { background: #558b2f; }
QPushButton#primary:disabled { background: #121f3a; border-color: #1d2b47; color: #5a6d8c; }
QPushButton#danger { background: #8a2b2b; border-color: #ff5252; color: white; font-weight: bold; padding: 8px 22px; }
QPushButton#chip { text-align: left; padding: 4px 10px; background: #0e1930; font-size: 11px; }
QPushButton#drawer { text-align: left; padding: 6px 14px; background: #0e1930; border: 1px solid #2c3f63; color: #9fb0cf; }
QPushButton#drawer[fresh="true"] { border-color: #7cb342; color: #e8eef9; font-weight: bold; }
QPushButton#drawer[fresh="true"][pulse="true"] { background: #2d4a1c; border-color: #aed581; color: #e8eef9; }
QToolButton { padding: 7px 10px; border: 1px solid #2c3f63; border-radius: 8px; background: #121f3a; color: #e8eef9; }
QToolButton::menu-indicator { image: none; }
QSpinBox, QComboBox, QLineEdit { border: 1px solid #2c3f63; border-radius: 8px; padding: 5px 8px; background: #0e1930; color: #e8eef9; }
QSpinBox:focus, QComboBox:focus { border-color: #7cb342; }
QSpinBox::up-button, QSpinBox::down-button { width: 18px; border: none; background: transparent; }
QComboBox::drop-down { width: 22px; border: none; background: transparent; }
QComboBox QAbstractItemView { background: #0e1930; color: #e8eef9; selection-background-color: #33691e; border: 1px solid #2c3f63; }
QTabWidget::pane { border: 1px solid #1d2b47; border-radius: 8px; top: -1px; }
QTabBar::tab { padding: 7px 16px; margin-right: 3px; background: #0e1930; color: #8da2c0; border: 1px solid #1d2b47;
               border-bottom: none; border-top-left-radius: 8px; border-top-right-radius: 8px; }
QTabBar::tab:selected { background: #1b3a12; color: #d7f5b0; border-color: #558b2f; }
QTableView, QTextBrowser { background: #0a1426; alternate-background-color: #0e1a31; color: #e8eef9; border: none;
                            gridline-color: transparent; selection-background-color: #33691e; selection-color: white; }
QHeaderView::section { padding: 6px 8px; border: none; border-bottom: 1px solid #2c3f63; background: #0e1930; color: #9fb3d1; }
QHeaderView { background: #0e1930; }
QTableCornerButton::section { background: #0e1930; border: none; }
QSplitter::handle { background: #16233f; height: 5px; }
QSplitter::handle:hover { background: #558b2f; }
QScrollBar:vertical { background: #0a1426; width: 10px; }
QScrollBar::handle:vertical { background: #2c3f63; border-radius: 5px; min-height: 24px; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; width: 0; }
QScrollBar:horizontal { background: #0a1426; height: 10px; }
QScrollBar::handle:horizontal { background: #2c3f63; border-radius: 5px; min-width: 24px; }
QToolTip { background: #121f3a; color: #e8eef9; border: 1px solid #558b2f; }
"""

LIGHT_MAP = {
    "#070d1a": "#f3f6fa", "#e8eef9": "#1b2733", "#8da2c0": "#5d6f86", "#2c3f63": "#c3cfdd", "#121f3a": "#ffffff",
    "#17264a": "#eef4e6", "#0e1930": "#ffffff", "#1d2b47": "#d5dee9", "#5a6d8c": "#9aa8ba", "#8a2b2b": "#d32f2f",
    "#ff5252": "#b71c1c", "#1b3a12": "#dcedc8", "#d7f5b0": "#1b3a0e", "#0a1426": "#fbfcfe", "#0e1a31": "#f1f5fa",
    "#9fb3d1": "#4a5d75", "#16233f": "#d5dee9", "#2d4a1c": "#c5e1a5", "#aed581": "#558b2f", "#9fb0cf": "#4a5d75",
}


def _themed(s, dark):
    if not dark:
        for a, b in LIGHT_MAP.items():
            s = s.replace(a, b)
    return s


def make_style(dark):
    return _themed(STYLE_DARK, dark)


def is_dark_theme():
    try:
        return iface.mainWindow().palette().color(QPalette.ColorRole.Window).lightness() < 128
    except Exception:
        return True


def arrow_style():
    """Create the arrow images and return the style that uses them, or no style when they can't be saved."""
    try:
        return _arrow_style()
    except OSError:                           # the drive is full, or another account on this computer made the files
        return ""


def _arrow_style():
    folder = tempfile.gettempdir()
    down = os.path.join(folder, "interference_toolkit_arrow.svg")
    up = os.path.join(folder, "interference_toolkit_arrow_up.svg")
    for file_path, shape in ((down, "M2 2 L6 6 L10 2"), (up, "M2 6 L6 2 L10 6")):
        with open(file_path, "w", encoding="utf-8") as f:
            f.write('<svg xmlns="http://www.w3.org/2000/svg" width="12" height="8"><path d="' + shape
                    + '" fill="none" stroke="#808080" stroke-width="2" stroke-linecap="round" '
                      'stroke-linejoin="round"/></svg>')
    tick = os.path.join(folder, "interference_toolkit_tick.svg")
    with open(tick, "w", encoding="utf-8") as f:
        f.write('<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14"><path d="M3 7.5 L6 10.5 L11 4" fill="none" '
                'stroke="#ffffff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>')
    d, u = down.replace(os.sep, "/"), up.replace(os.sep, "/")
    return ('QCheckBox::indicator:checked, QMenu#ticks::indicator:checked { image: url("' + tick.replace(os.sep, "/") + '"); } '
            'QComboBox::down-arrow, QDateEdit::down-arrow { image: url("' + d + '"); width: 12px; height: 8px; } '
            'QSpinBox::up-arrow { image: url("' + u + '"); width: 10px; height: 6px; } '
            'QSpinBox::down-arrow { image: url("' + d + '"); width: 10px; height: 6px; }')


# ---- side panels -----------------------------------------------------------
# QToolButton is only styled inside a row of Buttons (widgets.py): a general rule would hide the fold arrows of the group boxes.
PANEL_DARK = """
QWidget#win { background: #070d1a; color: #e8eef9; }
QWidget#header { background: #0e1930; border: 1px solid #2c3f63; border-radius: 8px; }
QScrollArea#pages { background: transparent; border: none; }
QWidget#card { background: #0e1930; border: 1px solid #558b2f; border-radius: 8px; }
QFrame#stop { background: #121f3a; border: 1px solid #2c3f63; border-radius: 8px; }
QPushButton#close { padding: 0; border: none; background: transparent; color: #8da2c0; font-size: 16px; }
QLabel { color: #e8eef9; background: transparent; }
QLabel#title { font-size: 16px; font-weight: bold; }
QLabel#tag { color: #8da2c0; }
QLabel#count { color: #aed581; font-size: 20px; font-weight: bold; }
QPushButton { padding: 6px 10px; border: 1px solid #2c3f63; border-radius: 8px; background: #121f3a; color: #e8eef9; }
QPushButton:hover { border-color: #7cb342; background: #17264a; }
QPushButton:checked { background: #1b3a12; color: #d7f5b0; border-color: #558b2f; }
QPushButton:disabled { color: #5a6d8c; border-color: #1d2b47; }
QPushButton#primary { background: #4b7d29; border-color: #7cb342; color: white; font-weight: bold; }
QPushButton#primary:hover { background: #558b2f; }
QPushButton#primary:disabled { background: #121f3a; border-color: #1d2b47; color: #5a6d8c; }
QPushButton#primary:checked { background: #33691e; border-color: #7cb342; color: white; }
QPushButton#nav { padding: 6px 4px; background: #0e1930; color: #8da2c0; }
QPushButton#nav:hover { border-color: #7cb342; }
QPushButton#next { padding: 3px 4px; border: none; background: transparent; color: #aed581; text-align: left; }
QPushButton#help { padding: 2px 10px; }
QPushButton#next:hover { background: transparent; text-decoration: underline; }
QPushButton#nav:checked { background: #1b3a12; color: #d7f5b0; border-color: #558b2f; }
QWidget#buttons QToolButton { padding: 5px 9px; border: 1px solid #2c3f63; border-radius: 8px; background: #121f3a; color: #e8eef9; }
QWidget#buttons QToolButton:hover { border-color: #7cb342; background: #17264a; }
QWidget#buttons QToolButton[popupMode="2"] { padding-right: 18px; }
QWidget#buttons QToolButton::menu-indicator { subcontrol-origin: padding; subcontrol-position: center right; right: 5px; }
QSpinBox, QDateEdit, QComboBox, QLineEdit, QPlainTextEdit { border: 1px solid #2c3f63; border-radius: 8px;
    padding: 4px 7px; background: #0e1930; color: #e8eef9; selection-background-color: #4b7d29; selection-color: white; }
QSpinBox:focus, QDateEdit:focus, QComboBox:focus, QLineEdit:focus, QPlainTextEdit:focus { border-color: #7cb342; }
QSpinBox::up-button, QSpinBox::down-button { width: 18px; border: none; background: transparent; }
QComboBox { combobox-popup: 0; }
QComboBox::drop-down, QDateEdit::drop-down { subcontrol-origin: padding; subcontrol-position: center right;
    width: 22px; border: none; background: transparent; }
QComboBox QAbstractItemView { background: #0e1930; color: #e8eef9; selection-background-color: #4b7d29;
    selection-color: white; border: 1px solid #2c3f63; }
QCheckBox { color: #e8eef9; background: transparent; spacing: 7px; }
QCheckBox::indicator { width: 14px; height: 14px; border: 1px solid #5a6d8c; border-radius: 4px; background: #0e1930; }
QCheckBox::indicator:hover { border-color: #7cb342; }
QCheckBox::indicator:checked { background: #558b2f; border-color: #558b2f; }
QMenu#ticks { background: #0e1930; border: 1px solid #2c3f63; padding: 4px; }
QMenu#ticks::item { color: #e8eef9; background: transparent; padding: 5px 18px 5px 30px; }
QMenu#ticks::item:selected { background: #17264a; }
QMenu#ticks::item:checked { text-decoration: none; }
QMenu#ticks::separator { height: 1px; background: #2c3f63; margin: 4px 6px; }
QMenu#ticks::indicator { width: 14px; height: 14px; left: 8px; border: 1px solid #5a6d8c; border-radius: 4px; background: #0e1930; }
QMenu#ticks::indicator:checked { background: #558b2f; border-color: #558b2f; }
QgsCollapsibleGroupBox, QGroupBox { color: #8da2c0; background: transparent; }
QTabWidget::pane { border: 1px solid #2c3f63; border-radius: 8px; top: -1px; }
QTabBar { background: transparent; }
QTabBar::tab { padding: 6px 10px; margin-right: 3px; background: #0e1930; color: #8da2c0; border: 1px solid #2c3f63;
    border-bottom: none; border-top-left-radius: 8px; border-top-right-radius: 8px; }
QTabBar::tab:selected { background: #1b3a12; color: #d7f5b0; border-color: #558b2f; }
QTableWidget, QTreeWidget { background: #0a1426; alternate-background-color: #0e1a31; color: #e8eef9;
    border: 1px solid #2c3f63; border-radius: 8px; gridline-color: transparent;
    selection-background-color: #4b7d29; selection-color: white; }
QTreeWidget::item { padding: 2px 0; }
QTableWidget::item:selected, QTreeWidget::item:selected { background: #4b7d29; color: white; }
QHeaderView { background: #0e1930; }
QHeaderView::section { padding: 5px 7px; border: none; border-bottom: 1px solid #2c3f63; background: #0e1930; color: #9fb3d1; }
QCalendarWidget QWidget { background: #0e1930; color: #e8eef9; alternate-background-color: #0e1a31; }
QCalendarWidget QToolButton { padding: 3px 8px; border: none; border-radius: 6px; background: transparent; color: #e8eef9; }
QCalendarWidget QToolButton:hover { background: #1b3a12; color: #d7f5b0; }
QCalendarWidget QToolButton::menu-indicator { image: none; }
QCalendarWidget QSpinBox { padding: 1px 4px; }
QCalendarWidget QAbstractItemView:enabled { border: none; color: #e8eef9; selection-background-color: #4b7d29; selection-color: white; }
QCalendarWidget QAbstractItemView:disabled { color: #5a6d8c; }
QProgressBar { border: 1px solid #2c3f63; border-radius: 6px; background: #0e1930; color: #e8eef9; text-align: center; }
QProgressBar::chunk { background: #2196f3; border-radius: 5px; }
QTextBrowser { background: #0a1426; color: #e8eef9; border: 1px solid #2c3f63; border-radius: 8px; padding: 2px 6px;
    selection-background-color: #4b7d29; selection-color: white; }
QScrollBar:vertical { background: #0a1426; width: 10px; }
QScrollBar::handle:vertical { background: #2c3f63; border-radius: 5px; min-height: 24px; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; width: 0; }
QScrollBar:horizontal { background: #0a1426; height: 10px; }
QScrollBar::handle:horizontal { background: #2c3f63; border-radius: 5px; min-width: 24px; }
QSlider { background: transparent; min-height: 24px; }
QSlider::groove:horizontal { height: 5px; border-radius: 2px; background: #2c3f63; }
QSlider::sub-page:horizontal { height: 5px; border-radius: 2px; background: #558b2f; }
QSlider::handle:horizontal { width: 16px; height: 16px; margin: -6px 0; border-radius: 8px; background: #7cb342; }
QSlider::handle:horizontal:hover { background: #aed581; }
"""


def panel_style(dark):
    return _themed(PANEL_DARK, dark) + arrow_style()


def room_of(window):
    """The free part of the screen that this window is on. Qt before 5.14 has no screen() for that."""
    handle = window.window().windowHandle() if window is not None else None
    return (handle.screen() if handle is not None else QGuiApplication.primaryScreen()).availableGeometry()


def dress(window):
    """Give a dialog the look of the panel. Windows that belong to it get the style of its buttons too, so dress those as well."""
    window.setObjectName("win")
    window.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
    window.setStyleSheet(panel_style(is_dark_theme()))
    return window


def choose(parent, title, question, names, at=0):
    """Let someone pick one of these names, like QInputDialog.getItem(). '' when it was closed."""
    box = dress(QInputDialog(parent))
    box.setWindowTitle(title)
    box.setLabelText(question)
    box.setComboBoxItems(names)
    box.setComboBoxEditable(False)
    if names:
        box.setTextValue(names[at])
    done = box.exec() == QDialog.DialogCode.Accepted
    text = box.textValue()
    box.deleteLater()
    return text if done else ""


def flags(*parts):
    """Qt flags of any kind as one number. Qt 6 can't add flags of two kinds, and int() does not work on them."""
    total = 0
    for part in parts:
        total |= int(getattr(part, "value", part))
    return total
