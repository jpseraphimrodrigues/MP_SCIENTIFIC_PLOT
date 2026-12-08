"""A tick label must say where the tick is: chosen decimal places never round it elsewhere."""

import pandas as pd
import pytest
from matplotlib.backends.backend_agg import FigureCanvasAgg

from scientific_plot_studio.models import AxisSpec, FigureSpec, LayerSpec, PanelSpec
from scientific_plot_studio.rendering import render


def y_axis(values, axis: AxisSpec, height: float = 4.0):
    data = {"s": pd.DataFrame({"h": range(len(values)), "v": values})}
    line = LayerSpec(id="v", kind="line", source="s", x="h", y="v")
    spec = FigureSpec(height_in=height, panels=[PanelSpec(y_axis=axis, layers=[line])])
    figure, diagnostics = render(spec, data)
    FigureCanvasAgg(figure).draw()
    ax = figure.axes[0]
    low, high = ax.get_ylim()
    ticks = [
        (float(position), label.get_text())
        for position, label in zip(ax.get_yticks(), ax.get_yticklabels(), strict=True)
        if low <= position <= high
    ]
    return ticks, diagnostics


def assert_truthful(ticks):
    assert len(ticks) >= 2
    for position, text in ticks:
        assert float(text) == pytest.approx(position, rel=1e-9, abs=1e-12), (position, text)


@pytest.mark.parametrize("height", [2.5, 3.0, 4.0, 6.0])
@pytest.mark.parametrize("decimals", [0, 1, 2, 3])
def test_automatic_ticks_fit_the_chosen_decimals(height, decimals):
    axis = AxisSpec(min=0.92, max=1.08, decimals=decimals)
    ticks, diagnostics = y_axis([0.93, 1.05], axis, height)
    assert_truthful(ticks)
    fits = decimals >= 2  # 0.16 of range has room for ticks with the chosen format
    assert bool(diagnostics) != fits
    if fits:
        assert all(len(text.split(".")[1]) == decimals for _, text in ticks)


def test_a_step_finer_than_the_decimals_shows_more_places_and_warns():
    axis = AxisSpec(min=0.92, max=1.08, decimals=2, tick_step=0.025)
    ticks, diagnostics = y_axis([0.93, 1.05], axis)
    assert_truthful(ticks)
    assert "1.025" in [text for _, text in ticks]
    assert any("casas decimais" in d.message for d in diagnostics)


def test_log_ticks_are_not_rounded_to_zero():
    ticks, _ = y_axis([0.001, 100.0], AxisSpec(scale="log", decimals=0))
    assert_truthful(ticks)
