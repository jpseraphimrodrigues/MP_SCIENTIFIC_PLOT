import pytest
from matplotlib.backend_bases import MouseEvent
from PySide6.QtWidgets import QMessageBox
from ui_helpers import add_csv, add_lines

from scientific_plot_studio.models import PanelSpec, StatSpec
from scientific_plot_studio.models.presets import apply_palette, apply_size_preset
from scientific_plot_studio.ui.stat_dialog import StatDialog


def figure(window):
    return window.project.figure


def set_grid(window, rows, cols):
    window.figure_inspector.rows.setValue(rows)
    window.figure_inspector.cols.setValue(cols)
    window.refresh()


@pytest.fixture
def loaded(window, csv_path):
    add_csv(window, csv_path)
    add_lines(window, "PV1")
    return window


def click(window, event_name, x, y):
    canvas = window.preview.canvas
    canvas.callbacks.process(event_name, MouseEvent(event_name, canvas, x, y, button=1))


def drag(window, start, end):
    click(window, "button_press_event", *start)
    click(window, "button_release_event", *end)
    window.refresh()


def test_grid_adds_panels_and_layers_go_to_the_selected_one(loaded):
    set_grid(loaded, 2, 1)
    assert len(figure(loaded).panels) == 2 and loaded.panel_list.count() == 2
    loaded.panel_list.setCurrentRow(1)
    assert loaded.layer_list.count() == 0
    add_lines(loaded, "PV2")
    assert [len(p.layers) for p in figure(loaded).panels] == [1, 1]
    assert len(loaded.preview.figure.axes) == 2


def test_grid_cannot_shrink_over_filled_panels(loaded):
    set_grid(loaded, 2, 1)
    loaded.panel_list.setCurrentRow(1)
    add_lines(loaded, "PV2")
    loaded.figure_inspector.rows.setValue(1)
    assert figure(loaded).rows == 2 and loaded.figure_inspector.rows.value() == 2


def test_figure_options(loaded):
    set_grid(loaded, 2, 1)
    inspector = loaded.figure_inspector
    inspector.row_heights.setText("2,5 1")
    inspector.share_x.setChecked(True)
    inspector.global_legend.setCurrentIndex(inspector.global_legend.findData("bottom"))
    loaded.refresh()
    assert figure(loaded).row_heights == [2.5, 1.0] and figure(loaded).share_x
    assert loaded.preview.figure.legends


def test_axis_selector_edits_the_chosen_axis(loaded):
    inspector = loaded.panel_inspector
    inspector.axis.setCurrentIndex(inspector.axis.findData("y_axis"))
    inspector.label.setText("Tensão")
    inspector.minimum.setText("0,9")
    inspector.scale.setCurrentIndex(inspector.scale.findData("log"))
    inspector.axis.setCurrentIndex(inspector.axis.findData("x_axis"))
    inspector.tick_step.setText("2")
    panel = figure(loaded).panels[0]
    assert (panel.y_axis.label, panel.y_axis.min, panel.y_axis.scale) == ("Tensão", 0.9, "log")
    assert panel.x_axis.tick_step == 2 and panel.x_axis.label == "hora"


def test_copy_reorder_and_undo_panels(loaded):
    set_grid(loaded, 1, 3)
    loaded.copy_panel(2)
    layers = [p.layers for p in figure(loaded).panels]
    assert [len(item) for item in layers] == [1, 0, 1]
    assert layers[0][0].id != layers[2][0].id
    loaded.panel_list.setCurrentRow(2)
    loaded.move_panel(-1)
    assert [len(p.layers) for p in figure(loaded).panels] == [1, 1, 0]
    loaded.undo()
    assert [len(p.layers) for p in figure(loaded).panels] == [1, 0, 1]


def test_copy_over_a_filled_panel_asks(loaded, monkeypatch):
    set_grid(loaded, 1, 2)
    loaded.panel_list.setCurrentRow(1)
    add_lines(loaded, "PV2")
    loaded.panel_list.setCurrentRow(0)
    monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.StandardButton.No)
    loaded.copy_panel(1)
    assert figure(loaded).panels[1].layers[0].y == "PV2"


def test_remap_panel_columns(loaded):
    template = loaded.panel_template()
    alias = template.aliases[0].alias
    source = loaded.project.sources[0].id
    loaded.apply_to_panel(template, {alias: source}, {alias: {"hora": "hora", "PV1": "PV4"}})
    assert figure(loaded).panels[0].layers[0].y == "PV4"


def test_replicate_panel_by_the_values_of_a_column(window, tmp_path):
    path = tmp_path / "longo.csv"
    path.write_text("hora;unidade;p\n0;A;1\n1;A;2\n0;B;3\n1;B;4\n", encoding="utf-8")
    add_csv(window, path)
    add_lines(window, "p")
    window.replicate_panel("unidade")
    window.refresh()
    panels = figure(window).panels
    assert [p.title for p in panels] == ["unidade A", "unidade B"]
    assert [list(ax.lines[0].get_ydata()) for ax in window.preview.figure.axes] == [[1, 2], [3, 4]]


def test_remove_source_looks_at_every_panel(loaded):
    set_grid(loaded, 2, 1)
    loaded.panel_list.setCurrentRow(1)
    assert not loaded.remove_source(loaded.project.sources[0].id)


def test_drop_columns_on_the_zones(loaded):
    loaded.drop_columns("x", ["PV2"])
    assert loaded.x_combo.currentData() == "PV2"
    loaded.drop_columns("x", ["hora"])
    loaded.drop_columns("right", ["PV3"])
    layer = figure(loaded).panels[0].layers[-1]
    assert (layer.y, layer.axis, layer.x) == ("PV3", "right", "hora")


def test_dragging_the_layer_list_reorders_the_model(loaded):
    add_lines(loaded, "PV2")
    item = loaded.layer_list.takeItem(1)
    loaded.layer_list.insertItem(0, item)
    loaded.apply_list_order()
    assert [layer.y for layer in figure(loaded).panels[0].layers] == ["PV2", "PV1"]


def test_copy_and_paste_style(loaded):
    add_lines(loaded, "PV2")
    loaded.layer_list.setCurrentRow(0)
    loaded.layer_inspector.linewidth.setValue(6)
    loaded.copy_style()
    loaded.layer_list.setCurrentRow(1)
    loaded.paste_style()
    first, second = figure(loaded).panels[0].layers
    assert second.linewidth == 6 and second.y == "PV2"


def test_clicking_a_panel_and_a_curve_selects_them(loaded):
    set_grid(loaded, 2, 1)
    loaded.panel_list.setCurrentRow(1)
    add_lines(loaded, "PV6")
    canvas = loaded.preview.canvas
    canvas.draw()
    top = loaded.preview.figure.axes[0]
    x, y = top.lines[0].get_xydata()[3]
    click(loaded, "button_press_event", *top.transData.transform((x, y)))
    click(loaded, "button_release_event", *top.transData.transform((x, y)))
    assert loaded.panel_list.currentRow() == 0
    assert loaded.layer_list.currentItem().text() == "Linha: PV1"


def test_dragging_legend_and_annotation_is_saved(loaded):
    loaded.kind_combo.setCurrentIndex(loaded.kind_combo.findData("text"))
    loaded.add_button.click()
    loaded.refresh()
    loaded.preview.canvas.draw()
    ax = loaded.preview.figure.axes[0]
    note = ax.texts[0]
    centre = note.get_window_extent().get_points().mean(axis=0)
    drag(loaded, centre, centre + (40, -30))
    moved = figure(loaded).panels[0].layers[-1]
    assert moved.value > 0.02 and moved.value2 < 0.98
    loaded.preview.canvas.draw()
    legend = loaded.preview.figure.axes[0].get_legend()
    centre = legend.get_window_extent().get_points().mean(axis=0)
    drag(loaded, centre, centre + (-30, 25))
    panel = figure(loaded).panels[0]
    assert panel.legend_location == "custom" and len(panel.legend_anchor) == 2


def test_annotation_and_statistic_from_the_inspector(loaded):
    loaded.kind_combo.setCurrentIndex(loaded.kind_combo.findData("text"))
    loaded.add_button.click()
    loaded.layer_inspector.text.setPlainText("Resumo")
    loaded.add_statistic(StatSpec(op="max", column="PV1", label="Máx", decimals=3, unit="pu"))
    loaded.refresh()
    text = loaded.preview.figure.axes[0].texts[0].get_text()
    assert text.startswith("Resumo\nMáx: ") and text.endswith(" pu")


def test_stat_dialog_builds_an_integral(loaded):
    dialog = StatDialog(loaded.tables[loaded.project.sources[0].id])
    dialog.op.setCurrentIndex(dialog.op.findData("integral"))
    dialog.column.setCurrentIndex(dialog.column.findData("PV1"))
    dialog.x.setCurrentIndex(dialog.x.findData("hora"))
    dialog.method.setCurrentIndex(dialog.method.findData("left"))
    dialog.last_duration.setText("1")
    stat = dialog.stat()
    assert (stat.op, stat.x, stat.method, stat.last_duration) == ("integral", "hora", "left", 1.0)


def test_vertical_reference_accepts_a_date(window):
    window.kind_combo.setCurrentIndex(window.kind_combo.findData("vline"))
    window.add_button.click()
    window.layer_inspector.value.setText("2022-01-25 12:00")
    layer = figure(window).panels[0].layers[0]
    assert layer.date_values and 19000 < layer.value < 19100
    window.layer_list.setCurrentRow(0)
    window._select_layer(0)
    assert window.layer_inspector.value.text() == "2022-01-25 12:00"


def test_size_preset_and_palettes_keep_series_consistent(loaded):
    figure_spec = figure(loaded)
    apply_size_preset(figure_spec, "coluna")
    assert figure_spec.width_in == pytest.approx(85 / 25.4) and figure_spec.font_size == 8
    figure_spec.panels.append(PanelSpec(id="p2", layers=list(figure_spec.panels[0].layers)))
    figure_spec.rows = 2
    apply_palette(figure_spec, "mono")
    first, second = (p.layers[0] for p in figure_spec.panels)
    assert (first.color, first.linestyle, first.marker) == (
        second.color,
        second.linestyle,
        second.marker,
    )
    assert first.color.startswith("#") and first.color[1:3] == first.color[3:5]


def test_export_warnings_reach_the_user(loaded, tmp_path):
    loaded.layer_inspector.alpha.setValue(0.5)
    assert loaded.export_to(tmp_path / "f.eps")
    assert "transparência" in loaded.messages_text()


def test_moving_rows_in_the_lists_is_enough_to_reorder(loaded, qtbot):
    add_lines(loaded, "PV2")
    set_grid(loaded, 1, 2)
    root = loaded.layer_list.rootIndex()
    assert loaded.layer_list.model().moveRow(root, 1, root, 0)  # what a drag does
    root = loaded.panel_list.rootIndex()
    assert loaded.panel_list.model().moveRow(root, 1, root, 0)
    qtbot.wait(20)
    panels = figure(loaded).panels
    assert [len(p.layers) for p in panels] == [0, 2]
    assert [layer.y for layer in panels[1].layers] == ["PV2", "PV1"]
