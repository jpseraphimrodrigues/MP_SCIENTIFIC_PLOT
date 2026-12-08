import os
import shutil
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

FIXTURES = Path(__file__).parent / "fixtures"


def pytest_runtest_logreport(report):
    """In GitHub Actions, show each failure as an annotation: readable without opening the log."""
    if report.failed and os.environ.get("GITHUB_ACTIONS"):
        message = str(report.longrepr)[-900:].replace("%", "%25").replace("\r", "")
        print(f"\n::error title={report.nodeid}::{message.replace(chr(10), '%0A')}")


@pytest.fixture
def csv_path(tmp_path):
    path = tmp_path / "r01.csv"
    shutil.copy(FIXTURES / "r01_sintetico.csv", path)
    return path


@pytest.fixture
def window(qtbot, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    from scientific_plot_studio.ui.main_window import MainWindow

    # any unexpected modal box would hang the test run
    monkeypatch.setattr(QMessageBox, "warning", lambda *a: QMessageBox.StandardButton.Discard)
    win = MainWindow()
    qtbot.addWidget(win)
    win.show()
    return win


@pytest.fixture
def restore(qapp):
    """Lets a test apply a theme and puts the application back afterwards."""
    from scientific_plot_studio.ui import theme

    palette, sheet, style = qapp.palette(), qapp.styleSheet(), qapp.style().name()
    yield qapp
    qapp.setStyle(style)
    qapp.setPalette(palette)
    qapp.setStyleSheet(sheet)
    theme.current = "light"
