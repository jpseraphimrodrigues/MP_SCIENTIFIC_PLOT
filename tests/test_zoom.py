"""Zoom box: an inset that redraws the panel over a smaller region."""

import pandas as pd
import pytest
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.dates import date2num

from scientific_plot_studio.models import (
    FigureSpec,
    LayerSpec,
    PanelSpec,
    Project,
    SpecError,
    from_dict,
    to_dict,
)
from scientific_plot_studio.rendering import export_figure, render

DATA = {"s": pd.DataFrame({"h": [0.0, 1, 2, 3, 4], "v": [1.0, 2, 8, 2, 1], "p": [9.0] * 5})}


def zoom(**fields):
    values = {"id": "z", "kind": "zoom", "value": 1.0, "value2": 3.0}
    return LayerSpec(**{**values, "y_start": 1.5, "y_end": 8.5, **fields})


def line(y="v", **fields):
    return LayerSpec(id=y, kind="line", source="s", x="h", y=y, **fields)


def draw(*layers):
    figure, diagnostics = render(FigureSpec(panels=[PanelSpec(layers=list(layers))]), DATA)
    FigureCanvasAgg(figure).draw()
    return figure, diagnostics


def test_the_box_shows_the_same_series_in_the_chosen_region():
    figure, diagnostics = draw(line(), zoom(box=[0.6, 0.5, 0.35, 0.4]))
    assert not diagnostics
    ax = figure.axes[0]
    (inset,) = ax.child_axes
    assert inset.get_gid() == "p1/z"
    assert inset.get_xlim() == (1, 3) and inset.get_ylim() == (1.5, 8.5)
    assert list(inset.lines[0].get_ydata()) == [1, 2, 8, 2, 1]
    assert inset.lines[0].get_color() == ax.lines[0].get_color()
    assert ax.get_xlim()[0] < 1  # the panel itself is not zoomed
    corner = ax.transAxes.inverted().transform(inset.get_window_extent().p0)
    assert corner == pytest.approx([0.6, 0.5], abs=0.01)


def test_a_zoom_box_on_the_right_axis_redraws_only_that_axis():
    figure, _ = draw(line(), line("p", axis="right"), zoom(axis="right", y_start=8.0, y_end=10.0))
    inset = next(child for ax in figure.axes for child in ax.child_axes)
    assert [list(drawn.get_ydata()) for drawn in inset.lines] == [[9.0] * 5]


def test_a_hidden_zoom_box_is_not_drawn():
    figure, _ = draw(line(), zoom(visible=False))
    assert not figure.axes[0].child_axes


def test_the_zoom_box_is_exported(tmp_path):
    spec = FigureSpec(panels=[PanelSpec(layers=[line(), zoom()])])
    assert export_figure(spec, DATA, tmp_path / "a.pdf") == []


@pytest.mark.parametrize(
    "fields", [{"value2": 0.5}, {"y_start": None}, {"box": [0.1, 0.1, 0.0, 0.5]}, {"box": [1.0]}]
)
def test_an_impossible_zoom_box_is_rejected(fields):
    with pytest.raises(SpecError):
        Project(figure=FigureSpec(panels=[PanelSpec(layers=[zoom(**fields)])])).validate()


def test_older_projects_open_and_zoom_survives_the_round_trip():
    project = Project(figure=FigureSpec(panels=[PanelSpec(layers=[zoom()])]))
    assert from_dict(to_dict(project)) == project
    assert from_dict({"schema_version": 4}).schema_version == 6


def test_the_arrow_uses_the_scale_of_its_own_axis():
    note = LayerSpec(
        id="t", kind="text", text="pico", value=0.1, value2=0.9, arrow_x=2.0, arrow_y=8.0
    )
    figure, _ = draw(line(), line("p", axis="right"), note)
    left = figure.axes[0]
    (drawn,) = [text for ax in figure.axes for text in ax.texts]
    tip = drawn._get_xy(figure.canvas.get_renderer(), drawn.xy, drawn.xycoords)
    assert tip == pytest.approx(left.transData.transform((2, 8)))


def test_the_date_labels_of_a_small_box_do_not_overlap():
    table = pd.DataFrame(
        {"t": pd.date_range("2026-01-01", periods=96, freq="15min"), "v": range(96)}
    )
    drawn = LayerSpec(id="v", kind="line", source="s", x="t", y="v")
    start = date2num(pd.Timestamp("2026-01-01 07:30"))
    box = zoom(value=start, value2=start + 0.16, y_start=0.0, y_end=95.0, date_values=True)
    figure, _ = render(FigureSpec(panels=[PanelSpec(layers=[drawn, box])]), {"s": table})
    FigureCanvasAgg(figure).draw()
    inset = figure.axes[0].child_axes[0]
    labels = [t.get_window_extent() for t in inset.get_xticklabels() if t.get_text()]
    assert len(labels) >= 2
    assert not any(a.overlaps(b) for a, b in zip(labels, labels[1:], strict=False))
