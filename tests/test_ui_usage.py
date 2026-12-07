"""Click on the figure, filters, data views and the legend tab."""

import pytest
from matplotlib.backend_bases import MouseEvent
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
from ui_helpers import add_csv, add_lines

from scientific_plot_studio.models import LayerSpec


@pytest.fixture
def long_data(window, tmp_path):
    path = tmp_path / "longo.csv"
    rows = ["hora;pv;v"]
    for hour in range(3):
        rows += [f"{hour};PV1;{hour + 1}", f"{hour};PV2;{hour + 10}"]
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    add_csv(window, path)
    window.x_combo.setCurrentIndex(window.x_combo.findData("hora"))
    return window


def select_columns(window, *names):
    for row in range(window.columns.count()):
        item = window.columns.item(row)
        item.setSelected(item.data(Qt.ItemDataRole.UserRole) in names)


def split_by_pv(window):
    select_columns(window, "v")
    window.split_combo.setCurrentIndex(window.split_combo.findData("pv"))
    window.add_button.click()
    window.refresh()


def click(window, point, dblclick=False):
    canvas = window.preview.canvas
    canvas.draw()
    for name in ("button_press_event", "button_release_event"):
        event = MouseEvent(name, canvas, *point, button=1, dblclick=dblclick)
        canvas.callbacks.process(name, event)


def at(window, x, y):
    return window.preview.figure.axes[0].transData.transform((x, y))


def selected(window):
    return window.panel.layers[window.layer_list.currentRow()]


# filters


def test_one_layer_per_value_is_filtered_and_named(long_data):
    split_by_pv(long_data)
    layers = long_data.panel.layers
    assert [layer.label for layer in layers] == ["PV1", "PV2"]
    assert [(f.column, f.op, f.value) for f in layers[1].filters] == [("pv", "==", "PV2")]
    assert len({layer.color for layer in layers}) == 2
    assert list(long_data.preview.figure.axes[0].lines[1].get_ydata()) == [10, 11, 12]


def test_splitting_refuses_a_column_with_too_many_values(long_data, monkeypatch):
    from scientific_plot_studio.ui import layer_actions

    monkeypatch.setattr(layer_actions, "MAX_SPLIT", 1)
    split_by_pv(long_data)
    assert not long_data.panel.layers


def test_a_selected_filter_can_be_edited(long_data):
    split_by_pv(long_data)
    long_data.layer_list.setCurrentRow(0)
    inspector = long_data.layer_inspector
    inspector.filter_list.setCurrentRow(0)
    assert inspector.filter_column.currentData() == "pv"
    assert inspector.filter_value.currentText() == "PV1"
    offered = [inspector.filter_value.itemText(i) for i in range(inspector.filter_value.count())]
    assert offered == ["PV1", "PV2"]
    inspector.filter_value.setCurrentText("PV2")
    inspector.update_filter_button.click()
    assert [f.value for f in selected(long_data).filters] == ["PV2"]


def test_filters_can_be_copied_to_other_layers(long_data):
    split_by_pv(long_data)
    long_data.layer_list.setCurrentRow(1)
    long_data.copy_filters([long_data.panel.layers[0].id])
    first, second = long_data.panel.layers
    assert first.filters == second.filters and first.filters is not second.filters
    long_data.undo()
    assert long_data.panel.layers[0].filters[0].value == "PV1"


# click


def test_clicking_a_line_over_an_area_selects_the_line_then_cycles(window, csv_path):
    add_csv(window, csv_path)
    add_lines(window, "PV1", kind="area")
    add_lines(window, "PV1")
    window.layer_list.setCurrentRow(0)
    point = at(window, 3, window.tables[window.project.sources[0].id]["PV1"][3])
    click(window, point)
    assert selected(window).kind == "line"
    click(window, point)
    assert selected(window).kind == "area"
    click(window, point)
    assert selected(window).kind == "line"


def test_clicking_shows_the_row_and_column_in_the_table(long_data):
    split_by_pv(long_data)
    click(long_data, at(long_data, 1, 11))  # PV2 at hour 1: fourth row of the file
    assert selected(long_data).label == "PV2"
    index = long_data.table_view.currentIndex()
    assert (index.row(), index.column()) == (3, 2)
    assert long_data.inspectors.currentIndex() == 0


def test_the_clicked_layer_is_highlighted_only_on_screen(long_data):
    split_by_pv(long_data)
    click(long_data, at(long_data, 1, 2))
    lines = long_data.preview.figure.axes[0].lines
    assert lines[0].get_path_effects() and not lines[1].get_path_effects()
    long_data.refresh()
    assert long_data.preview.figure.axes[0].lines[0].get_path_effects()

    from scientific_plot_studio.rendering import render

    figure, _ = render(long_data.project.figure, long_data.tables)
    assert not figure.axes[0].lines[0].get_path_effects()
    click(long_data, at(long_data, 0.5, 7))  # empty space
    assert not long_data.preview.figure.axes[0].lines[0].get_path_effects()


def test_double_clicking_the_legend_opens_its_tab(long_data):
    split_by_pv(long_data)
    long_data.preview.canvas.draw()
    legend = long_data.preview.figure.axes[0].get_legend()
    centre = legend.get_window_extent().get_points().mean(axis=0)
    click(long_data, centre, dblclick=True)
    assert long_data.inspectors.currentWidget().widget() is long_data.legend_inspector


# data views


def test_data_views(window, csv_path):
    add_csv(window, csv_path)
    table, graph = window.table_view, window.graph_area
    assert graph.isVisible() and not table.isVisible()
    window.set_view("split")
    assert graph.isVisible() and table.isVisible() and window.inspectors.isVisible()
    window.set_view("data")
    assert table.isVisible() and not graph.isVisible() and not window.inspectors.isVisible()
    QApplication.processEvents()  # let the splitters lay out
    assert table.width() > 800  # the point of this mode: a big table
    window.set_view("graph")
    assert graph.isVisible() and window.inspectors.isVisible() and window.bottom.isVisible()
    assert window.view_actions["graph"].isChecked()


# legend


def legend_texts(window):
    window.refresh()
    legend = window.preview.figure.axes[0].get_legend()
    return [] if legend is None else [text.get_text() for text in legend.get_texts()]


def test_the_legend_tab_renames_and_hides_items(long_data):
    split_by_pv(long_data)
    long_data._append([LayerSpec(id="ref", kind="hline", value=5.0)])
    items = long_data.legend_inspector.items
    assert [items.item(i).text() for i in range(3)] == ["PV1", "PV2", "(sem nome)"]
    items.item(0).setText("Gerador 1")
    items.item(1).setCheckState(Qt.CheckState.Unchecked)
    items.item(2).setText("Limite")
    assert legend_texts(long_data) == ["Gerador 1", "Limite"]
    long_data.layer_list.setCurrentRow(0)
    assert long_data.layer_inspector.label.text() == "Gerador 1"


def test_the_legend_tab_controls_position_and_visibility(long_data):
    split_by_pv(long_data)
    inspector = long_data.legend_inspector
    inspector.location.setCurrentIndex(inspector.location.findData("outside bottom"))
    inspector.columns.setValue(2)
    panel = long_data.panel
    assert (panel.legend_location, panel.legend_columns) == ("outside bottom", 2)
    inspector.show_legend.setChecked(False)
    assert legend_texts(long_data) == []


def test_the_legend_list_follows_the_layers(long_data):
    split_by_pv(long_data)
    long_data.layer_list.setCurrentRow(0)
    long_data.remove_layer()
    items = long_data.legend_inspector.items
    assert [items.item(i).text() for i in range(items.count())] == ["PV2"]
    long_data.layer_inspector.label.setText("Novo nome")
    assert items.item(0).text() == "Novo nome"


def test_clicking_before_the_preview_catches_up_with_an_edit(long_data):
    split_by_pv(long_data)
    long_data.preview.canvas.draw()
    point = at(long_data, 1, 2)
    long_data.panel.layers[0].filters[0].value = "PV1"
    long_data.panel.layers[0].filters[0].column = "v"  # now an invalid filter, not yet redrawn
    errors = []
    long_data.preview.canvas.callbacks.exception_handler = errors.append
    click(long_data, point)
    assert not errors
    assert selected(long_data).label == "PV1"
