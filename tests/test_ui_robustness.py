"""U04 (keyboard) and the other robustness items of stage 5."""

import shutil

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QAbstractButton, QLabel, QMessageBox, QWidget
from ui_helpers import add_csv, add_lines, drawn_lines

from scientific_plot_studio import app
from scientific_plot_studio.data import read_table
from scientific_plot_studio.models import ImportOptions, TransformSpec


def mnemonic(text):
    return QKeySequence.mnemonic(text).toString()


def test_widget_shortcuts_do_not_steal_the_menus(window):
    menus = {mnemonic(action.text()) for action in window.menuBar().actions()}
    assert "" not in menus and len(menus) == len(window.menuBar().actions())
    clashes = [
        widget.text()
        for kind in (QLabel, QAbstractButton)
        for widget in window.findChildren(kind)
        if mnemonic(widget.text()) in menus - {""}
    ]
    assert not clashes


def test_a_figure_can_be_made_and_exported_with_the_keyboard(window, csv_path, qtbot, monkeypatch):
    add_csv(window, csv_path)
    window.activateWindow()
    window.x_combo.setCurrentIndex(window.x_combo.findData("hora"))
    window.columns.setFocus()
    qtbot.keyClick(window.columns, Qt.Key.Key_Home)
    qtbot.keyClick(window.columns, Qt.Key.Key_Down)  # from "hora" to "PV1"
    window.add_button.setFocus()
    qtbot.keyClick(window.add_button, Qt.Key.Key_Space)
    assert [layer.y for layer in window.panel.layers] == ["PV1"]

    qtbot.keyClick(window, Qt.Key.Key_3, Qt.KeyboardModifier.ControlModifier)
    assert window.inspectors.currentIndex() == 2
    qtbot.keyClick(window, Qt.Key.Key_1, Qt.KeyboardModifier.ControlModifier)
    assert window.inspectors.currentIndex() == 0

    window.layer_list.setFocus()
    qtbot.keyClick(window.layer_list, Qt.Key.Key_Space)  # hide
    assert not window.panel.layers[0].visible

    asked = []  # the file dialog itself is Qt's, already operable by keyboard
    monkeypatch.setattr(window, "_ask_target", lambda *a: asked.append(a[0]) or "")
    qtbot.keyClick(window, Qt.Key.Key_E, Qt.KeyboardModifier.ControlModifier)
    assert asked == ["Exportar figura"]


def test_every_control_can_receive_the_keyboard_focus(window):
    unreachable = [
        type(widget).__name__
        for widget in window.centralWidget().findChildren(QWidget)
        if isinstance(widget, QAbstractButton)
        and widget.isVisible()
        and not widget.focusPolicy() & Qt.FocusPolicy.TabFocus
        and widget.parent() is not window.navigation  # zoom and pan only change the view
    ]
    assert not unreachable


def test_zoom_toolbar_speaks_portuguese(window):
    tips = [action.toolTip() for action in window.navigation.actions() if action.toolTip()]
    assert tips[0] == "Voltar à vista original"
    assert not any("Reset" in tip or "Pan " in tip or "Zoom to" in tip for tip in tips)


def test_leading_zeros_are_not_lost_in_silence(tmp_path):
    path = tmp_path / "a.csv"
    path.write_text("codigo;v\n007;0,5\n010;0\n", encoding="utf-8")
    table = read_table(path, ImportOptions(sep=";", decimal=","))
    assert any("codigo" in w and "zero à esquerda" in w for w in table.warnings)
    assert not any("'v'" in w for w in table.warnings)


def test_derived_columns_come_back_when_a_missing_file_is_found(window, csv_path, tmp_path):
    add_csv(window, csv_path)
    source = window.project.sources[0].id
    window.add_transform(
        TransformSpec(id="t", op="scale", source=source, columns=["PV1"], output="dobro", factor=2)
    )
    add_lines(window, "dobro")
    assert window.save_to(tmp_path / "p.splot.json")
    moved = shutil.move(csv_path, tmp_path / "outro.csv")
    window.new_project()
    window.open_project(tmp_path / "p.splot.json")
    assert "não foi possível carregar" in window.messages_text()
    assert "entrada ausente" in window.messages_text()
    window.relocate_source(source, moved)
    window.refresh()
    assert len(drawn_lines(window)) == 1


def test_unexpected_errors_are_shown_to_the_user(monkeypatch):
    shown = []
    monkeypatch.setattr(QMessageBox, "critical", lambda parent, title, text: shown.append(text))
    try:
        raise RuntimeError("algo quebrou")
    except RuntimeError as error:
        app.report_unexpected(type(error), error, error.__traceback__)
    assert "algo quebrou" in shown[0] and "Salve" in shown[0]
