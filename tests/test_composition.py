import numpy as np
import pandas as pd
import pytest
from matplotlib.collections import PolyCollection
from matplotlib.colors import to_hex

from scientific_plot_studio.models import AxisSpec, FigureSpec, FilterSpec, LayerSpec, PanelSpec
from scientific_plot_studio.rendering import export_figure, render

DATA = {
    "s": pd.DataFrame(
        {
            "h": [0.0, 1.0],
            "a": [3.0, -2.0],
            "b": [4.0, -5.0],
            "c": [-1.0, 6.0],
            "gap": [1.0, np.nan],
            "unit": ["u1", "u2"],
        }
    )
}


def layer(id="a", kind="line", y="a", **changes):
    return LayerSpec(**{"id": id, "kind": kind, "source": "s", "x": "h", "y": y, **changes})


def draw(*layers, units=None, tables=DATA, **panel):
    figure, diagnostics = render(
        FigureSpec(panels=[PanelSpec(layers=list(layers), **panel)]), tables, units=units
    )
    figure.draw_without_rendering()
    return figure, diagnostics


def bars(ax):
    return [[(p.get_y(), p.get_height()) for p in container] for container in ax.containers]


def messages(diagnostics, level):
    return " ".join(d.message for d in diagnostics if d.level == level)


def stacked(*columns, **changes):
    return [layer(id=c, kind="bar", y=c, stack="p", **changes) for c in columns]


def test_g10_positive_and_negative_stack_independently():
    figure, _ = draw(*stacked("a", "b", "c"))
    assert bars(figure.axes[0]) == [
        [(0, 3), (0, -2)],
        [(3, 4), (-2, -5)],
        [(0, -1), (0, 6)],
    ]


def test_draw_order_does_not_change_the_stack():
    layers = stacked("a", "b")
    layers[0].zorder = 10.0
    figure, _ = draw(*layers)
    assert bars(figure.axes[0])[1][0] == (3, 4)
    assert figure.axes[0].containers[0][0].get_zorder() == 10


def test_missing_component_leaves_a_gap_never_a_zero():
    figure, diagnostics = draw(*stacked("a", "gap"))
    for container in bars(figure.axes[0]):
        assert np.isfinite(container[0][1]) and not np.isfinite(container[1][1])
    assert "ausente" in messages(diagnostics, "warning")


def test_stack_with_different_x_is_blocked():
    tables = {**DATA, "t": pd.DataFrame({"h": [0.0, 2.0], "a": [1.0, 1.0]})}
    _, diagnostics = draw(
        *stacked("a"), layer(id="x", kind="bar", stack="p", source="t"), tables=tables
    )
    assert "X" in messages(diagnostics, "error")


def test_d06_stack_with_conflicting_units_is_blocked():
    figure, diagnostics = draw(*stacked("a", "b"), units={"s": {"a": "kW", "b": "pu"}})
    assert len(figure.axes[0].containers) == 1
    assert "unidade" in messages(diagnostics, "error")


def test_groups_sit_side_by_side_and_can_be_overlaid():
    layers = [layer(kind="bar", bar_width=0.8), layer(id="b", kind="bar", y="b", bar_width=0.8)]
    figure, _ = draw(*layers)
    first, second = (c[0] for c in figure.axes[0].containers)
    assert first.get_width() == pytest.approx(0.4)
    assert first.get_x() + first.get_width() == pytest.approx(second.get_x())
    figure, _ = draw(*layers, group_bars=False)
    first, second = (c[0] for c in figure.axes[0].containers)
    assert first.get_x() == second.get_x()


@pytest.mark.parametrize(
    "x", [pd.to_datetime(["2022-01-01", "2022-01-02"]), ["u1", "u2"]], ids=["date", "text"]
)
def test_grouped_bars_on_date_and_text_axes(x):
    tables = {"s": DATA["s"].assign(h=x)}
    figure, diagnostics = draw(layer(kind="bar"), layer(id="b", kind="bar", y="b"), tables=tables)
    assert not diagnostics
    first, second = (c[0] for c in figure.axes[0].containers)
    assert first.get_x() < second.get_x()


def test_g02_area_between_curves_does_not_reach_zero_and_keeps_hatch():
    tables = {"s": pd.DataFrame({"h": [0.0, 1.0], "hi": [1.05, 1.06], "lo": [0.93, 0.94]})}
    figure, _ = draw(
        layer(kind="area", y="hi", y2="lo", hatch="//", fill=False, edgecolor="#ff0000"),
        tables=tables,
    )
    area = figure.axes[0].collections[0]
    ys = area.get_paths()[0].vertices[:, 1]
    assert (ys.min(), ys.max()) == (0.93, 1.06)
    assert area.get_hatch() == "//" and area.get_facecolor().size in (0, 4)
    assert to_hex(area.get_edgecolor()[0]) == "#ff0000"
    assert not area.get_fill()


def test_condition_fills_only_violations_and_data_is_untouched():
    tables = {"s": pd.DataFrame({"h": [0, 1, 2, 3], "v": [1.0, 1.07, 1.08, 1.0]})}
    before = tables["s"].copy()
    figure, _ = draw(layer(kind="area", y="v", baseline=1.05, condition="greater"), tables=tables)
    xs = figure.axes[0].collections[0].get_paths()[0].vertices[:, 0]
    assert (xs.min(), xs.max()) == (1, 2)
    pd.testing.assert_frame_equal(tables["s"], before)


def test_g03_right_axis_with_a_single_combined_legend():
    figure, _ = draw(
        layer(label="esq"),
        layer(id="b", y="b", axis="right", label="dir", linestyle="--"),
        y2_axis=AxisSpec(label="pu", min=0.0, max=10.0),
    )
    left, right = figure.axes
    assert (len(left.lines), len(right.lines)) == (1, 1)
    assert right.get_ylabel() == "pu" and right.get_ylim() == (0, 10)
    legends = [ax.get_legend() for ax in figure.axes if ax.get_legend()]
    assert [t.get_text() for t in legends[0].get_texts()] == ["esq", "dir"] and len(legends) == 1


def test_references_and_bands():
    figure, diagnostics = draw(
        layer(),
        LayerSpec(id="h", kind="hline", value=9.0, label="lim", linestyle="--"),
        LayerSpec(id="v", kind="vline", value=0.5),
        LayerSpec(id="s", kind="hspan", value=-8.0, value2=-7.0, hatch="x"),
        LayerSpec(id="t", kind="vspan", value=0.2, value2=0.4),
    )
    ax = figure.axes[0]
    assert not diagnostics
    assert list(ax.lines[1].get_ydata()) == [9, 9]
    assert len(ax.patches) == 2
    assert ax.get_ylim()[0] <= -8 and ax.get_ylim()[1] >= 9
    assert [t.get_text() for t in ax.get_legend().get_texts()] == ["a", "lim"]


def test_vertical_reference_on_text_axis_is_refused():
    tables = {"s": DATA["s"].assign(h=["u1", "u2"])}
    _, diagnostics = draw(layer(), LayerSpec(id="v", kind="vline", value=1.0), tables=tables)
    assert messages(diagnostics, "error")


def test_step():
    figure, _ = draw(layer(kind="step", step_where="mid"))
    assert figure.axes[0].lines[0].get_drawstyle() == "steps-mid"


@pytest.mark.parametrize(
    "rule,expected",
    [
        (FilterSpec(column="unit", op="==", value="u2"), [-2.0]),
        (FilterSpec(column="a", op=">", value="0,5"), [3.0]),
        (FilterSpec(column="gap", op="!=", value="5"), [3.0]),  # missing never matches
    ],
)
def test_filters_select_rows_and_say_so(rule, expected):
    figure, diagnostics = draw(layer(filters=[rule]))
    assert list(figure.axes[0].lines[0].get_ydata()) == expected
    assert "1 de 2 linhas" in messages(diagnostics, "warning")


def test_filter_on_dates():
    tables = {"s": DATA["s"].assign(h=pd.to_datetime(["2022-01-01", "2022-01-02"]))}
    rule = FilterSpec(column="h", op=">=", value="2022-01-02")
    figure, _ = draw(layer(filters=[rule]), tables=tables)
    assert list(figure.axes[0].lines[0].get_ydata()) == [-2.0]


@pytest.mark.parametrize(
    "rule",
    [
        FilterSpec(column="nope", op="==", value="1"),
        FilterSpec(column="a", op="==", value="abc"),
        FilterSpec(column="unit", op=">", value="u1"),
    ],
)
def test_bad_filters_are_errors_not_ignored(rule):
    figure, diagnostics = draw(layer(filters=[rule]))
    assert not figure.axes[0].lines and messages(diagnostics, "error")


def test_hatched_bar():
    figure, _ = draw(layer(kind="bar", hatch="\\\\"))
    assert figure.axes[0].patches[0].get_hatch() == "\\\\"
    assert not [c for c in figure.axes[0].collections if isinstance(c, PolyCollection)]


def test_text_x_shared_with_the_right_axis():
    tables = {"s": DATA["s"].assign(h=["u1", "u2"])}
    figure, diagnostics = draw(layer(kind="bar"), layer(id="b", y="b", axis="right"), tables=tables)
    assert not diagnostics
    assert [t.get_text() for t in figure.axes[0].get_xticklabels()] == ["u1", "u2"]


@pytest.mark.parametrize("location", ["outside right", "outside bottom"])
def test_outside_legend_does_not_cover_the_right_axis(location):
    figure, _ = draw(
        layer(label="uma legenda comprida"),
        layer(id="b", y="b", axis="right", label="outra"),
        legend_location=location,
        y2_axis=AxisSpec(label="direito"),
        x_axis=AxisSpec(label="tempo"),
    )
    (legend,) = figure.legends + [a.get_legend() for a in figure.axes if a.get_legend()]
    box = legend.get_window_extent()
    for axes in figure.axes:
        for label in (axes.xaxis.label, axes.yaxis.label):
            if label.get_text():
                assert not box.overlaps(label.get_window_extent())
    assert figure.bbox.x0 <= box.x0 and box.x1 <= figure.bbox.x1 and box.y0 >= 0


def test_one_sided_limit_that_flips_the_axis_is_warned():
    _, diagnostics = draw(layer(), y_axis=AxisSpec(min=100.0))
    assert "invertido" in messages(diagnostics, "warning")


def test_layout_that_does_not_fit_is_reported(tmp_path):
    layers = [layer(id=str(i), label=f"série {i}") for i in range(40)]
    spec = FigureSpec(
        width_in=3, height_in=2, panels=[PanelSpec(layers=layers, legend_location="outside bottom")]
    )
    diagnostics = export_figure(spec, DATA, tmp_path / "f.png")
    assert "não coube" in messages(diagnostics, "warning")
