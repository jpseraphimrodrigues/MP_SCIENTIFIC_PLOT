"""Colours of the application, in one place. The scientific figure never reads them."""

import tempfile
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

MODES = {"light": "Claro", "dark": "Escuro", "system": "Do sistema"}
TOKENS = {
    "light": {
        "window": "#E9EAEC",
        "panel": "#F5F5F6",
        "field": "#FFFFFF",
        "toolbar": "#E2E4E7",
        "divider": "#C9CDD2",
        "text": "#24282D",
        "muted": "#4E555E",
        "accent": "#486A83",
        "selection": "#DCE5ED",
        "error": "#9B2730",
        "stage": "#D5D8DC",  # around the figure
    },
    "dark": {
        "window": "#202124",
        "panel": "#292B2F",
        "field": "#202124",
        "toolbar": "#25272A",
        "divider": "#3C4046",
        "text": "#E0E3E7",
        "muted": "#AAB1BA",
        "accent": "#7896AD",
        "selection": "#344957",
        "error": "#F19A9F",
        "stage": "#17181A",
    },
}
current = "light"  # the theme being shown: "light" or "dark"

STYLE = """
QToolBar {{ background: {toolbar}; border: 0; border-bottom: 1px solid {divider};
            spacing: 1px; padding: 2px 4px; }}
QToolBar::separator {{ background: {divider}; width: 1px; margin: 4px 5px; }}
QToolButton {{ background: transparent; border: 1px solid transparent; border-radius: 2px;
              padding: 3px; }}
QToolButton:hover {{ border-color: {divider}; background: {panel}; }}
QToolButton:pressed {{ background: {selection}; }}
QToolButton:checked {{ background: {selection}; border-color: {accent}; }}
QToolButton:focus {{ border: 2px solid {accent}; padding: 2px; }}
QMenuBar {{ background: {toolbar}; }}
QSplitter::handle {{ background: {divider}; }}
QLabel#hint {{ color: {muted}; }}
QLabel#step {{ color: {text}; font-weight: 600; border-bottom: 2px solid {accent}; }}
QLabel#problem {{ color: {error}; }}
QLabel#notice {{ background: {selection}; border-left: 3px solid {accent}; padding: 6px 8px; }}
QPushButton#card {{ background: {field}; border: 1px solid {divider}; border-radius: 2px;
                   padding: 8px 10px; text-align: left; }}
QPushButton#card:checked {{ background: {selection}; border-color: {accent};
                           border-left: 3px solid {accent}; }}
QPushButton#card:focus {{ border: 2px solid {accent}; }}
QWidget#stage {{ background: {stage}; }}
QTabWidget::pane {{ border: 0; border-top: 1px solid {divider}; }}
QTabBar::tab {{ background: transparent; color: {muted}; border: 0;
               border-bottom: 2px solid transparent; padding: 4px 10px; }}
QTabBar::tab:selected {{ color: {text}; border-bottom-color: {accent}; font-weight: 600; }}
QTabBar::tab:hover {{ color: {text}; }}
QListWidget, QTableView, QPlainTextEdit {{ background: {field}; border: 1px solid {divider}; }}
QListWidget:focus, QTableView:focus, QPlainTextEdit:focus {{ border: 2px solid {accent}; }}
QListWidget::item {{ padding: 2px 4px; }}
QListWidget::item:selected {{ background: {selection}; color: {text};
                             border-left: 3px solid {accent}; }}
QStatusBar {{ background: {toolbar}; border-top: 1px solid {divider}; }}
QStatusBar QLabel {{ color: {muted}; padding: 0 8px; }}
QToolTip {{ background: {field}; color: {text}; border: 1px solid {divider}; padding: 3px; }}
QScrollArea {{ border: 0; }}
QToolButton#section {{ background: {toolbar}; border: 0; border-bottom: 1px solid {divider};
                      border-radius: 0; font-weight: 600; text-align: left; padding: 3px 4px; }}
QDockWidget::title {{ background: {toolbar}; padding: 4px 8px;
                     border-bottom: 1px solid {divider}; }}
QDockWidget {{ font-weight: 600; }}
QDockWidget > QWidget {{ font-weight: normal; }}
QMainWindow::separator {{ background: {divider}; width: 1px; height: 1px; }}
QCheckBox::indicator, QListWidget::indicator {{ width: 12px; height: 12px;
    border: 1px solid {muted}; background: {field}; }}
QCheckBox::indicator:checked, QListWidget::indicator:checked {{ background: {accent};
    border: 1px solid {accent}; image: url({check}); }}
QCheckBox::indicator:focus {{ border: 2px solid {accent}; }}
"""


def _check_mark(stroke: str) -> str:
    """The style sheet only takes images from files."""
    folder = Path(tempfile.gettempdir())
    path = folder / f"splot-check-{stroke.lstrip('#')}.svg"
    if not path.exists():
        path.write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 12 12">'
            f'<path d="M2 6l3 3 5-6" fill="none" stroke="{stroke}" stroke-width="2"/></svg>',
            encoding="utf-8",
        )
    return path.as_posix()


def resolve(mode: str) -> str:
    if mode != "system":
        return mode
    scheme = QApplication.styleHints().colorScheme()
    return "dark" if scheme == Qt.ColorScheme.Dark else "light"


def color(name: str) -> str:
    return TOKENS[current][name]


def apply(app: QApplication, mode: str) -> None:
    global current
    current = resolve(mode)
    tokens = TOKENS[current]
    app.setStyle("Fusion")  # the same drawing on Windows and Linux, and it follows the palette
    palette = QPalette()
    role = QPalette.ColorRole
    for roles, name in (
        ((role.Window,), "panel"),  # panels; "window" is what shows between them
        ((role.Base,), "field"),
        ((role.AlternateBase, role.Button), "panel"),
        ((role.Mid, role.Midlight, role.Dark), "divider"),
        ((role.Text, role.WindowText, role.ButtonText, role.ToolTipText), "text"),
        ((role.HighlightedText,), "text"),
        ((role.Highlight,), "selection"),
        ((role.Link, role.Accent), "accent"),
        ((role.PlaceholderText,), "muted"),
        ((role.ToolTipBase,), "field"),
    ):
        for item in roles:
            palette.setColor(item, QColor(tokens[name]))
    disabled = QPalette.ColorGroup.Disabled
    for item in (role.Text, role.WindowText, role.ButtonText):
        faded = QColor(tokens["muted"])
        faded.setAlpha(140)
        palette.setColor(disabled, item, faded)
    app.setPalette(palette)
    app.setStyleSheet(STYLE.format(**tokens, check=_check_mark(tokens["field"])))
