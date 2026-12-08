"""Interface V2: docks, saved layout, explorer, inspector sections, menus and small screens."""

import pytest
from matplotlib.backend_bases import MouseEvent
from PySide6.QtCore import QSettings, Qt
from PySide6.QtWidgets import QApplication, QDockWidget
from ui_helpers import add_csv, add_lines

from scientific_plot_studio.ui import theme
from scientific_plot_studio.ui.main_window import MainWindow


@pytest.fixture
def loaded(window, csv_path):
    add_csv(window, csv_path)
    add_lines(window, "PV1")
    return window


def docks(window):
    return {d.objectName(): d for d in window.findChildren(QDockWidget)}


def test_the_panels_are_docks_that_can_be_restored(loaded):
    assert set(docks(loaded)) == {"dock_data", "dock_properties", "dock_layers"}
    data = docks(loaded)["dock_data"]
    loaded.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, data)
    loaded.panel_toggles["layers"].trigger()
    loaded.restore_default_layout()
    assert loaded.dockWidgetArea(data) == Qt.DockWidgetArea.LeftDockWidgetArea
    assert all(action.isChecked() for action in loaded.panel_toggles.values())


def test_the_layout_is_remembered_between_sessions(qtbot, qapp, tmp_path):
    before = QApplication.organizationName()
    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(tmp_path))
    QApplication.setOrganizationName("splot-test")
    try:
        first = MainWindow()
        qtbot.addWidget(first)
        first.panel_toggles["properties"].trigger()
        first.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, first.docks["data"])
        first.close()
        second = MainWindow()
        qtbot.addWidget(second)
        assert second.dockWidgetArea(second.docks["data"]) == Qt.DockWidgetArea.RightDockWidgetArea
        assert not second.panel_toggles["properties"].isChecked()
        assert second.inspectors.isHidden() and second.panel_toggles["data"].isChecked()
    finally:
        QApplication.setOrganizationName(before)
        QSettings.setDefaultFormat(QSettings.Format.NativeFormat)


def test_focus_mode_hides_the_panels_and_brings_back_the_previous_ones(loaded):
    loaded.panel_toggles["layers"].trigger()  # already closed by the user
    loaded.focus_action.trigger()
    assert not any(action.isChecked() for action in loaded.panel_toggles.values())
    loaded.focus_action.trigger()
    shown = {name: a.isChecked() for name, a in loaded.panel_toggles.items()}
    assert shown == {"data": True, "layers": False, "properties": True}


def test_the_explorer_counts_rows_and_offers_actions_on_columns(window, csv_path):
    add_csv(window, csv_path)
    assert window.source_summary.text() == "24 linha(s) · 7 coluna(s)"
    actions = {a.text(): a for a in window.columns.actions()}
    window.columns.setCurrentRow(2)
    window.columns.item(2).setSelected(True)
    actions["Usar como eixo X"].trigger()
    assert window.x_combo.currentData() == "PV2"
    window.x_combo.setCurrentIndex(window.x_combo.findData("hora"))
    actions["Adicionar ao eixo Y direito"].trigger()
    layer = window.panel.layers[-1]
    assert (layer.y, layer.axis) == ("PV2", "right")


def test_the_inspector_is_grouped_and_rare_options_stay_closed(loaded):
    inspector = loaded.layer_inspector
    titles = {name: header.isHidden() for name, header in inspector.headers.items()}
    assert titles == {"Dados": False, "Aparência": False, "Avançado": False, "Filtros": False}
    assert not inspector.color.isHidden() and inspector.zorder.isHidden()
    inspector.headers["Avançado"].click()
    assert not inspector.zorder.isHidden()
    inspector.headers["Aparência"].click()
    assert inspector.color.isHidden()
    inspector.headers["Aparência"].click()


def test_sections_without_a_field_for_the_kind_disappear(loaded):
    loaded.kind_combo.setCurrentIndex(loaded.kind_combo.findData("hline"))
    loaded.add_button.click()
    assert loaded.layer_inspector.headers["Filtros"].isHidden()
    assert loaded.layer_inspector.filter_list.isHidden()


def test_a_layer_with_filters_shows_them_without_being_asked(loaded):
    inspector = loaded.layer_inspector
    assert inspector.filter_list.isHidden()
    inspector.headers["Filtros"].click()
    inspector.filter_column.setCurrentIndex(inspector.filter_column.findData("hora"))
    inspector.filter_value.setCurrentText("3")
    inspector.add_filter_button.click()
    loaded.add_button.click()  # selects another layer
    loaded.layer_list.setCurrentRow(0)
    assert not inspector.filter_list.isHidden()


def test_line_styles_hatches_and_colours_are_shown_as_samples(loaded):
    inspector = loaded.layer_inspector
    assert not inspector.linestyle.itemIcon(1).isNull()
    assert not inspector.hatch.itemIcon(inspector.hatch.findText("//")).isNull()
    assert not inspector.color.icon().isNull() and inspector.color.text().startswith("#")
    assert inspector.linewidth.suffix() == " pt"


def test_the_graph_and_help_menus(loaded):
    menus = {a.text().replace("&", ""): a.menu() for a in loaded.menuBar().actions()}
    assert {"Arquivo", "Editar", "Dados", "Gráfico", "Visualizar", "Ajuda"} == set(menus)
    graph = {a.text().replace("&", ""): a for a in menus["Gráfico"].actions()}
    assert {"Adicionar camada(s)", "Criar caixa de zoom", "Painel"} <= set(graph)
    assert graph["Painel"].menu().actions()
    graph["Duplicar camada"].trigger()
    assert len(loaded.panel.layers) == 2


def test_right_click_on_empty_axes_offers_the_axis_properties(loaded, monkeypatch):
    asked = []
    monkeypatch.setattr(loaded, "ask_axes_action", asked.append)
    canvas = loaded.preview.canvas
    canvas.draw()
    ax = loaded.preview.figure.axes[0]
    point = ax.transAxes.transform((0.5, 0.05))
    for name in ("button_press_event", "button_release_event"):
        canvas.callbacks.process(name, MouseEvent(name, canvas, *point, button=3))
    assert asked == [loaded.panel.id]


def test_the_window_fits_small_screens_and_keeps_the_figure_wide(loaded, qtbot):
    loaded.resize(1366, 768)
    loaded.show()
    qtbot.waitUntil(lambda: loaded.preview.width() >= 0.55 * 1366)
    smallest = loaded.minimumSizeHint()
    assert smallest.width() <= 1000 and smallest.height() <= 560, smallest  # 125 % on 1366×768


@pytest.mark.parametrize("kind", ["line", "bar", "scatter", "area", "text", "zoom", "hline"])
def test_the_inspector_never_needs_to_scroll_sideways(loaded, qtbot, restore, kind):
    theme.apply(restore, "light")  # widths depend on the style the user actually gets
    loaded.resize(1280, 720)
    if kind in ("bar", "scatter", "area"):
        add_lines(loaded, "PV2", kind=kind)
    elif kind != "line":
        loaded.kind_combo.setCurrentIndex(loaded.kind_combo.findData(kind))
        loaded.add_button.click()
    for header in loaded.layer_inspector.headers.values():
        if not header.isChecked() and not header.isHidden():
            header.click()
    for index in range(loaded.inspectors.count()):
        loaded.inspectors.setCurrentIndex(index)
        area = loaded.inspectors.widget(index)
        qtbot.wait(10)
        overflow = area.horizontalScrollBar().maximum()
        assert overflow == 0, (loaded.inspectors.tabText(index), overflow)


def test_several_layers_are_visible_in_the_default_layout(csv_path, qtbot, restore):
    theme.apply(restore, "light")  # before the window, as the application does
    shown = MainWindow()
    qtbot.addWidget(shown)
    shown.confirm_discard = lambda: True
    shown.resize(1366, 768)
    shown.show()
    add_csv(shown, csv_path)
    add_lines(shown, "PV1", "PV2", "PV3", "PV4")
    row = shown.layer_list.sizeHintForRow(0)
    qtbot.waitUntil(lambda: shown.layer_list.viewport().height() >= 4 * row)


def test_everything_on_the_toolbar_is_also_reachable_from_a_menu(loaded):
    def offered(menu):
        for action in menu.actions():
            yield action.text().replace("&", "").rstrip("…")
            if action.menu():
                yield from offered(action.menu())

    in_menus = {text for top in loaded.menuBar().actions() for text in offered(top.menu())}
    on_toolbar = {
        action.text().replace("&", "").rstrip("…")
        for action in loaded.main_toolbar.actions()
        if action.text()
    }
    assert not on_toolbar - in_menus


def test_the_inspector_sections_open_from_the_keyboard(loaded, qtbot):
    header = loaded.layer_inspector.headers["Avançado"]
    assert header.focusPolicy() & Qt.FocusPolicy.TabFocus
    qtbot.keyClick(header, Qt.Key.Key_Space)
    assert not loaded.layer_inspector.zorder.isHidden()


def test_the_figure_tab_only_offers_what_the_grid_can_use(loaded):
    inspector = loaded.figure_inspector
    fields = ("row_heights", "col_widths", "share_x", "hide_inner_labels", "global_legend_columns")

    def shown():
        return {name for name in fields if not getattr(inspector, name).isHidden()}

    assert shown() == set()
    inspector.rows.setValue(2)
    assert shown() == {"row_heights", "share_x", "hide_inner_labels"}
    inspector.global_legend.setCurrentIndex(inspector.global_legend.findData("bottom"))
    assert "global_legend_columns" in shown()


def test_the_panel_tab_hides_options_without_effect(loaded):
    inspector = loaded.panel_inspector
    assert inspector.group_bars.isHidden() and not inspector.date_format.isHidden()
    add_lines(loaded, "PV2", kind="bar")
    assert not inspector.group_bars.isHidden()
    loaded.remove_layer()
    assert inspector.group_bars.isHidden()
    inspector.axis.setCurrentIndex(inspector.axis.findData("y_axis"))
    assert inspector.date_format.isHidden()


def test_a_hidden_legend_has_no_position_to_choose(loaded):
    inspector = loaded.legend_inspector
    assert not inspector.location.isHidden()
    inspector.show_legend.setChecked(False)
    assert inspector.location.isHidden() and inspector.columns.isHidden()


# other systems have wider or taller fonts than the machine that wrote the layout


@pytest.mark.parametrize("points", [9, 11, 13])
def test_the_default_layout_holds_with_larger_fonts(csv_path, qtbot, restore, points):
    font = restore.font()
    font.setPointSize(points)
    restore.setFont(font)
    theme.apply(restore, "light")
    shown = MainWindow()
    qtbot.addWidget(shown)
    shown.confirm_discard = lambda: True  # a failing assert must not leave a dialog waiting
    shown.resize(1280, 720)
    shown.show()
    add_csv(shown, csv_path)
    add_lines(shown, "PV1")
    for header in shown.layer_inspector.headers.values():
        if not header.isChecked() and not header.isHidden():
            header.click()
    for index in range(shown.inspectors.count()):
        shown.inspectors.setCurrentIndex(index)
        qtbot.wait(10)
        overflow = shown.inspectors.widget(index).horizontalScrollBar().maximum()
        assert overflow == 0, (shown.inspectors.tabText(index), overflow)
    row = shown.layer_list.sizeHintForRow(0)
    room = (shown.bottom.height(), shown.layer_list.viewport().height(), row)
    assert room[0] <= 150 and room[1] >= 2.5 * row, room
