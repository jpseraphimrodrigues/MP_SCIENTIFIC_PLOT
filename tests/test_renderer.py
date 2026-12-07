import numpy as np
import pandas as pd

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
