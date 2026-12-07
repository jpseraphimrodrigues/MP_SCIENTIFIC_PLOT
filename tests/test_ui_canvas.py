import pandas as pd
import pytest

from scientific_plot_studio.models import FigureSpec, LayerSpec, PanelSpec
from scientific_plot_studio.ui.canvas import PreviewCanvas

DATA = {"s1": pd.DataFrame({"h": [0, 1], "v": [1.0, 2.0]})}


@pytest.mark.parametrize("window", [(900, 300), (300, 900)])
def test_preview_keeps_the_physical_figure_size(qtbot, window):
    preview = PreviewCanvas()
    qtbot.addWidget(preview)
    preview.resize(*window)
    preview.show()
    layer = LayerSpec(id="a", kind="line", source="s1", x="h", y="v")
    spec = FigureSpec(width_in=6, height_in=4, panels=[PanelSpec(layers=[layer])])

    diagnostics = preview.show_figure(spec, DATA)
    qtbot.wait(50)

    assert diagnostics == []
    assert preview.figure.get_size_inches() == pytest.approx([6, 4], rel=0.02)
    assert len(preview.figure.axes[0].lines) == 1


def test_invalid_mathtext_is_reported_instead_of_crashing(qtbot):
    preview = PreviewCanvas()
    qtbot.addWidget(preview)
    diagnostics = preview.show_figure(FigureSpec(title=r"$\naoexiste{$"), {})
    assert [d.level for d in diagnostics] == ["error"]
