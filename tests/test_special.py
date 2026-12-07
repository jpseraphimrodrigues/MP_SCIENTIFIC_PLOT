"""Floating segments, colour scales and rectangles (R07 primitives)."""

import pandas as pd
import pytest
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.colors import to_rgba

from scientific_plot_studio.models import (
    FigureSpec,
    LayerSpec,
    PanelSpec,
    Project,
    SpecError,
)
from scientific_plot_studio.rendering import render

SEGMENTS = pd.DataFrame(
    {
        "tanque": ["a", "a", "b"],
        "base": [20.0, 30.0, 20.0],
        "altura": [10.0, 5.0, 40.0],
        "hora": [9.0, 11.0, 13.0],
    }
)


def segment_layer(**fields):
    values = {"id": "seg", "kind": "bar", "source": "s", "x": "tanque", "y": "altura"}
    return LayerSpec(**{**values, "base_column": "base", **fields})


def draw(*layers, **panel):
    spec = FigureSpec(panels=[PanelSpec(layers=list(layers), group_bars=False, **panel)])
    spec_project = Project(figure=spec)
    spec_project.validate()
    figure, diagnostics = render(spec, {"s": SEGMENTS})
    FigureCanvasAgg(figure).draw()
    return figure, diagnostics


def boxes(figure, gid="p1/seg"):
    patches = [p for p in figure.axes[0].patches if p.get_gid() == gid]
    return [(round(p.get_x() + p.get_width() / 2, 2), p.get_y(), p.get_height()) for p in patches]


def test_floating_segments_start_at_their_base_and_repeat_the_category():
    figure, diagnostics = draw(segment_layer())
    assert boxes(figure) == [(0, 20, 10), (0, 30, 5), (1, 20, 40)]
    assert not [d for d in diagnostics if d.level == "error"]


def test_a_repeated_category_without_a_base_column_is_still_refused():
    _, diagnostics = draw(segment_layer(base_column=""))
    assert any("repetidos" in d.message for d in diagnostics)


def test_a_missing_base_leaves_the_segment_out():
    table = SEGMENTS.assign(base=[20.0, None, 20.0])
    spec = FigureSpec(panels=[PanelSpec(layers=[segment_layer()], group_bars=False)])
    figure, _ = render(spec, {"s": table})
    heights = [p.get_height() for p in figure.axes[0].patches]
    assert heights[0] == 10 and pd.isna(heights[1])


def test_segments_cannot_join_a_stack():
    _, diagnostics = draw(segment_layer(stack="e"))
    assert any("pilha" in d.message.lower() for d in diagnostics)


def test_colors_follow_a_column_and_the_colorbar_explains_them():
    layer = segment_layer(color_column="hora", colormap="viridis", colorbar="Hora de entrada")
    figure, _ = draw(layer)
    colors = [tuple(p.get_facecolor()) for p in figure.axes[0].patches]
    assert colors[0] != colors[2]
    import matplotlib

    assert colors[0] == pytest.approx(matplotlib.colormaps["viridis"](0.0))
    assert colors[2] == pytest.approx(matplotlib.colormaps["viridis"](1.0))
    assert figure.axes[1].get_ylabel() == "Hora de entrada"


def test_fixed_color_limits():
    figure, _ = draw(segment_layer(color_column="hora", color_min=9.0, color_max=17.0))
    import matplotlib

    assert tuple(figure.axes[0].patches[2].get_facecolor()) == pytest.approx(
        matplotlib.colormaps["viridis"](0.5)
    )


def test_rectangle_in_data_coordinates():
    rect = LayerSpec(
        id="r",
        kind="rect",
        value=-0.4,
        value2=0.4,
        y_start=0.0,
        y_end=100.0,
        fill=False,
        edgecolor="#000000",
    )
    figure, _ = draw(segment_layer(), rect)
    patch = next(p for p in figure.axes[0].patches if p.get_gid() == "p1/r")
    assert (patch.get_x(), patch.get_y(), patch.get_width(), patch.get_height()) == pytest.approx(
        (-0.4, 0, 0.8, 100)
    )
    assert tuple(patch.get_edgecolor()) == to_rgba("#000000")
    assert patch.get_facecolor()[3] == 0
    assert figure.axes[0].get_ylim()[1] >= 100


@pytest.mark.parametrize(
    "fields",
    [
        {"colormap": "nao_existe"},
        {"color_min": 2.0, "color_max": 1.0},
    ],
)
def test_invalid_color_settings(fields):
    with pytest.raises(SpecError):
        draw(segment_layer(color_column="hora", **fields))


def test_a_rectangle_needs_all_four_sides():
    with pytest.raises(SpecError):
        draw(LayerSpec(id="r", kind="rect", value=0.0, value2=1.0))


def test_a_huge_marker_does_not_cover_the_legend_text():
    level = LayerSpec(
        id="n",
        kind="scatter",
        source="s",
        x="tanque",
        y="base",
        base_column="",
        marker="_",
        markersize=90.0,
        label="Nível",
    )
    table = SEGMENTS.iloc[1:]
    figure, _ = render(FigureSpec(panels=[PanelSpec(layers=[level])]), {"s": table})
    handle = figure.axes[0].get_legend().legend_handles[0]
    assert handle.get_sizes()[0] <= 100
    assert figure.axes[0].collections[0].get_sizes()[0] == 8100  # the plot keeps its size
