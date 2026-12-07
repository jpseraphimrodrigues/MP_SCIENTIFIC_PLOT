"""Window shell: no duplicate toolbar, view icons, collapsible panels, compact layer list."""

import pytest
from PySide6.QtWidgets import QToolBar, QToolButton
from ui_helpers import add_csv, add_lines


@pytest.fixture
def shown(window, csv_path):
    add_csv(window, csv_path)
    add_lines(window, "PV1", "PV2")
    window.resize(1280, 720)
    window.show()
    return window


def test_the_menu_actions_are_not_repeated_in_a_toolbar(window):
    texts = {action.text() for bar in window.findChildren(QToolBar) for action in bar.actions()}
    assert not [t for t in texts if "Abrir" in t or "Salvar" in t or "Desfazer" in t]


def test_view_modes_are_icons_at_the_menu_corner(window):
    corner = window.menuBar().cornerWidget()
    for action in [*window.view_actions.values(), *window.panel_toggles.values()]:
        assert action in corner.actions()
        assert not action.icon().isNull() and action.toolTip()


def test_data_and_properties_panels_collapse_and_give_room_to_the_figure(shown, qtbot):
    width = shown.preview.width()
    shown.panel_toggles["data"].trigger()
    shown.panel_toggles["properties"].trigger()
    assert shown.data_panel.isHidden() and shown.inspectors.isHidden()
    qtbot.waitUntil(lambda: shown.preview.width() > width + 300)
    shown.panel_toggles["data"].trigger()
    assert not shown.data_panel.isHidden()


def test_changing_the_view_keeps_collapsed_panels_collapsed(shown):
    shown.panel_toggles["properties"].trigger()
    shown.panel_toggles["layers"].trigger()
    shown.set_view("data")
    shown.set_view("graph")
    assert shown.inspectors.isHidden() and shown.bottom.isHidden()


def test_asking_for_properties_opens_them_but_annotating_does_not(shown):
    shown.panel_toggles["properties"].trigger()
    layer = shown.panel.layers[0]
    shown.annotate_point(layer, 3, (3.0, 1.0), (0.2, 0.5))
    assert shown.inspectors.isHidden()
    shown.show_inspector(1)
    assert not shown.inspectors.isHidden() and shown.panel_toggles["properties"].isChecked()


def test_warnings_reopen_the_bottom_area(shown):
    shown.panel_toggles["layers"].trigger()
    shown.show_messages()
    assert not shown.bottom.isHidden() and shown.bottom.currentWidget() is shown.messages


def test_layer_commands_are_small_icons_with_names(shown):
    buttons = shown._layer_buttons
    assert len(buttons) == 4
    for button in buttons:
        assert isinstance(button, QToolButton) and not button.text()
        assert not button.icon().isNull() and button.toolTip() and button.accessibleName()


def test_the_layer_area_is_small(shown, qtbot):
    qtbot.waitUntil(lambda: shown.bottom.height() <= 150)
    assert shown.preview.height() >= 420
