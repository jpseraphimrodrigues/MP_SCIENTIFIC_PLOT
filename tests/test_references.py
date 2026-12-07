"""Acceptance for stage 2: R01–R03 and the main panel of R04/R08, from the example projects."""

import numpy as np
import pytest
from conftest import FIXTURES

from scientific_plot_studio.data import load_tables
from scientific_plot_studio.persistence import load_project, save_project
from scientific_plot_studio.rendering import export_figure, render

EXAMPLES = ["r01", "r02", "r03", "r04", "r08"]


def load(name):
    project = load_project(FIXTURES / f"{name}_sintetico.splot.json")
    tables, messages = load_tables(project)
    assert not messages
    figure, diagnostics = render(project.figure, tables)
    assert not diagnostics
    return project, tables["s1"], figure


@pytest.mark.parametrize("name", EXAMPLES)
def test_reopens_exports_and_nothing_is_cut(name, tmp_path):
    project, table, figure = load(name)
    save_project(project, tmp_path / "copy.splot.json")
    assert load_project(tmp_path / "copy.splot.json") == project
    export_figure(project.figure, {"s1": table}, tmp_path / "f.pdf")
    figure.draw_without_rendering()
    for artist in [a.get_legend() for a in figure.axes] + [a.yaxis.label for a in figure.axes]:
        if artist is not None and artist.get_window_extent().width:
            box = artist.get_window_extent()
            assert box.x0 >= -1 and box.x1 <= figure.bbox.x1 + 1


def test_g01_six_series_and_three_references():
    _, table, figure = load("r01")
    lines = figure.axes[0].lines
    assert len(lines) == 9
    for index, series in enumerate(lines[:6], start=1):
        np.testing.assert_array_equal(series.get_ydata(), table[f"PV{index}"])
    assert [line.get_ydata()[0] for line in lines[6:]] == [1.05, 0.93, 0.90]
    assert [line.get_linestyle() for line in lines[6:]] == ["--", "--", ":"]


def test_g02_envelope_between_the_curves():
    _, table, figure = load("r02")
    area = figure.axes[0].collections[0]
    ys = area.get_paths()[0].vertices[:, 1]
    assert (ys.min(), ys.max()) == (table["Vmin"].min(), table["Vmax"].max())
    assert area.get_hatch() == "//"


def test_g03_two_scales_one_legend():
    _, _, figure = load("r03")
    left, right = figure.axes
    assert left.get_ylim() == (0, 1000) and right.get_ylim() == (0, 1.05)
    assert [t.get_text() for t in right.get_legend().get_texts()] == [
        "Irradiância [W/m²]",
        "Curva de PV [pu]",
    ]


def test_g04_main_panel_stack_bases_and_draw_order():
    _, table, figure = load("r04")
    ax = figure.axes[0]
    expected = np.zeros(24)
    for container, column in zip(
        ax.containers, ["injetada", "descarga", "carga", "corte"], strict=True
    ):
        np.testing.assert_allclose([p.get_y() for p in container], expected)
        np.testing.assert_allclose([p.get_height() for p in container], table[column])
        expected = expected + table[column].to_numpy()
    assert ax.lines[0].get_zorder() > ax.containers[0][0].get_zorder()


def test_g08_signed_bars_keep_their_sign():
    _, table, figure = load("r08")
    heights = [p.get_height() for p in figure.axes[0].containers[0]]
    np.testing.assert_allclose(heights, table["bess"])
    assert min(heights) < 0 < max(heights)
