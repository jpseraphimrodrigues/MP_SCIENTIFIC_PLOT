"""Interface V2: tokens, themes, toolbar and empty states. The figure never follows the theme."""

import pytest
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication, QToolBar
from ui_helpers import add_csv, add_lines

from scientific_plot_studio.persistence import load_project
from scientific_plot_studio.rendering import export_figure
from scientific_plot_studio.ui import theme


def luminance(color: str) -> float:
    channels = QColor(color).getRgbF()[:3]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


@pytest.mark.parametrize("name", ["light", "dark"])
def test_text_contrast_is_enough_on_every_surface(name):
    tokens = theme.TOKENS[name]
    for text in ("text", "muted", "error"):
        for surface in ("window", "panel", "field", "toolbar"):
            light, dark = sorted(map(luminance, (tokens[text], tokens[surface])), reverse=True)
            assert (light + 0.05) / (dark + 0.05) >= 4.5, (text, surface)
    light, dark = sorted(map(luminance, (tokens["text"], tokens["selection"])), reverse=True)
    assert (light + 0.05) / (dark + 0.05) >= 4.5


def window_colour():
    return QApplication.palette().color(QPalette.ColorRole.Window).name()


def test_choosing_a_theme_repaints_the_interface_and_its_icons(restore, window):
    window.set_theme("light")
    light = window.main_toolbar.actions()[0].icon().pixmap(20, 20).toImage()
    assert window_colour() == theme.TOKENS["light"]["panel"].lower()
    window.set_theme("dark")
    assert window_colour() == theme.TOKENS["dark"]["panel"].lower()
    assert window.main_toolbar.actions()[0].icon().pixmap(20, 20).toImage() != light
    assert window.theme_actions["dark"].isChecked()
    window.set_theme("system")
    assert theme.current in ("light", "dark")


def test_the_theme_does_not_change_the_exported_figure(restore, tmp_path, window):
    from pathlib import Path

    project = load_project(Path(__file__).parent / "fixtures" / "r01_sintetico.splot.json")
    from scientific_plot_studio.data import load_data

    tables, units, _ = load_data(project)
    images = []
    for name in ("light", "dark"):
        window.set_theme(name)
        export_figure(project.figure, tables, tmp_path / f"{name}.png", units=units)
        images.append((tmp_path / f"{name}.png").read_bytes())
    assert images[0] == images[1]


def test_the_toolbar_groups_the_frequent_actions_with_icons_and_shortcuts(window):
    actions = [a for a in window.main_toolbar.actions() if not a.isSeparator() and a.text()]
    texts = " ".join(a.text().replace("&", "") for a in actions)
    for expected in ("Abrir CSV", "Salvar", "Desfazer", "Refazer", "Exportar", "caixa de zoom"):
        assert expected in texts
    for action in actions:
        assert not action.icon().isNull(), action.text()
    assert "Ctrl+S" in next(a for a in actions if a.text() == "&Salvar").toolTip()
    assert window.findChildren(QToolBar)


def test_an_empty_project_invites_to_open_a_csv(window, csv_path):
    assert not window.preview.placeholder.isHidden() and window.preview.canvas.isHidden()
    assert window.preview.open_button.text() == "Abrir CSV…"
    add_csv(window, csv_path)
    window.refresh()
    assert window.preview.open_button.isHidden()  # now it asks for columns
    add_lines(window, "PV1")
    assert window.preview.placeholder.isHidden() and not window.preview.canvas.isHidden()


def test_without_a_selection_the_inspector_shows_a_hint_not_dead_fields(window, csv_path):
    inspector = window.layer_inspector
    assert not inspector.hint.isHidden() and inspector.label.isHidden()
    add_csv(window, csv_path)
    add_lines(window, "PV1")
    assert inspector.hint.isHidden() and not inspector.label.isHidden()


def test_columns_can_be_searched_without_losing_the_selection(window, csv_path):
    add_csv(window, csv_path)
    items = [window.columns.item(i) for i in range(window.columns.count())]
    items[1].setSelected(True)
    window.column_search.setText("pv2")
    assert [not item.isHidden() for item in items].count(True) == 1
    window.column_search.setText("")
    assert not any(item.isHidden() for item in items) and items[1].isSelected()


def test_drop_targets_appear_only_while_dragging(window, csv_path, monkeypatch):
    from PySide6.QtWidgets import QListWidget

    add_csv(window, csv_path)
    assert window.drop_zones.isHidden()
    seen = []
    monkeypatch.setattr(
        QListWidget, "startDrag", lambda *_: seen.append(window.drop_zones.isHidden())
    )
    window.columns.startDrag(None)
    assert seen == [False] and window.drop_zones.isHidden()


def test_the_status_bar_reports_rows_warnings_and_preview_scale(window, csv_path):
    add_csv(window, csv_path)
    add_lines(window, "PV1")
    assert "24 linha(s)" in window.status_rows.text()
    assert "aviso" in window.status_rows.text()
    assert window.status_zoom.text().endswith("%")
