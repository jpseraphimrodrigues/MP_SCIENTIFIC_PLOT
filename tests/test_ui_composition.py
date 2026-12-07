import pytest
from PySide6.QtCore import Qt
from ui_helpers import add_csv, add_lines, drawn_lines

from scientific_plot_studio.data import read_table
from scientific_plot_studio.models import ImportOptions
from scientific_plot_studio.persistence import load_template
from scientific_plot_studio.ui import file_actions
from scientific_plot_studio.ui.template_dialog import TemplateDialog


def layers(window):
    return window.project.figure.panels[0].layers


def names(window):
    return [layer.y for layer in layers(window)]


def test_u02_undo_redo_restores_layers_and_clean_state(window, csv_path, tmp_path):
    add_csv(window, csv_path)
    add_lines(window, "PV1")
    assert window.save_to(tmp_path / "p.splot.json")
    add_lines(window, "PV2")
    window.undo()
    window.refresh()
    assert names(window) == ["PV1"] and len(drawn_lines(window)) == 1
    assert not window.isWindowModified()  # back to what was saved
    window.redo()
    assert names(window) == ["PV1", "PV2"] and window.isWindowModified()


def test_undo_covers_inspector_edits_and_data_survives(window, csv_path):
    add_csv(window, csv_path)
    add_lines(window, "PV1")
    window.layer_inspector.linewidth.setValue(5)
    window.undo()
    assert layers(window)[0].linewidth == 1.5
    assert window.layer_inspector.linewidth.value() == 1.5
    csv_path.unlink()
    window.undo()  # removes the layer
    window.undo()  # removes the source
    assert not window.project.sources
    window.redo()
    window.redo()
    window.refresh()
    assert len(drawn_lines(window)) == 1  # table came from memory, not from disk


def test_duplicate_and_reorder(window, csv_path):
    add_csv(window, csv_path)
    add_lines(window, "PV1", "PV2")
    window.layer_list.setCurrentRow(0)
    window.duplicate_layer()
    assert names(window) == ["PV1", "PV1", "PV2"]
    assert len({layer.id for layer in layers(window)}) == 3
    window.move_layer(1)
    assert names(window) == ["PV1", "PV2", "PV1"] and window.layer_list.currentRow() == 2
    window.move_layer(1)  # already last
    assert names(window) == ["PV1", "PV2", "PV1"]


def test_add_reference_without_any_data(window):
    window.kind_combo.setCurrentIndex(window.kind_combo.findData("hline"))
    window.add_button.click()
    inspector = window.layer_inspector
    inspector.value.setText("1,05")
    inspector.label.setText("Limite")
    window.refresh()
    assert layers(window)[0].value == 1.05
    assert list(window.preview.figure.axes[0].lines[0].get_ydata()) == [1.05, 1.05]
    kinds = [inspector.kind.itemData(i) for i in range(inspector.kind.count())]
    assert kinds == ["hline", "vline", "hspan", "vspan", "rect"]


def test_composition_controls(window, csv_path):
    add_csv(window, csv_path)
    add_lines(window, "PV1", "PV2", kind="bar")
    inspector = window.layer_inspector
    for row in (0, 1):
        window.layer_list.setCurrentRow(row)
        inspector.stack.setText("p")
    inspector.axis.setCurrentIndex(inspector.axis.findData("left"))
    inspector.hatch.setCurrentText("//")
    window.panel_inspector.group_bars.setChecked(False)
    window.refresh()
    bars = window.preview.figure.axes[0].containers
    assert bars[1][0].get_y() == pytest.approx(bars[0][0].get_height())
    assert bars[1][0].get_hatch() == "//"
    inspector.axis.setCurrentIndex(inspector.axis.findData("right"))
    window.refresh()
    assert len(window.preview.figure.axes) == 2


def test_filters_from_the_inspector(window, csv_path):
    add_csv(window, csv_path)
    add_lines(window, "PV1")
    inspector = window.layer_inspector
    inspector.filter_column.setCurrentIndex(inspector.filter_column.findData("hora"))
    inspector.filter_op.setCurrentIndex(inspector.filter_op.findData("<"))
    inspector.filter_value.setCurrentText("6")
    inspector.add_filter_button.click()
    window.refresh()
    assert len(drawn_lines(window)[0].get_xdata()) == 6
    inspector.filter_list.setCurrentRow(0)
    inspector.remove_filter_button.click()
    window.refresh()
    assert len(drawn_lines(window)[0].get_xdata()) == 24


def test_export_receives_the_same_units_as_the_preview(window, csv_path, monkeypatch, tmp_path):
    add_csv(window, csv_path)
    window.set_unit(window.project.sources[0].id, "PV1", "pu")
    seen = {}
    monkeypatch.setattr(file_actions, "export_figure", lambda *a, **k: seen.update(k))
    window.export_to(tmp_path / "f.png")
    assert list(seen["units"].values()) == [{"PV1": "pu"}]


def test_template_to_another_csv(window, csv_path, tmp_path):
    add_csv(window, csv_path)
    add_lines(window, "PV1")
    target = tmp_path / "m.splot-template.json"
    assert window.save_template_to(target)

    other = tmp_path / "outro.csv"
    other.write_text("hora;barra_A\n0;1\n1;2\n", encoding="utf-8")
    window.setWindowModified(False)
    window.new_project()
    add_csv(window, other)
    dialog = TemplateDialog(load_template(target), window.project.sources, window.tables)
    assert not dialog.ok_button.isEnabled()  # PV1 does not exist: never matched by position
    combos = dialog.column_combos["fonte1"]
    assert combos["hora"].currentData() == "hora" and combos["PV1"].currentData() == ""
    combos["PV1"].setCurrentIndex(combos["PV1"].findData("barra_A"))
    assert dialog.ok_button.isEnabled()
    window.apply_template(dialog.template, *dialog.mapping())
    window.refresh()
    assert list(drawn_lines(window)[0].get_ydata()) == [1, 2]
    window.undo()
    assert not layers(window)


def test_remove_source_only_when_unused(window, csv_path):
    add_csv(window, csv_path)
    add_lines(window, "PV1")
    source_id = window.project.sources[0].id
    assert not window.remove_source(source_id) and window.project.sources
    window.remove_button.click()
    assert window.remove_source(source_id) and not window.project.sources
    assert window.columns.count() == 0


def test_change_import_options_of_a_source(window, csv_path):
    add_csv(window, csv_path)
    add_lines(window, "PV1")
    source = window.project.sources[0]
    options = ImportOptions(sep=";", decimal=".")
    window.replace_source(source.id, options, read_table(csv_path, options))
    window.refresh()
    assert "não é numérica" in window.messages_text()
    window.undo()
    window.refresh()
    assert len(drawn_lines(window)) == 1


def test_context_menu_actions_exist(window):
    assert window.layer_list.contextMenuPolicy() == Qt.ContextMenuPolicy.ActionsContextMenu
    assert len(window.layer_list.actions()) == 6
