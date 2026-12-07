import numpy as np
import pandas as pd
import pytest

from scientific_plot_studio.models import (
    AxisSpec,
    FigureSpec,
    LayerSpec,
    PanelSpec,
    StatSpec,
)
from scientific_plot_studio.rendering import export_figure, render

DATA = {"s": pd.DataFrame({"h": [0.0, 1.0, 2.0], "a": [1.0, 2.0, 3.0], "b": [10.0, 20.0, 30.0]})}


def line(id="a", y="a", **changes):
    return LayerSpec(**{"id": id, "kind": "line", "source": "s", "x": "h", "y": y, **changes})


def grid(rows, cols, *panels, **figure):
    panels = list(panels)
    panels += [PanelSpec(id=f"empty{i}") for i in range(rows * cols - len(panels))]
    for index, panel in enumerate(panels):
        panel.id = f"p{index}"
    return FigureSpec(rows=rows, cols=cols, panels=panels, **figure)


def draw(spec, tables=DATA):
    figure, diagnostics = render(spec, tables)
    figure.draw_without_rendering()
    return figure, diagnostics


def messages(diagnostics):
    return " ".join(d.message for d in diagnostics)


def test_panels_follow_row_major_order_and_ratios():
    panels = [PanelSpec(title=str(i), layers=[line()]) for i in range(4)]
    figure, _ = draw(grid(2, 2, *panels, row_heights=[3.0, 1.0]))
    assert [ax.get_title() for ax in figure.axes] == ["0", "1", "2", "3"]
    top, bottom = figure.axes[0].get_position(), figure.axes[2].get_position()
    assert top.y0 > bottom.y0 and top.height / bottom.height == pytest.approx(3, rel=0.05)


def test_shared_axes_and_hidden_inner_labels():
    panels = [PanelSpec(layers=[line(y=y)], x_axis=AxisSpec(label="h")) for y in "abab"]
    figure, _ = draw(grid(2, 2, *panels, share_x=True, share_y=True))
    first, second, third, fourth = figure.axes
    assert first.get_ylim() == second.get_ylim() == fourth.get_ylim()
    assert first.get_shared_x_axes().joined(first, fourth)
    assert not [t for t in first.get_xticklabels() if t.get_visible()]
    assert first.get_xlabel() == "" and third.get_xlabel() == "h"
    assert not [t for t in second.get_yticklabels() if t.get_visible()]
    assert [t for t in third.get_yticklabels() if t.get_visible()]


def test_independent_axes_by_default():
    figure, _ = draw(grid(2, 1, PanelSpec(layers=[line()]), PanelSpec(layers=[line(y="b")])))
    assert figure.axes[0].get_ylim() != figure.axes[1].get_ylim()


def test_conflicting_limits_on_a_shared_axis_are_warned():
    panels = [PanelSpec(layers=[line()], y_axis=AxisSpec(max=m)) for m in (5.0, 9.0)]
    _, diagnostics = draw(grid(2, 1, *panels, share_y=True))
    assert "compartilhado" in messages(diagnostics)


def test_g06_global_legend_without_duplicates():
    panels = [PanelSpec(layers=[line(label="PV"), line("b", "b", label="PCC")]) for _ in range(6)]
    figure, _ = draw(grid(2, 3, *panels, global_legend="bottom"))
    assert not [ax for ax in figure.axes if ax.get_legend()]
    assert [t.get_text() for t in figure.legends[0].get_texts()] == ["PV", "PCC"]


def test_same_label_with_another_style_keeps_both_entries():
    panels = [PanelSpec(layers=[line(label="V", color=c)]) for c in ("#ff0000", "#0000ff")]
    figure, _ = draw(grid(2, 1, *panels, global_legend="right"))
    assert len(figure.legends[0].get_texts()) == 2


def test_diagnostics_name_the_panel():
    _, diagnostics = draw(grid(2, 1, PanelSpec(), PanelSpec(layers=[line(y="nope")])))
    assert diagnostics[0].message.startswith("Painel 2:")


def test_axis_options():
    axis = AxisSpec(tick_step=0.5, decimals=2, rotation=45.0, invert=True)
    figure, _ = draw(grid(1, 1, PanelSpec(layers=[line()], x_axis=axis, minor_grid=True)))
    ax = figure.axes[0]
    assert ax.xaxis_inverted()
    assert np.diff(ax.get_xticks())[0] == pytest.approx(0.5)
    assert ax.get_xticklabels()[1].get_text().endswith("0")
    assert ax.get_xticklabels()[1].get_rotation() == 45
    assert ax.xaxis.get_minorticklocs().size


def test_date_format():
    tables = {"s": DATA["s"].assign(h=pd.date_range("2022-01-25", periods=3, freq="h"))}
    axis = AxisSpec(date_format="%H h")
    figure, _ = draw(grid(1, 1, PanelSpec(layers=[line()], x_axis=axis)), tables)
    assert figure.axes[0].get_xticklabels()[0].get_text().endswith(" h")


def test_g11_log_scale_with_non_positive_values_is_warned():
    tables = {"s": DATA["s"].assign(a=[-1.0, 0.0, 10.0])}
    panel = PanelSpec(layers=[line()], y_axis=AxisSpec(scale="log"))
    figure, diagnostics = draw(grid(1, 1, panel), tables)
    assert figure.axes[0].get_yscale() == "log" and "2 valor" in messages(diagnostics)
    assert tables["s"]["a"].tolist() == [-1.0, 0.0, 10.0]


def test_font_size_applies_to_ticks():
    figure, _ = draw(grid(1, 1, PanelSpec(layers=[line()]), font_size=7.0))
    assert figure.axes[0].get_xticklabels()[0].get_fontsize() == 7


def test_manual_annotation_with_arrow():
    note = LayerSpec(
        id="t", kind="text", text="pico", value=0.1, value2=0.9, arrow_x=2.0, arrow_y=3.0
    )
    figure, diagnostics = draw(grid(1, 1, PanelSpec(layers=[line(), note])))
    (text,) = figure.axes[0].texts
    assert not diagnostics and text.get_text() == "pico" and text.xy == (2.0, 3.0)


def test_statistics_box_is_rounded_for_display_only():
    stats = [
        StatSpec(op="mean", column="b", label="Média", decimals=1, unit="kW"),
        StatSpec(op="integral", column="a", x="h", method="trapezoid", label="E", unit="kWh"),
    ]
    box = LayerSpec(
        id="t", kind="text", source="s", text="Resumo", value=0.98, value2=0.98, stats=stats
    )
    figure, _ = draw(grid(1, 1, PanelSpec(layers=[box])))
    (text,) = figure.axes[0].texts
    assert text.get_text() == "Resumo\nMédia: 20.0 kW\nE: 4 kWh"  # same mark as the ticks
    assert (text.get_ha(), text.get_va()) == ("right", "top")


def test_failed_statistic_is_visible_in_the_box_and_reported():
    box = LayerSpec(
        id="t",
        kind="text",
        source="s",
        value=0.0,
        value2=0.0,
        stats=[StatSpec(op="mean", column="nope", label="M")],
    )
    figure, diagnostics = draw(grid(1, 1, PanelSpec(layers=[box])))
    assert figure.axes[0].texts[0].get_text() == "M: indisponível"
    assert diagnostics[0].level == "error"


def test_custom_legend_anchor():
    panel = PanelSpec(layers=[line()], legend_location="custom", legend_anchor=[0.5, 0.5])
    figure, _ = draw(grid(1, 1, panel))
    ax = figure.axes[0]
    corner = ax.transAxes.inverted().transform(ax.get_legend().get_window_extent().p0)
    assert corner == pytest.approx([0.5, 0.5], abs=0.05)


def test_artists_carry_the_layer_id_for_canvas_selection():
    figure, _ = draw(grid(1, 1, PanelSpec(layers=[line("minha"), line("b", kind="bar")])))
    ax = figure.axes[0]
    assert ax.lines[0].get_gid() == "p0/minha" and ax.patches[0].get_gid() == "p0/b"
    assert ax.get_gid() == "p0"


@pytest.mark.parametrize("suffix", ["tif", "eps"])
def test_tiff_and_eps(tmp_path, suffix):
    spec = grid(1, 1, PanelSpec(layers=[line(alpha=0.5)]), width_in=4, height_in=3, dpi=100)
    diagnostics = export_figure(spec, DATA, tmp_path / f"f.{suffix}")
    data = (tmp_path / f"f.{suffix}").read_bytes()
    if suffix == "tif":
        from PIL import Image

        with Image.open(tmp_path / "f.tif") as image:
            assert image.size == (400, 300) and image.info["dpi"] == (100, 100)
        assert not diagnostics
    else:
        assert data.startswith(b"%!PS-Adobe") and "transparência" in messages(diagnostics)
