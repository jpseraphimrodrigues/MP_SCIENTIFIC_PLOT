import shutil
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QInputDialog, QMessageBox

from scientific_plot_studio.data import read_table, sniff
from scientific_plot_studio.ui.import_dialog import ImportDialog
from scientific_plot_studio.ui.main_window import MainWindow

FIXTURE = Path(__file__).parent / "fixtures" / "r01_sintetico.csv"


@pytest.fixture
def csv_path(tmp_path):
    path = tmp_path / "r01.csv"
    shutil.copy(FIXTURE, path)
    return path


@pytest.fixture
def window(qtbot, monkeypatch):
    # any unexpected modal box would hang the test run
    monkeypatch.setattr(QMessageBox, "warning", lambda *a: QMessageBox.StandardButton.Discard)
    win = MainWindow()
    qtbot.addWidget(win)
    win.show()
    return win


def add_csv(window, path):
    options, _ = sniff(path)
    window.add_source(path, options, read_table(path, options))


def add_lines(window, *columns, kind="line"):
    window.x_combo.setCurrentIndex(window.x_combo.findData("hora"))
    for row in range(window.columns.count()):
        item = window.columns.item(row)
        item.setSelected(item.data(Qt.ItemDataRole.UserRole) in columns)
    window.kind_combo.setCurrentIndex(window.kind_combo.findData(kind))
    window.add_button.click()
    window.refresh()


def drawn_lines(window):
    return window.preview.figure.axes[0].lines


def test_two_series_from_import_in_few_actions(window, csv_path):
    add_csv(window, csv_path)
    assert window.columns.count() == 7
    assert window.x_combo.currentText() == "hora"
    add_lines(window, "PV1", "PV2")
    layers = window.project.figure.panels[0].layers
    assert [layer.y for layer in layers] == ["PV1", "PV2"]
    assert layers[0].color != layers[1].color
    assert len(drawn_lines(window)) == 2
    assert window.isWindowModified()
    assert window.table_view.model().rowCount() == 24


def test_u01_editing_does_not_reread_the_csv(window, csv_path):
    add_csv(window, csv_path)
    add_lines(window, "PV1")
    csv_path.unlink()
    window.layer_inspector.linewidth.setValue(5)
    window.panel_inspector.title.setText("Novo título")
    window.refresh()
    assert drawn_lines(window)[0].get_linewidth() == 5
    assert window.preview.figure.get_suptitle() == "Novo título"


def test_selecting_layers_does_not_change_them(window, csv_path):
    add_csv(window, csv_path)
    add_lines(window, "PV1")
    add_lines(window, "PV2", kind="area")
    before = repr(window.project)
    window.setWindowModified(False)
    for row in (0, 1, 0):
        window.layer_list.setCurrentRow(row)
    assert repr(window.project) == before
    assert not window.isWindowModified()


def test_change_kind_hide_and_remove_layer(window, csv_path):
    add_csv(window, csv_path)
    add_lines(window, "PV1", "PV2")
    window.layer_list.setCurrentRow(0)
    window.layer_inspector.kind.setCurrentIndex(window.layer_inspector.kind.findData("bar"))
    window.refresh()
    assert len(window.preview.figure.axes[0].patches) == 24
    window.layer_list.item(1).setCheckState(Qt.CheckState.Unchecked)
    window.refresh()
    assert not drawn_lines(window)
    window.remove_button.click()
    assert len(window.project.figure.panels[0].layers) == 1


def test_axis_limits_accept_decimal_comma_and_ignore_garbage(window, csv_path):
    add_csv(window, csv_path)
    add_lines(window, "PV1")
    window.panel_inspector.y_min.setText("0,9")
    window.panel_inspector.y_max.setText("1,1")
    window.panel_inspector.y_max.setText("1,1x")
    axis = window.project.figure.panels[0].y_axis
    assert (axis.min, axis.max) == (0.9, 1.1)


def test_save_reopen_export(window, csv_path, tmp_path):
    add_csv(window, csv_path)
    add_lines(window, "PV1")
    target = tmp_path / "fig.splot.json"
    assert window.save_to(target)
    assert not window.isWindowModified()
    window.new_project()
    assert window.project.sources == []
    window.open_project(target)
    window.refresh()
    assert len(drawn_lines(window)) == 1 and not window.isWindowModified()
    assert window.export_to(tmp_path / "fig.png")
    assert (tmp_path / "fig.png").stat().st_size > 1000


def test_missing_source_can_be_relocated(window, csv_path, tmp_path):
    add_csv(window, csv_path)
    add_lines(window, "PV1")
    target = tmp_path / "fig.splot.json"
    window.save_to(target)
    moved = csv_path.rename(tmp_path / "movido.csv")
    window.open_project(target)
    window.refresh()
    assert not window.preview.figure.axes[0].lines
    assert "não foi possível carregar" in window.messages_text()
    window.relocate_source(window.project.sources[0].id, moved)
    window.refresh()
    assert len(drawn_lines(window)) == 1


@pytest.mark.parametrize(
    "answer,closes",
    [(QMessageBox.StandardButton.Cancel, False), (QMessageBox.StandardButton.Discard, True)],
)
def test_u03_closing_a_modified_project(window, csv_path, monkeypatch, answer, closes):
    add_csv(window, csv_path)
    monkeypatch.setattr(QMessageBox, "warning", lambda *a: answer)
    assert window.close() is closes


def test_import_dialog_previews_and_reacts_to_options(qtbot, tmp_path):
    path = tmp_path / "d.csv"
    path.write_text("a;b\n1,5;2\n3\n", encoding="utf-8")
    dialog = ImportDialog(path)
    qtbot.addWidget(dialog)
    assert dialog.preview.model().columnCount() == 2
    assert "linha 3" in dialog.info.toPlainText()
    assert dialog.options().decimal == ","
    dialog.header_line.setValue(50)
    assert not dialog.ok_button.isEnabled()


def test_setting_a_unit_keeps_the_chosen_x(window, csv_path, monkeypatch):
    add_csv(window, csv_path)
    window.x_combo.setCurrentIndex(window.x_combo.findData("PV3"))
    window.columns.setCurrentRow(1)
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("pu", True))
    window.choose_unit()
    assert window.x_combo.currentData() == "PV3"
    assert window.project.sources[0].units == {"PV1": "pu"}
