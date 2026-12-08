"""Annotate a point, edit several layers at once, statistics buttons and the zoom box."""

import pytest
from matplotlib.backend_bases import MouseEvent
from PySide6.QtCore import QItemSelectionModel, Qt
from ui_helpers import add_csv, add_lines


@pytest.fixture
def loaded(window, csv_path):
    add_csv(window, csv_path)
    add_lines(window, "PV1", "PV2", "PV3")
    return window


def values(window, column):
    return window.tables[window.project.sources[0].id][column]


def select(window, *rows):
    window.layer_list.setCurrentRow(rows[0], QItemSelectionModel.SelectionFlag.ClearAndSelect)
    for row in rows[1:]:
        window.layer_list.item(row).setSelected(True)


def right_click(window, x, y):
    canvas = window.preview.canvas
    canvas.draw()
    point = window.preview.figure.axes[0].transData.transform((x, y))
    for name in ("button_press_event", "button_release_event"):
        canvas.callbacks.process(name, MouseEvent(name, canvas, *point, button=3))


# annotate a point


def test_right_click_annotates_the_point_with_an_arrow_and_its_values(loaded, monkeypatch):
    offered = []
    monkeypatch.setattr(loaded, "ask_point_action", lambda name: offered.append(name) or True)
    value = values(loaded, "PV2")[12]
    right_click(loaded, 12, value)
    assert offered == ["PV2"]
    note = loaded.panel.layers[-1]
    assert note.kind == "text"
    assert (note.arrow_x, note.arrow_y) == (12, pytest.approx(value))
    assert "PV2" in note.text and "hora: 12" in note.text and f"{value:.5g}" in note.text
    assert 0 <= note.value <= 1 and 0 <= note.value2 <= 1  # the box stays inside the panel
    assert loaded.layer_inspector.text.toPlainText() == note.text
    loaded.refresh()
    assert loaded.preview.figure.axes[0].texts[0].xy == (12, pytest.approx(value))


def test_refusing_the_menu_changes_nothing(loaded, monkeypatch):
    monkeypatch.setattr(loaded, "ask_point_action", lambda name: False)
    right_click(loaded, 12, values(loaded, "PV2")[12])
    assert len(loaded.panel.layers) == 3


def test_right_click_on_empty_space_offers_nothing(loaded, monkeypatch):
    monkeypatch.setattr(loaded, "ask_axes_action", lambda panel_id: None)  # a blocking menu
    monkeypatch.setattr(loaded, "ask_point_action", lambda name: pytest.fail("não há ponto"))
    right_click(loaded, 12, 0.5 * (loaded.preview.figure.axes[0].get_ylim()[0] * 2))
    assert len(loaded.panel.layers) == 3


# several layers


def test_editing_changes_every_selected_layer_and_only_the_touched_field(loaded):
    select(loaded, 0, 2)
    inspector = loaded.layer_inspector
    colors = [layer.color for layer in loaded.panel.layers]
    inspector.linestyle.setCurrentIndex(inspector.linestyle.findData("--"))
    inspector.linewidth.setValue(3.0)
    layers = loaded.panel.layers
    assert [layer.linestyle for layer in layers] == ["--", "-", "--"]
    assert [layer.linewidth for layer in layers] == [3.0, 1.5, 3.0]
    assert [layer.color for layer in layers] == colors
    assert [layer.label for layer in layers] == ["PV1", "PV2", "PV3"]


def test_only_shared_properties_are_offered(loaded):
    add_lines(loaded, "PV4", kind="bar")
    inspector = loaded.layer_inspector
    select(loaded, 0, 3)
    shown = {
        name
        for name in ("label", "y", "color", "alpha", "linewidth", "marker", "hatch", "filter_list")
        if inspector.isRowShown(name)
    }
    assert shown == {"color", "alpha", "linewidth"}
    select(loaded, 0)
    assert inspector.isRowShown("label") and inspector.isRowShown("marker")


def test_differing_values_are_marked_and_choosing_one_applies_it(loaded):
    loaded.panel.layers[1].linestyle = ":"
    select(loaded, 0, 1)
    inspector = loaded.layer_inspector
    assert inspector.linestyle.currentIndex() == -1
    assert "vários" in inspector.row_title("linestyle")
    assert "vários" not in inspector.row_title("linewidth")
    inspector.linestyle.setCurrentIndex(inspector.linestyle.findData("-"))
    assert [layer.linestyle for layer in loaded.panel.layers] == ["-", "-", "-"]


def test_removing_duplicating_and_hiding_several_layers(loaded):
    select(loaded, 0, 1)
    loaded.duplicate_layer()
    assert [layer.y for layer in loaded.panel.layers] == ["PV1", "PV1", "PV2", "PV2", "PV3"]
    select(loaded, 1, 3)
    loaded.remove_layer()
    assert [layer.y for layer in loaded.panel.layers] == ["PV1", "PV2", "PV3"]
    select(loaded, 0, 2)
    loaded.layer_list.item(2).setCheckState(Qt.CheckState.Unchecked)
    assert [layer.visible for layer in loaded.panel.layers] == [False, True, False]
    loaded.undo()
    assert [layer.visible for layer in loaded.panel.layers] == [True, True, True]


def test_every_selected_layer_is_highlighted(loaded):
    select(loaded, 0, 2)
    loaded.refresh()
    lines = loaded.preview.figure.axes[0].lines
    assert [bool(line.get_path_effects()) for line in lines] == [True, False, True]


# statistics buttons


def test_statistic_buttons_sit_right_below_the_statistics(loaded):
    loaded.kind_combo.setCurrentIndex(loaded.kind_combo.findData("text"))
    loaded.add_button.click()
    form = loaded.layer_inspector.layout()
    row = form.getWidgetPosition(loaded.layer_inspector.stat_list)[0]
    assert form.getWidgetPosition(loaded.layer_inspector.add_stat_button)[0] == row + 1
    assert form.getWidgetPosition(loaded.layer_inspector.remove_stat_button)[0] == row + 2


# zoom box


def test_the_zoomed_view_becomes_a_box(loaded):
    loaded.preview.canvas.draw()
    ax = loaded.preview.figure.axes[0]
    ax.set_xlim(8, 12)  # what the toolbar zoom does
    ax.set_ylim(1.0, 1.04)
    loaded.add_zoom_box()
    layer = loaded.panel.layers[-1]
    assert layer.kind == "zoom"
    assert (layer.value, layer.value2, layer.y_start, layer.y_end) == (8, 12, 1.0, 1.04)
    loaded.refresh()
    ax = loaded.preview.figure.axes[0]
    assert ax.child_axes[0].get_xlim() == (8, 12)
    assert ax.get_xlim()[0] < 1


def test_without_zooming_first_a_central_region_is_proposed(loaded):
    loaded.kind_combo.setCurrentIndex(loaded.kind_combo.findData("zoom"))
    loaded.add_button.click()
    loaded.refresh()
    layer = loaded.panel.layers[-1]
    assert 0 < layer.value < layer.value2 < 23
    assert loaded.preview.figure.axes[0].child_axes


def test_the_zoom_box_can_be_dragged_and_resized(loaded):
    loaded.add_zoom_box()
    loaded.refresh()
    canvas = loaded.preview.canvas
    canvas.draw()
    inset = loaded.preview.figure.axes[0].child_axes[0]
    centre = inset.get_window_extent().get_points().mean(axis=0)
    before = list(loaded.panel.layers[-1].box)
    for name, point in (("button_press_event", centre), ("button_release_event", centre - 60)):
        canvas.callbacks.process(name, MouseEvent(name, canvas, *point, button=1))
    box = loaded.panel.layers[-1].box
    assert box[0] < before[0] and box[1] < before[1] and box[2:] == before[2:]
    inspector = loaded.layer_inspector
    inspector.box_width.setValue(0.5)
    assert loaded.panel.layers[-1].box[2] == 0.5


def click(qtbot, window, row, modifier=Qt.KeyboardModifier.NoModifier, checkbox=False):
    rect = window.layer_list.visualItemRect(window.layer_list.item(row))
    point = rect.center()
    if checkbox:
        point.setX(rect.left() + 10)
    qtbot.mouseClick(window.layer_list.viewport(), Qt.MouseButton.LeftButton, modifier, point)


def test_ctrl_and_shift_click_select_several_layers(loaded, qtbot):
    loaded.show()
    click(qtbot, loaded, 0)
    click(qtbot, loaded, 2, Qt.KeyboardModifier.ControlModifier)
    assert sorted(loaded.selected_rows()) == [0, 2]
    click(qtbot, loaded, 0)
    click(qtbot, loaded, 2, Qt.KeyboardModifier.ShiftModifier)
    assert sorted(loaded.selected_rows()) == [0, 1, 2]


def test_the_checkbox_of_a_selected_layer_hides_the_whole_selection(loaded, qtbot):
    loaded.show()
    select(loaded, 0, 2)
    click(qtbot, loaded, 2, checkbox=True)
    assert [layer.visible for layer in loaded.panel.layers] == [False, True, False]


def test_creating_the_box_leaves_the_magnifier_so_the_box_can_be_dragged(loaded):
    loaded.navigation.zoom()
    loaded.add_zoom_box()
    assert not loaded.navigation.mode


def test_a_new_zoom_box_does_not_hide_under_the_legend(loaded):
    loaded.panel.legend_location = "upper right"
    loaded.refresh()
    loaded.add_zoom_box()
    loaded.refresh()
    loaded.preview.canvas.draw()
    ax = loaded.preview.figure.axes[0]
    box = ax.child_axes[0].get_window_extent()
    assert not box.overlaps(ax.get_legend().get_window_extent())
    assert loaded.layer_inspector.row_title("value") == "X inicial"
    assert loaded.layer_inspector.row_title("value2") == "X final"


def test_a_layer_never_becomes_a_kind_of_another_family(loaded):
    loaded.add_zoom_box()
    select(loaded, 3, 0)
    kind = loaded.layer_inspector.kind
    kind.setCurrentIndex(0)  # hidden here, but must be harmless if reached
    assert [layer.kind for layer in loaded.panel.layers] == ["line", "line", "line", "zoom"]


def mouse(window, name, point):
    canvas = window.preview.canvas
    canvas.callbacks.process(name, MouseEvent(name, canvas, *point, button=1))


def zoom_box(window):
    window.preview.canvas.draw()
    return window.preview.figure.axes[0].child_axes[0].get_window_extent()


def test_an_outline_follows_the_mouse_while_dragging(loaded):
    loaded.add_zoom_box()
    loaded.refresh()
    centre = zoom_box(loaded).get_points().mean(axis=0)
    mouse(loaded, "button_press_event", centre)
    mouse(loaded, "motion_notify_event", centre - 40)
    outline = loaded.preview.outline
    assert not outline.isHidden()
    first = outline.geometry()
    mouse(loaded, "motion_notify_event", centre - 80)
    assert outline.geometry().x() < first.x() and outline.geometry().y() > first.y()
    mouse(loaded, "button_release_event", centre - 80)
    assert outline.isHidden()


def test_a_box_cannot_be_dropped_off_the_figure(loaded):
    loaded.add_zoom_box()
    loaded.refresh()
    centre = zoom_box(loaded).get_points().mean(axis=0)
    mouse(loaded, "button_press_event", centre)
    mouse(loaded, "button_release_event", centre + (3000, -3000))
    loaded.refresh()
    assert "fora da figura" not in loaded.messages_text()
    box = zoom_box(loaded)
    figure = loaded.preview.figure.bbox
    assert box.x1 <= figure.x1 and box.y0 >= figure.y0
