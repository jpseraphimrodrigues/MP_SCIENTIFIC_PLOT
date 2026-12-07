import numpy as np
import pandas as pd
import pytest

from scientific_plot_studio.models import AxisSpec, FigureSpec, LayerSpec, PanelSpec
from scientific_plot_studio.rendering import render

DATA = {"s1": pd.DataFrame({"h": [0, 1, 2, 3], "v": [1.0, np.nan, 3.0, 4.0]})}


def figure_with(*layers, **panel):
    return FigureSpec(title="T", panels=[PanelSpec(layers=list(layers), **panel)])


def line(**changes):
    return LayerSpec(**{"id": "a", "kind": "line", "source": "s1", "x": "h", "y": "v", **changes})


def test_line_keeps_values_and_gaps():
    figure, diagnostics = render(figure_with(line(label="PV1"), y_axis=AxisSpec(label="V")), DATA)
    ax = figure.axes[0]
    np.testing.assert_array_equal(ax.lines[0].get_ydata(), [1.0, np.nan, 3.0, 4.0])
    assert ax.get_ylabel() == "V"
    assert [t.get_text() for t in ax.get_legend().get_texts()] == ["PV1"]
    assert not [d for d in diagnostics if d.level == "error"]


def test_missing_column_is_reported_and_other_layers_still_draw():
    figure, diagnostics = render(figure_with(line(), line(id="b", y="nope")), DATA)
    assert len(figure.axes[0].lines) == 1
    assert any(d.level == "error" and "nope" in d.message for d in diagnostics)


def test_hidden_layer_is_not_drawn():
    figure, _ = render(figure_with(line(visible=False)), DATA)
    assert not figure.axes[0].lines


def errors(diagnostics):
    return [d.message for d in diagnostics if d.level == "error"]


def test_area_stops_at_baseline_and_does_not_bridge_gaps():
    figure, _ = render(figure_with(line(kind="area", baseline=0.5)), DATA)
    paths = figure.axes[0].collections[0].get_paths()
    vertices = np.concatenate([p.vertices for p in paths])
    assert 1.0 not in vertices[:, 0]  # x of the missing sample
    assert vertices[:, 1].min() == 0.5


def test_bar_heights_and_width_follow_x_spacing():
    figure, _ = render(figure_with(line(kind="bar", bar_width=0.5)), DATA)
    bars = figure.axes[0].patches
    assert [b.get_height() for b in bars if np.isfinite(b.get_height())] == [1.0, 3.0, 4.0]
    assert bars[0].get_width() == 0.5


def test_scatter_and_draw_order():
    layers = [line(), line(id="b", kind="area"), line(id="c", kind="scatter")]
    figure, _ = render(figure_with(*layers), DATA)
    ax = figure.axes[0]
    area, points = ax.collections
    assert area.get_zorder() < ax.lines[0].get_zorder()
    assert len(points.get_offsets()) >= 3


def test_unordered_and_repeated_x_are_warned_not_sorted():
    data = {"s1": pd.DataFrame({"h": [2, 1, 1], "v": [1.0, 2.0, 3.0]})}
    figure, diagnostics = render(figure_with(line()), data)
    assert figure.axes[0].lines[0].get_xdata().tolist() == [2, 1, 1]
    messages = " ".join(d.message for d in diagnostics)
    assert "fora de ordem" in messages and "repetidos" in messages


def test_repeated_text_x_is_blocked_instead_of_merged():
    data = {"s1": pd.DataFrame({"h": ["a", "a"], "v": [1.0, 2.0]})}
    _, diagnostics = render(figure_with(line()), data)
    assert errors(diagnostics)


def test_text_and_numeric_x_cannot_share_the_axis():
    data = {**DATA, "s2": pd.DataFrame({"h": ["a", "b"], "v": [1.0, 2.0]})}
    _, diagnostics = render(figure_with(line(), line(id="b", source="s2")), data)
    assert errors(diagnostics)


def test_different_declared_units_are_warned():
    data = {"s1": DATA["s1"].assign(p=[1, 2, 3, 4])}
    units = {"s1": {"v": "pu", "p": "kW"}}
    _, diagnostics = render(figure_with(line(), line(id="b", y="p")), data, units=units)
    assert any("unidades" in d.message for d in diagnostics)


def test_legend_label_starting_with_underscore_is_kept():
    figure, _ = render(figure_with(line(label="_interno")), DATA)
    texts = [t.get_text() for t in figure.axes[0].get_legend().get_texts()]
    assert texts == ["_interno"]


@pytest.mark.parametrize("location", ["outside right", "outside bottom"])
def test_outside_legend_is_not_clipped(location):
    spec = figure_with(line(label="uma legenda bem comprida"), legend_location=location)
    figure, _ = render(spec, DATA)
    figure.draw_without_rendering()
    box = figure.axes[0].get_legend().get_window_extent()
    assert figure.bbox.x0 <= box.x0 and box.x1 <= figure.bbox.x1
    assert figure.bbox.y0 <= box.y0 and box.y1 <= figure.bbox.y1


@pytest.mark.parametrize("kind", ["line", "scatter", "bar", "area"])
@pytest.mark.parametrize(
    "x",
    [
        [0.0, np.nan, 2.0, 3.0],
        pd.to_datetime(["2022-01-01", None, "2022-01-03", "2022-01-04"]),
        ["a", "b", "c", "d"],
    ],
    ids=["number", "date", "text"],
)
def test_every_kind_draws_with_every_x_type_and_bad_values(kind, x):
    data = {"s1": pd.DataFrame({"h": x, "v": [1.0, np.inf, np.nan, -2.0]})}
    figure, diagnostics = render(figure_with(line(kind=kind)), data)
    figure.draw_without_rendering()
    assert not errors(diagnostics)
