"""The only drawing path: preview and export both call render(). No Qt, no pyplot."""

import warnings
from collections.abc import Iterator, Mapping
from contextlib import AbstractContextManager, contextmanager

import matplotlib.style
import pandas as pd
from matplotlib.figure import Figure

from ..models import REFERENCE_KINDS, AxisSpec, FigureSpec, PanelSpec
from .layers import draw_data, draw_reference, layout_bars
from .series import Diagnostic, Series, resolve


def style_context() -> AbstractContextManager:
    """Ignore the user's matplotlibrc, so a project renders the same everywhere."""
    return matplotlib.style.context("default")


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
    with style_context():
        if figure is None:
            figure = Figure(figsize=(spec.width_in, spec.height_in), dpi=spec.dpi)
        figure.clear()
        figure.set_layout_engine("constrained")
        if spec.title:
            figure.suptitle(spec.title)
        panel = spec.panels[0]
        _draw_panel(figure.add_subplot(), panel, tables, units or {}, diagnostics)
        _check_units(panel, units or {}, diagnostics)
    return figure, diagnostics


def _draw_panel(ax, panel: PanelSpec, tables, units, diagnostics) -> None:
    visible = [layer for layer in panel.layers if layer.visible]
    right = ax.twinx() if any(layer.axis == "right" for layer in visible) else None
    series, x_kind = _resolve_all(ax, visible, tables, diagnostics)
    bars = layout_bars(ax, panel, series, units, diagnostics)

    handles, labels = [], []
    for index, layer in enumerate(panel.layers):
        if not layer.visible:
            continue
        target = right if layer.axis == "right" else ax
        color = layer.color or f"C{index % 10}"
        if layer.kind in REFERENCE_KINDS:
            name = layer.label  # unnamed references stay out of the legend
            if layer.kind in ("vline", "vspan") and x_kind in ("data", "texto"):
                message = f"{name or 'Referência vertical'}: só é suportada em X numérico"
                diagnostics.append(Diagnostic("error", message))
                continue
            handle = draw_reference(target, layer, color)
        else:
            name = layer.label or layer.y
            if layer.id not in series or (layer.kind == "bar" and layer.id not in bars):
                continue
            handle = draw_data(target, layer, series[layer.id], bars.get(layer.id), color)
        if layer.in_legend and name:
            handles.append(handle)
            labels.append(name)

    ax.set_axisbelow(True)
    ax.set_title(panel.title)
    ax.set_xlabel(panel.x_axis.label)
    if (panel.x_axis.min, panel.x_axis.max) != (None, None):
        if x_kind in ("data", "texto"):
            message = f"Limites manuais de X não se aplicam a eixo de {x_kind}."
            diagnostics.append(Diagnostic("warning", message))
        else:
            ax.set_xlim(panel.x_axis.min, panel.x_axis.max)
    _apply_y(ax, panel.y_axis, diagnostics)
    if right is not None:
        _apply_y(right, panel.y2_axis, diagnostics)
    if panel.grid:
        ax.grid(True, linestyle="--", alpha=0.4)
    if panel.legend and handles:
        # on the upper axes, otherwise right-axis artists would cover it
        _draw_legend(right or ax, panel, handles, labels)


def _resolve_all(ax, layers, tables, diagnostics) -> tuple[dict[str, Series], str | None]:
    series: dict[str, Series] = {}
    x_kind = None  # the first drawn layer defines what the X axis means
    for layer in layers:
        if layer.kind in REFERENCE_KINDS:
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


def _apply_y(ax, axis: AxisSpec, diagnostics) -> None:
    ax.set_ylabel(axis.label)
    ax.set_ylim(axis.min, axis.max)
    if (axis.min is None) != (axis.max is None) and ax.yaxis_inverted():
        message = "Eixo Y invertido pelo limite manual: informe também o outro limite."
        diagnostics.append(Diagnostic("warning", message))


def _draw_legend(ax, panel: PanelSpec, handles, labels) -> None:
    # outside legends belong to the figure, so the layout also reserves room next to a right axis
    outside = {"outside right": "outside center right", "outside bottom": "outside lower center"}
    if panel.legend_location in outside:
        owner, location = ax.figure, outside[panel.legend_location]
    else:
        owner, location = ax, panel.legend_location
    legend = owner.legend(handles, labels, ncols=panel.legend_columns, loc=location)
    legend.set_zorder(100)
    for text, label in zip(legend.get_texts(), labels, strict=True):
        text.set_text(label)


def _check_units(panel: PanelSpec, units, diagnostics) -> None:
    for side, title in (("left", "esquerdo"), ("right", "direito")):
        declared = set()
        for layer in panel.layers:
            if layer.visible and layer.axis == side and layer.kind not in REFERENCE_KINDS:
                declared |= {units.get(layer.source, {}).get(c, "") for c in (layer.y, layer.y2)}
        declared.discard("")
        if len(declared) > 1:
            message = f"Eixo Y {title} com unidades diferentes: {', '.join(sorted(declared))}."
            diagnostics.append(Diagnostic("warning", message))
