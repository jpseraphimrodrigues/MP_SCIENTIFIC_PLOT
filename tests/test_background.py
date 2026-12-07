"""U05: large files are read off the interface thread and can be cancelled."""

import threading
import time

import pytest
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QProgressDialog, QPushButton
from ui_helpers import add_csv, add_lines

from scientific_plot_studio.data import ImportCancelled, read_table
from scientific_plot_studio.models import ImportOptions
from scientific_plot_studio.ui import file_actions
from scientific_plot_studio.ui.background import run_cancellable


def test_reading_stops_when_cancelled(tmp_path):
    path = tmp_path / "a.csv"
    path.write_text("a\n" + "1\n" * 20_000, encoding="utf-8")
    calls = []
    with pytest.raises(ImportCancelled):
        read_table(path, ImportOptions(), cancelled=lambda: calls.append(1) or len(calls) > 2)
    assert len(calls) == 3


def test_work_runs_off_the_interface_thread_while_it_stays_responsive(qapp):
    ticks = []
    timer = QTimer(interval=10)
    timer.timeout.connect(lambda: ticks.append(1))
    timer.start()

    def work(cancelled):
        time.sleep(0.3)
        return threading.current_thread() is threading.main_thread()

    assert run_cancellable(None, "Lendo", work) is False
    assert len(ticks) > 5


def test_cancel_button_stops_the_work(qapp):
    def work(cancelled):
        for _ in range(500):
            if cancelled():
                raise ImportCancelled
            time.sleep(0.01)
        return "terminou"

    def press_cancel():
        for widget in qapp.topLevelWidgets():
            if isinstance(widget, QProgressDialog) and widget.isVisible():
                widget.findChild(QPushButton).click()
                return
        QTimer.singleShot(50, press_cancel)

    QTimer.singleShot(50, press_cancel)
    assert run_cancellable(None, "Lendo", work) is None


def test_errors_reach_the_caller(qapp):
    def work(cancelled):
        raise ValueError("falhou")

    with pytest.raises(ValueError, match="falhou"):
        run_cancellable(None, "Lendo", work)


def test_cancelling_the_opening_keeps_the_current_project(window, csv_path, tmp_path, monkeypatch):
    add_csv(window, csv_path)
    add_lines(window, "PV1")
    assert window.save_to(tmp_path / "p.splot.json")
    window.new_project()
    monkeypatch.setattr(file_actions, "run_cancellable", lambda *a: None)
    window.open_project(tmp_path / "p.splot.json")
    assert window.project_path is None and not window.project.sources
