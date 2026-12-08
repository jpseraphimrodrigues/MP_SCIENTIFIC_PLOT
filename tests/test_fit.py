"""Things the user placed outside the plot must still be inside the exported figure."""

import pandas as pd
import pytest
from matplotlib.backends.backend_agg import FigureCanvasAgg

from scientific_plot_studio.models import FigureSpec, LayerSpec, PanelSpec
from scientific_plot_studio.rendering import export_figure, render

DATA = {"s": pd.DataFrame({"h": range(24), "v": [1 + i / 1000 for i in range(24)]})}


def drawn(*layers, **panel):
    line = LayerSpec(id="v", kind="line", source="s", x="h", y="v")
    panel = PanelSpec(title="Título", layers=[line, *layers], **panel)
    figure, diagnostics = render(FigureSpec(width_in=7.1, height_in=4.0, panels=[panel]), DATA)
    FigureCanvasAgg(figure).draw()
    return figure, diagnostics


def overflow(figure) -> float:
    """Inches drawn beyond the figure: what a PNG would cut off."""
    box = figure.get_tightbbox(figure.canvas.get_renderer())
    width, height = figure.get_size_inches()
    return max(-box.x0, -box.y0, box.x1 - width, box.y1 - height, 0)


def zoom(box):
    return LayerSpec(id="z", kind="zoom", value=18, value2=23, y_start=1.018, y_end=1.023, box=box)


@pytest.mark.parametrize(
    "box",
    [
        [1.02, -0.4, 0.38, 0.38],  # below and to the right
        [1.02, 0.8, 0.38, 0.45],  # above and to the right: the title moves up with it
        [-0.6, 0.4, 0.4, 0.4],  # to the left
    ],
)
def test_a_zoom_box_outside_the_plot_is_not_cut(box):
    figure, diagnostics = drawn(zoom(box))
    assert overflow(figure) < 0.03 and not diagnostics
    assert tuple(figure.get_size_inches()) == (7.1, 4.0)


def test_a_legend_and_a_note_dragged_outside_are_not_cut():
    note = LayerSpec(id="t", kind="text", text="Vmax: 1,050 pu", value=1.3, value2=0.4)
    figure, _ = drawn(note, legend_location="custom", legend_anchor=[1.05, -0.2])
    assert overflow(figure) < 0.03


def test_a_position_that_cannot_fit_is_reported_instead_of_crashing(tmp_path):
    line = LayerSpec(id="v", kind="line", source="s", x="h", y="v")
    spec = FigureSpec(panels=[PanelSpec(layers=[line, zoom([1.8, -1.0, 0.4, 0.4])])])
    diagnostics = export_figure(spec, DATA, tmp_path / "a.png")
    assert any("fora da figura" in d.message for d in diagnostics)


def test_a_box_inside_the_plot_does_not_shrink_it():
    plain, _ = drawn()
    boxed, _ = drawn(zoom([0.5, 0.3, 0.38, 0.38]))
    assert boxed.axes[0].get_position().bounds == pytest.approx(
        plain.axes[0].get_position().bounds, abs=0.005
    )
