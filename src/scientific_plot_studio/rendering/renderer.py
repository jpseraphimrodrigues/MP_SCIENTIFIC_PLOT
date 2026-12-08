"""The only drawing path: preview and export both call render(). No Qt, no pyplot."""

import warnings
from collections.abc import Iterator, Mapping
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass, field, replace

import matplotlib.style
import pandas as pd
from matplotlib.dates import AutoDateLocator, ConciseDateFormatter
from matplotlib.figure import Figure

from ..models import (
    ANNOTATION_KINDS,
    DATA_KINDS,
    REFERENCE_KINDS,
    ZOOM_KINDS,
    FigureSpec,
    LayerSpec,
    PanelSpec,
)
from .annotations import annotation_text, draw_annotation
from .axes import configure_axis
from .layers import color_scale, draw_data, draw_reference, layout_bars
from .series import Diagnostic, Series, resolve

LEGEND_MARKER = 10  # points
CUT = 0.002  # fraction of the figure that may spill over before the layout moves in
SMALLEST_LAYOUT = 0.4  # fraction of the figure the layout never goes below
GRID_COLOR = "#d9d9d9"  # solid light colour instead of transparency, so EPS looks the same
GLOBAL_LEGEND = {
    "bottom": "outside lower center",
    "right": "outside center right",
    "top": "outside upper center",
}
OUTSIDE_PANEL = {
    "outside right": {"loc": "center left", "bbox_to_anchor": (1.01, 0.5)},
    "outside bottom": {"loc": "upper center", "bbox_to_anchor": (0.5, -0.15)},
}


@dataclass
class _Drawn:
    ax: object
    right: object | None
    x_kind: str | None = None
    legend: list[tuple[tuple, object, str]] = field(default_factory=list)  # style, handle, label
    colorbars: list[tuple[object, str]] = field(default_factory=list)  # scale, title


def style_context(font_size: float = 10.0) -> AbstractContextManager:
    """Ignore the user's matplotlibrc, so a project renders the same everywhere."""
    # chunking long paths cuts the draw time of noisy series almost in half
    return matplotlib.style.context(
        ["default", {"font.size": font_size, "agg.path.chunksize": 1000}]
    )


@contextmanager
def layout_check(diagnostics: list[Diagnostic]) -> Iterator[None]:
    """Wrap a draw: Matplotlib only warns when it gives up arranging the figure."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        yield
    if any("constrained_layout not applied" in str(w.message) for w in caught):
        message = "O layout não coube: aumente a figura ou reduza a legenda e os textos."
        diagnostics.append(Diagnostic("warning", message))


def render(
    spec: FigureSpec,
    tables: Mapping[str, pd.DataFrame],
    figure: Figure | None = None,
    units: Mapping[str, Mapping[str, str]] | None = None,
) -> tuple[Figure, list[Diagnostic]]:
    diagnostics: list[Diagnostic] = []
    with style_context(spec.font_size):
        if figure is None:
            figure = Figure(figsize=(spec.width_in, spec.height_in), dpi=spec.dpi)
        figure.clear()
        figure.set_layout_engine("constrained")
        if spec.title:
            figure.suptitle(spec.title)
        cells = figure.add_gridspec(
            spec.rows,
            spec.cols,
            height_ratios=spec.row_heights or None,
            width_ratios=spec.col_widths or None,
        )
        drawn: list[_Drawn] = []
        for index, panel in enumerate(spec.panels):
            ax = figure.add_subplot(
                cells[index // spec.cols, index % spec.cols],
                sharex=drawn[0].ax if drawn and spec.share_x else None,
                sharey=drawn[0].ax if drawn and spec.share_y else None,
            )
            found: list[Diagnostic] = []
            shared_kind = None
            if spec.share_x:
                shared_kind = next((d.x_kind for d in drawn if d.x_kind), None)
            state = _draw_panel(ax, panel, tables, units or {}, shared_kind, spec, found)
            if spec.share_y and state.right is not None:
                first = next((d.right for d in drawn if d.right is not None), None)
                if first is not None:
                    state.right.sharey(first)
                    state.right.autoscale_view()
            drawn.append(state)
            _check_units(panel, units or {}, found)
            if len(spec.panels) > 1:
                found = [Diagnostic(d.level, f"Painel {index + 1}: {d.message}") for d in found]
            diagnostics += found

        _check_shared_limits(spec, diagnostics)
        if spec.hide_inner_labels:
            _hide_inner_labels(spec, drawn)
        for state in drawn:  # after all panels, so figure.axes keeps the panel order
            for scale, title in state.colorbars:
                axes = [state.ax] if state.right is None else [state.ax, state.right]
                figure.colorbar(scale, ax=axes, label=title)
        if spec.global_legend:
            _draw_global_legend(figure, spec, drawn)
        if _has_free_items(spec):
            _fit_inside(figure, diagnostics)
    return figure, diagnostics


def _has_free_items(spec: FigureSpec) -> bool:
    """Zoom boxes, notes and a dragged legend go wherever the user puts them."""
    return any(
        panel.legend_location == "custom"
        or any(x.visible and x.kind in (*ZOOM_KINDS, *ANNOTATION_KINDS) for x in panel.layers)
        for panel in spec.panels
    )


def _fit_inside(figure, diagnostics: list[Diagnostic]) -> None:
    """Move the layout inwards until nothing is cut off; the figure keeps its size.

    The layout engine alone cannot: these items are placed relative to the plot, so they move
    when it shrinks to make room for them.
    """
    left = bottom = 0.0
    right = top = 1.0
    for _ in range(5):
        with warnings.catch_warnings():  # layout_check reports it on the real draw
            warnings.simplefilter("ignore", UserWarning)
            figure.get_layout_engine().execute(figure)  # measures, draws nothing
        box = figure.get_tightbbox()
        width, height = figure.get_size_inches()
        over = (-box.x0 / width, -box.y0 / height, box.x1 / width - 1, box.y1 / height - 1)
        if max(over) < CUT:
            return
        new_left, new_bottom = left + max(over[0], 0), bottom + max(over[1], 0)
        new_right, new_top = right - max(over[2], 0), top - max(over[3], 0)
        if min(new_right - new_left, new_top - new_bottom) < SMALLEST_LAYOUT:
            break
        left, bottom, right, top = new_left, new_bottom, new_right, new_top
        figure.get_layout_engine().set(rect=(left, bottom, right - left, top - bottom))
    figure.get_layout_engine().set(rect=(0, 0, 1, 1))  # a cut item beats a crushed plot
    message = "Algo ficou fora da figura: aproxime a caixa, a legenda ou o texto do gráfico."
    diagnostics.append(Diagnostic("warning", message))


def _draw_panel(
    ax,
    panel: PanelSpec,
    tables,
    units,
    shared_kind: str | None,
    spec: FigureSpec,
    diagnostics: list[Diagnostic],
) -> _Drawn:
    ax.set_gid(panel.id)
    visible = [layer for layer in panel.layers if layer.visible]
    right = ax.twinx() if any(layer.axis == "right" for layer in visible) else None
    if right is not None:
        right.set_gid(panel.id)
    state = _Drawn(ax, right)
    series, state.x_kind = _resolve_all(ax, visible, tables, shared_kind, diagnostics)
    bars = layout_bars(ax, panel, series, units, diagnostics)
    annotations, zooms, plotted = [], [], []  # plotted: what a zoom box redraws

    for index, layer in enumerate(panel.layers):
        if not layer.visible:
            continue
        target = right if layer.axis == "right" else ax
        color = layer.color or f"C{index % 10}"
        if layer.kind in ANNOTATION_KINDS:
            annotations.append(layer)
            continue
        if layer.kind in ZOOM_KINDS:
            zooms.append((layer, color))
            continue
        if layer.kind in REFERENCE_KINDS:
            name = layer.label  # unnamed references stay out of the legend
            problem = _vertical_problem(layer, state.x_kind)
            if problem:
                message = f"{name or 'Referência vertical'}: {problem}"
                diagnostics.append(Diagnostic("error", message))
                continue
            handle = draw_reference(target, layer, color)
        else:
            name = layer.label or layer.y
            if layer.id not in series or (layer.kind == "bar" and layer.id not in bars):
                continue
            data = series[layer.id]
            handle = draw_data(target, layer, data, bars.get(layer.id), color)
            if layer.colorbar and data.color is not None:
                state.colorbars.append((color_scale(layer, data), layer.colorbar))
        _tag(handle, f"{panel.id}/{layer.id}")
        plotted.append((layer, color))
        if layer.in_legend and name:
            style = (name, layer.kind, color, layer.linestyle, layer.marker, layer.hatch)
            state.legend.append(((*style, layer.alpha), handle, name))

    _configure_axes(state, panel, series, diagnostics)
    # after the limits: arrows and data positions refer to the final axes
    for layer in annotations:
        target = right if layer.axis == "right" else ax
        if layer.coords != "data" and right is not None:
            target = right  # the upper axes, so right-axis artists do not cover the box
        content = annotation_text(layer, tables, diagnostics)
        if content:
            data_axes = right if layer.axis == "right" else ax
            note = draw_annotation(target, layer, content, data_axes)
            note.set_gid(f"{panel.id}/{layer.id}")

    for layer, color in zooms:
        _draw_zoom(state, panel, layer, color, plotted, series, bars, diagnostics)

    ax.set_axisbelow(True)
    ax.set_title(panel.title)
    if panel.grid:
        ax.grid(True, linestyle="--", color=GRID_COLOR)
    if panel.minor_grid:
        ax.minorticks_on()
        ax.grid(True, which="minor", linestyle=":", color=GRID_COLOR)
    if panel.legend and state.legend and not spec.global_legend:
        # on the upper axes, otherwise right-axis artists would cover it
        _draw_legend(right or ax, panel, state.legend, single=len(spec.panels) == 1)
    return state


def _draw_zoom(state, panel, layer, color, plotted, series, bars, diagnostics) -> None:
    """Inset that redraws the layers of one Y axis, limited to the chosen region."""
    name = layer.label or "Caixa de zoom"
    source = state.right if layer.axis == "right" else state.ax
    y_spec = panel.y2_axis if layer.axis == "right" else panel.y_axis
    problem = _vertical_problem(layer, state.x_kind)
    if (panel.x_axis.scale == "log" and layer.value <= 0) or (
        y_spec.scale == "log" and layer.y_start <= 0
    ):
        problem = "escala log exige uma região com limites positivos"
    if problem:
        diagnostics.append(Diagnostic("error", f"{name}: {problem}"))
        return
    inset = (state.right or state.ax).inset_axes(layer.box)  # on the upper axes
    inset.set_gid(f"{panel.id}/{layer.id}")
    x_kind = state.x_kind if state.x_kind in ("data", "texto") else None
    if x_kind:
        for data in series.values():  # same order, so categories keep their positions
            inset.xaxis.update_units(data.x)
            inset.xaxis.convert_units(data.x)
    for other, other_color in plotted:
        if other.axis != layer.axis:
            continue
        if other.kind in REFERENCE_KINDS:
            draw_reference(inset, other, other_color)
        else:
            draw_data(inset, other, series[other.id], bars.get(other.id), other_color)
    for side, spec in (("x", panel.x_axis), ("y", y_spec)):
        plain = replace(spec, label="", min=None, max=None, tick_step=None, invert=False)
        configure_axis(inset, side, plain, x_kind if side == "x" else None, [], [])
    _thin_ticks(inset, panel.x_axis, y_spec, x_kind)
    x_limits = [layer.value, layer.value2]
    y_limits = [layer.y_start, layer.y_end]
    inset.set_xlim(x_limits[::-1] if source.xaxis_inverted() else x_limits)
    inset.set_ylim(y_limits[::-1] if source.yaxis_inverted() else y_limits)
    inset.tick_params(labelsize="x-small")
    edge = layer.color or color
    for spine in inset.spines.values():
        spine.set_edgecolor(edge)
    if layer.connect:
        source.indicate_inset_zoom(inset, edgecolor=edge, alpha=0.8)
    else:
        corner = (layer.value, layer.y_start)
        size = (layer.value2 - layer.value, layer.y_end - layer.y_start)
        source.indicate_inset([*corner, *size], edgecolor=edge, alpha=0.8)


def _thin_ticks(inset, x_spec, y_spec, x_kind: str | None) -> None:
    """A small box has room for few labels."""
    if x_kind == "data":
        locator = AutoDateLocator(minticks=2, maxticks=4)
        inset.xaxis.set_major_locator(locator)
        if not x_spec.date_format:
            inset.xaxis.set_major_formatter(ConciseDateFormatter(locator))
    elif x_kind is None and x_spec.scale == "linear":
        inset.locator_params(axis="x", nbins=4)
    if y_spec.scale == "linear":
        inset.locator_params(axis="y", nbins=4)


def _vertical_problem(layer: LayerSpec, x_kind: str | None) -> str:
    if layer.kind not in ("vline", "vspan", "rect", "zoom"):
        return ""
    if x_kind == "texto" and layer.kind not in ("rect", "zoom"):  # category positions
        return "não se aplica a eixo de texto"
    if x_kind == "data" and not layer.date_values:
        return "informe o valor como data (AAAA-MM-DD HH:MM)"
    if x_kind == "número" and layer.date_values:
        return "valor em data num eixo numérico"
    return ""


def _tag(handle, gid: str) -> None:
    for artist in getattr(handle, "patches", [handle]):  # bar containers hold one patch per bar
        artist.set_gid(gid)


def _configure_axes(state: _Drawn, panel: PanelSpec, series, diagnostics) -> None:
    x_kind = state.x_kind if state.x_kind in ("data", "texto") else None
    xs = [data.x for data in series.values() if data.kind == "número"]
    configure_axis(state.ax, "x", panel.x_axis, x_kind, xs, diagnostics)
    sides = ((state.ax, "left", panel.y_axis), (state.right, "right", panel.y2_axis))
    for ax, side, axis in sides:
        if ax is None:
            continue
        ys = [
            series[layer.id].y
            for layer in panel.layers
            if layer.id in series and layer.axis == side
        ]
        configure_axis(ax, "y", axis, None, ys, diagnostics)


def _resolve_all(
    ax, layers, tables, x_kind: str | None, diagnostics
) -> tuple[dict[str, Series], str | None]:
    """x_kind: already fixed by another panel sharing the axis, else the first layer's."""
    series: dict[str, Series] = {}
    for layer in layers:
        if layer.kind not in DATA_KINDS:
            continue
        name = layer.label or layer.y
        data = resolve(layer, name, tables, diagnostics)
        if data is None:
            continue
        if x_kind not in (None, data.kind):
            message = f"{name}: eixo X de tipo {data.kind} não combina com {x_kind}"
            diagnostics.append(Diagnostic("error", message))
            continue
        x_kind = data.kind
        if x_kind != "número":  # register dates/categories in layer order
            ax.xaxis.update_units(data.x)
            ax.xaxis.convert_units(data.x)
        series[layer.id] = data
    return series, x_kind


def _draw_legend(ax, panel: PanelSpec, entries, single: bool) -> None:
    handles = [handle for _, handle, _ in entries]
    labels = [label for _, _, label in entries]
    owner, options = ax, {"loc": panel.legend_location}
    if panel.legend_location == "custom":
        options = {"loc": "lower left", "bbox_to_anchor": tuple(panel.legend_anchor or (0, 0))}
    elif panel.legend_location in OUTSIDE_PANEL:
        if single:  # a figure legend also reserves room next to a right axis
            owner = ax.figure
            options = {"loc": GLOBAL_LEGEND[panel.legend_location.removeprefix("outside ")]}
        else:
            options = OUTSIDE_PANEL[panel.legend_location]
    if panel.legend_size is not None:
        options["fontsize"] = panel.legend_size
    legend = owner.legend(handles, labels, ncols=panel.legend_columns, **options)
    _finish_legend(legend, labels, f"{panel.id}/legend")


def _draw_global_legend(figure, spec: FigureSpec, drawn: list[_Drawn]) -> None:
    unique = {style: (handle, label) for d in drawn for style, handle, label in reversed(d.legend)}
    ordered = [unique.pop(style) for d in drawn for style, _, _ in d.legend if style in unique]
    if not ordered:
        return
    handles, labels = zip(*ordered, strict=True)
    legend = figure.legend(
        handles, labels, loc=GLOBAL_LEGEND[spec.global_legend], ncols=spec.global_legend_columns
    )
    _finish_legend(legend, labels, "global/legend")


def _finish_legend(legend, labels, gid: str) -> None:
    legend.set_zorder(100)
    legend.set_gid(gid)
    for text, label in zip(legend.get_texts(), labels, strict=True):
        text.set_text(label)  # keeps labels that start with "_"
    for handle in legend.legend_handles:  # a huge marker would cover the neighbouring text
        if hasattr(handle, "get_sizes"):
            handle.set_sizes([min(size, LEGEND_MARKER**2) for size in handle.get_sizes()])
        elif hasattr(handle, "get_markersize"):
            handle.set_markersize(min(handle.get_markersize(), LEGEND_MARKER))


def _hide_inner_labels(spec: FigureSpec, drawn: list[_Drawn]) -> None:
    for index, state in enumerate(drawn):
        row, col = divmod(index, spec.cols)
        if spec.share_x and row < spec.rows - 1:
            state.ax.tick_params(axis="x", labelbottom=False)
            state.ax.set_xlabel("")
        if spec.share_y and col > 0:
            state.ax.tick_params(axis="y", labelleft=False)
            state.ax.set_ylabel("")
        if spec.share_y and col < spec.cols - 1 and state.right is not None:
            state.right.tick_params(axis="y", labelright=False)
            state.right.set_ylabel("")


def _check_shared_limits(spec: FigureSpec, diagnostics) -> None:
    for shared, attribute, name in ((spec.share_x, "x_axis", "X"), (spec.share_y, "y_axis", "Y")):
        if not shared:
            continue
        for bound in ("min", "max"):
            values = {getattr(getattr(p, attribute), bound) for p in spec.panels} - {None}
            if len(values) > 1:
                message = f"Eixo {name} compartilhado com limites diferentes: vale o último."
                diagnostics.append(Diagnostic("warning", message))


def _check_units(panel: PanelSpec, units, diagnostics) -> None:
    for side, title in (("left", "esquerdo"), ("right", "direito")):
        declared = set()
        for layer in panel.layers:
            if layer.visible and layer.axis == side and layer.kind in DATA_KINDS:
                declared |= {units.get(layer.source, {}).get(c, "") for c in (layer.y, layer.y2)}
        declared.discard("")
        if len(declared) > 1:
            message = f"Eixo Y {title} com unidades diferentes: {', '.join(sorted(declared))}."
            diagnostics.append(Diagnostic("warning", message))
