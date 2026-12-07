"""Acceptance for stages 2 and 3: every reference except R07, from the example projects."""

import numpy as np
import pytest
from conftest import FIXTURES
from matplotlib.backends.backend_agg import FigureCanvasAgg

from scientific_plot_studio.data import load_tables
from scientific_plot_studio.persistence import load_project, save_project
from scientific_plot_studio.rendering import export_figure, render

EXAMPLES = ["r01", "r02", "r03", "r04", "r05", "r06", "r08", "r09"]


def load(name):
    project = load_project(FIXTURES / f"{name}_sintetico.splot.json")
    tables, messages = load_tables(project)
    assert not messages
    figure, diagnostics = render(project.figure, tables)
    assert not diagnostics
    return project, tables["s1"], figure


def text_boxes(figure):
    """Every text-bearing element as (name, bounding box) after layout."""
    renderer = figure.canvas.get_renderer()
    found = []

    def add(name, artist):
        if artist is not None and artist.get_visible():
            found.append((name, artist.get_window_extent(renderer)))

    if figure.get_suptitle():
        add("título geral", figure._suptitle)
    for legend in figure.legends:
        add("legenda global", legend)
    for number, ax in enumerate(figure.axes):
        for kind, artist in (("título", ax.title), ("x", ax.xaxis.label), ("y", ax.yaxis.label)):
            if artist.get_text():
                add(f"{kind} {number}", artist)
        add(f"legenda {number}", ax.get_legend())
        for index, text in enumerate(ax.texts):
            add(f"anotação {number}.{index}", text)
        for name, axis, interval in (
            ("x", ax.xaxis, ax.get_xlim()),
            ("y", ax.yaxis, ax.get_ylim()),
        ):
            low, high = sorted(interval)
            for tick in axis.get_major_ticks():
                if not low <= tick.get_loc() <= high:
                    continue
                for label in (tick.label1, tick.label2):
                    if label.get_text():
                        add(f"marca {name} {number} {label.get_text()}", label)
    return found


@pytest.mark.parametrize("name", EXAMPLES)
def test_no_text_is_cut_or_overlapped(name):
    _, _, figure = load(name)
    figure.set_dpi(100)
    FigureCanvasAgg(figure).draw()
    boxes = text_boxes(figure)
    cut = [
        label
        for label, box in boxes
        if box.x0 < -1 or box.y0 < -1 or box.x1 > figure.bbox.x1 + 1 or box.y1 > figure.bbox.y1 + 1
    ]
    assert not cut
    overlapping = [
        (a, b)
        for i, (a, first) in enumerate(boxes)
        for b, second in boxes[i + 1 :]
        if first.shrunk(0.95, 0.9).overlaps(second.shrunk(0.95, 0.9))
        # the corner ticks of the two axes of one panel always touch
        and not (
            a.startswith("marca")
            and b.startswith("marca")
            and a.split()[2] == b.split()[2]
            and a.split()[1] != b.split()[1]
        )
    ]
    assert not overlapping


@pytest.mark.parametrize("name", EXAMPLES)
def test_reopens_and_exports(name, tmp_path):
    project, table, _ = load(name)
    save_project(project, tmp_path / "copy.splot.json")
    assert load_project(tmp_path / "copy.splot.json") == project
    assert not export_figure(project.figure, {"s1": table}, tmp_path / "f.pdf")


def test_g04_two_panels_share_x_and_summary_integrates_power():
    _, table, figure = load("r04")
    main, storage = figure.axes
    assert main.get_shared_x_axes().joined(main, storage)
    assert main.get_position().height > 2 * storage.get_position().height
    text = main.texts[0].get_text()
    assert f"FV disponível: {table['disponivel'].sum():.0f} kWh" in text  # 1 h per sample


def test_g05_four_panels_independent_y_and_ticks_only_at_the_bottom():
    _, _, figure = load("r05")
    assert len(figure.axes) == 4
    assert len({ax.get_ylim() for ax in figure.axes}) == 4
    assert [any(t.get_visible() for t in ax.get_xticklabels()) for ax in figure.axes] == [
        False,
        False,
        False,
        True,
    ]


def test_g06_six_units_remapped_with_one_legend():
    _, table, figure = load("r06")
    for number, ax in enumerate(figure.axes, start=1):
        np.testing.assert_array_equal(ax.lines[0].get_ydata(), table[f"disponivel_{number}"])
        assert ax.get_title().startswith(f"PV{number} ")
    assert len(figure.legends) == 1 and len(figure.legends[0].get_texts()) == 6


def test_g09_ramp_references_and_four_panels():
    _, _, figure = load("r09")
    assert len(figure.axes) == 4
    levels = {line.get_ydata()[0] for line in figure.axes[1].lines[-2:]}
    assert levels == {0.005, -0.005}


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
    assert len(figure.axes) == 6
    for number, ax in enumerate(figure.axes, start=1):
        heights = [patch.get_height() for patch in ax.containers[0]]
        np.testing.assert_allclose(heights, table[f"bess_{number}"])
        assert min(heights) < 0 < max(heights)
