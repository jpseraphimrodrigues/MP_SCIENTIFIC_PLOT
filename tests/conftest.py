import os
import shutil
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

FIXTURES = Path(__file__).parent / "fixtures"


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
