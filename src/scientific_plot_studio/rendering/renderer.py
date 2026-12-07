"""The only drawing path: preview and export both call render(). No Qt, no pyplot."""

from collections.abc import Mapping
from contextlib import AbstractContextManager
from dataclasses import dataclass

import matplotlib.dates
import matplotlib.style
import numpy as np
import pandas as pd
from matplotlib.figure import Figure

from ..models import FigureSpec, LayerSpec, PanelSpec


@dataclass(frozen=True)
class Diagnostic:
    level: str  # "error" (layer not drawn) or "warning"
    message: str


def style_context() -> AbstractContextManager:
    """Ignore the user's matplotlibrc, so a project renders the same everywhere."""
    return matplotlib.style.context("default")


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
        _draw_panel(figure.add_subplot(), panel, tables, diagnostics)
        _check_units(panel, units or {}, diagnostics)
    return figure, diagnostics


def _draw_panel(ax, panel: PanelSpec, tables, diagnostics) -> None:
    handles, labels = [], []
    x_kind = None  # the first drawn layer defines what the X axis means
    bars = 0
    for index, layer in enumerate(panel.layers):
        if not layer.visible:
            continue
        name = layer.label or layer.y
        data = _resolve(layer, name, tables, diagnostics)
        if data is None:
            continue
        x, y, kind = data
        if x_kind not in (None, kind):
            message = f"{name}: eixo X de tipo {kind} não combina com {x_kind}"
            diagnostics.append(Diagnostic("error", message))
            continue
        x_kind = kind
        bars += layer.kind == "bar"
        handle = _draw_layer(ax, layer, x, y, kind, color=layer.color or f"C{index % 10}")
        if layer.in_legend:
            handles.append(handle)
            labels.append(name)
    if bars > 1:
        message = "Barras sobrepostas: agrupar e empilhar ainda não está disponível."
        diagnostics.append(Diagnostic("warning", message))

    ax.set_axisbelow(True)
    ax.set_title(panel.title)
    ax.set_xlabel(panel.x_axis.label)
    ax.set_ylabel(panel.y_axis.label)
    if (panel.x_axis.min, panel.x_axis.max) != (None, None):
        if x_kind in ("data", "texto"):
            message = f"Limites manuais de X não se aplicam a eixo de {x_kind}."
            diagnostics.append(Diagnostic("warning", message))
        else:
            ax.set_xlim(panel.x_axis.min, panel.x_axis.max)
    ax.set_ylim(panel.y_axis.min, panel.y_axis.max)
    if panel.grid:
        ax.grid(True, linestyle="--", alpha=0.4)
    if panel.legend and handles:
        _draw_legend(ax, panel, handles, labels)


def _draw_legend(ax, panel: PanelSpec, handles, labels) -> None:
    placement = {
        "outside right": {"loc": "center left", "bbox_to_anchor": (1.01, 0.5)},
        "outside bottom": {"loc": "upper center", "bbox_to_anchor": (0.5, -0.15)},
    }.get(panel.legend_location, {"loc": panel.legend_location})
    legend = ax.legend(handles, labels, ncols=panel.legend_columns, **placement)
    for text, label in zip(legend.get_texts(), labels, strict=True):
        text.set_text(label)


def _check_units(panel: PanelSpec, units, diagnostics) -> None:
    declared = {
        units.get(layer.source, {}).get(layer.y, "") for layer in panel.layers if layer.visible
    } - {""}
    if len(declared) > 1:
        message = f"Mesmo eixo Y com unidades diferentes: {', '.join(sorted(declared))}."
        diagnostics.append(Diagnostic("warning", message))


def _resolve(layer: LayerSpec, name: str, tables, diagnostics):
    """Return (x, y, x_kind) without sorting, filling or dropping anything, or None."""

    def error(message: str) -> None:
        diagnostics.append(Diagnostic("error", f"{name}: {message}"))

    table = tables.get(layer.source)
    if table is None:
        return error("fonte de dados ausente")
    for column in (layer.x, layer.y):
        if column not in table.columns:
            return error(f"coluna '{column}' não existe")
    x, y = table[layer.x], table[layer.y]
    if not pd.api.types.is_numeric_dtype(y):
        return error(f"coluna Y '{layer.y}' não é numérica")
    y = y.to_numpy(dtype=np.float64, na_value=np.nan)

    if pd.api.types.is_datetime64_any_dtype(x):
        kind, values = "data", x.to_numpy()
    elif pd.api.types.is_numeric_dtype(x):
        kind, values = "número", x.to_numpy(dtype=np.float64, na_value=np.nan)
    else:
        # Matplotlib would merge equal categories into one position: that is aggregation.
        if x.isna().any() or x.duplicated().any():
            return error(f"coluna X '{layer.x}' é texto com valores repetidos ou ausentes")
        kind, values = "texto", x.astype(str).to_numpy()

    if kind != "texto":
        present = x.dropna()
        problems = []
        if len(present) < len(x):
            problems.append(f"{len(x) - len(present)} ausentes")
        if not present.is_monotonic_increasing:
            problems.append("fora de ordem")
        if present.duplicated().any():
            problems.append("repetidos")
        if problems:
            message = f"{name}: valores de X {', '.join(problems)} (nada foi alterado)"
            diagnostics.append(Diagnostic("warning", message))
    if np.isinf(y).any():
        diagnostics.append(Diagnostic("warning", f"{name}: valores infinitos não são desenhados"))
    return values, y, kind


def _bar_width(x, kind: str, fraction: float) -> float:
    if kind == "texto":
        return fraction
    positions = matplotlib.dates.date2num(x) if kind == "data" else x
    steps = np.diff(np.unique(positions[np.isfinite(positions)]))
    return fraction * (steps.min() if steps.size else 1.0)


def _draw_layer(ax, layer: LayerSpec, x, y, kind: str, color: str):
    # default order: areas behind, bars in the middle, lines and points in front
    if layer.kind == "area":
        return ax.fill_between(
            x,
            y,
            layer.baseline,
            color=color,
            alpha=layer.alpha,
            linewidth=layer.linewidth,
            zorder=1,
        )
    if layer.kind == "bar":
        width = _bar_width(x, kind, layer.bar_width)
        height = np.where(np.isfinite(y), y - layer.baseline, np.nan)  # inf breaks bars
        return ax.bar(
            x, height, width, bottom=layer.baseline, color=color, alpha=layer.alpha, zorder=2
        )
    if layer.kind == "scatter":
        return ax.scatter(
            x,
            y,
            s=layer.markersize**2,
            marker=layer.marker or "o",
            color=color,
            alpha=layer.alpha,
            zorder=3,
        )
    return ax.plot(
        x,
        y,
        color=color,
        linewidth=layer.linewidth,
        linestyle=layer.linestyle,
        marker=layer.marker,
        markersize=layer.markersize,
        alpha=layer.alpha,
        zorder=3,
    )[0]
