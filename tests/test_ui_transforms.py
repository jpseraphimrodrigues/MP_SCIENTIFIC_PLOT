import pytest
from PySide6.QtCore import Qt
from ui_helpers import add_csv, add_lines, drawn_lines

from scientific_plot_studio.models import TransformSpec
from scientific_plot_studio.persistence import load_template
from scientific_plot_studio.ui.transform_dialog import TransformDialog


@pytest.fixture
def data(tmp_path):
    path = tmp_path / "dados.csv"
    path.write_text("hora;g;h\n0;0;1\n1;500;2\n2;1000;3\n", encoding="utf-8")
    return path


def normalize(window, output="g_pu"):
    source = window.project.sources[0].id
    return TransformSpec(id="t1", op="normalize", source=source, columns=["g"], output=output)


def column_names(window):
    return [window.x_combo.itemData(i) for i in range(window.x_combo.count())]


def test_a_derived_column_can_be_plotted_and_undone(window, data):
    add_csv(window, data)
    window.add_transform(normalize(window))
    assert column_names(window) == ["hora", "g", "h", "g_pu"]
    add_lines(window, "g_pu")
    assert list(drawn_lines(window)[0].get_ydata()) == [0, 0.5, 1]
    window.undo()
    window.undo()
    assert column_names(window) == ["hora", "g", "h"]
    window.redo()
    assert column_names(window)[-1] == "g_pu"


def test_a_table_transform_appears_as_a_data_source(window, data):
    add_csv(window, data)
    source = window.project.sources[0].id
    spec = TransformSpec(
        id="t2", op="unpivot", source=source, key="hora", columns=["g", "h"], output="longa"
    )
    window.add_transform(spec)
    assert window.source_combo.currentText() == "longa"
    assert column_names(window) == ["hora", "variável", "valor"]


def test_a_transform_in_use_cannot_be_removed(window, data):
    add_csv(window, data)
    window.add_transform(normalize(window))
    add_lines(window, "g_pu")
    assert not window.remove_transform("t1")
    window.remove_layer()
    assert window.remove_transform("t1")
    assert column_names(window) == ["hora", "g", "h"]


def test_a_source_used_by_a_transform_cannot_be_removed(window, data):
    add_csv(window, data)
    window.add_transform(normalize(window))
    assert not window.remove_source(window.project.sources[0].id)


def test_transforms_survive_save_and_open(window, data, tmp_path):
    add_csv(window, data)
    window.add_transform(normalize(window))
    add_lines(window, "g_pu")
    assert window.save_to(tmp_path / "p.splot.json")
    window.new_project()
    window.open_project(tmp_path / "p.splot.json")
    assert list(drawn_lines(window)[0].get_ydata()) == [0, 0.5, 1]


def test_applying_a_template_recreates_the_derived_column(window, data, tmp_path):
    add_csv(window, data)
    window.add_transform(normalize(window))
    add_lines(window, "g_pu")
    assert window.save_template_to(tmp_path / "t.splot-template.json")
    window.project.transforms.clear()
    window.project.figure.panels[0].layers.clear()
    window.commit()
    template = load_template(tmp_path / "t.splot-template.json")
    source = window.project.sources[0].id
    window.apply_template(template, {"fonte1": source}, {"fonte1": {"hora": "hora", "g": "h"}})
    window.refresh()
    assert list(drawn_lines(window)[0].get_ydata()) == pytest.approx([1 / 3, 2 / 3, 1])


def test_export_script(window, data, tmp_path):
    add_csv(window, data)
    add_lines(window, "g")
    assert window.export_script_to(tmp_path / "figura.py")
    assert "SPEC = " in (tmp_path / "figura.py").read_text(encoding="utf-8")
    assert not window.export_script_to(data)


def test_dialog_previews_and_blocks_an_invalid_result(qtbot, window, data):
    add_csv(window, data)
    dialog = TransformDialog(window.tables, window._units(), window._source_names())
    qtbot.addWidget(dialog)
    dialog.op.setCurrentIndex(dialog.op.findData("derivative"))
    dialog.columns.item(1).setSelected(True)  # g
    dialog.x.setCurrentIndex(dialog.x.findData("hora"))
    dialog.output.setText("rampa")
    assert dialog.ok_button.isEnabled()
    assert "rampa" in dialog.preview.toPlainText() and "500" in dialog.preview.toPlainText()
    spec = dialog.spec()
    assert (spec.op, spec.columns, spec.x, spec.output) == ("derivative", ["g"], "hora", "rampa")
    dialog.output.setText("g")
    assert not dialog.ok_button.isEnabled()
    assert "já existe" in dialog.preview.toPlainText()


def test_inspector_edits_segments_and_rectangles(window, data):
    add_csv(window, data)
    add_lines(window, "g", kind="bar")
    inspector = window.layer_inspector
    inspector.base_column.setCurrentIndex(inspector.base_column.findData("h"))
    inspector.color_column.setCurrentIndex(inspector.color_column.findData("hora"))
    inspector.colorbar.setText("Hora")
    window.refresh()
    layer = window.panel.layers[0]
    assert (layer.base_column, layer.color_column, layer.colorbar) == ("h", "hora", "Hora")
    assert [p.get_y() for p in window.preview.figure.axes[0].patches] == [1, 2, 3]

    window.kind_combo.setCurrentIndex(window.kind_combo.findData("rect"))
    window.add_button.click()
    inspector.y_end.setText("2000")
    window.refresh()
    assert window.panel.layers[1].y_end == 2000
    assert "Erro" not in window.messages_text()


def test_columns_are_listed_with_their_derived_unit(window, data):
    add_csv(window, data)
    window.project.sources[0].units = {"g": "W/m²"}
    spec = TransformSpec(
        id="t1",
        op="derivative",
        source=window.project.sources[0].id,
        columns=["g"],
        x="hora",
        output="rampa",
    )
    window.add_transform(spec)
    texts = [window.columns.item(i).text() for i in range(window.columns.count())]
    assert "rampa [W/m²/h] — número" in texts
    assert window.columns.item(0).data(Qt.ItemDataRole.UserRole) == "hora"
