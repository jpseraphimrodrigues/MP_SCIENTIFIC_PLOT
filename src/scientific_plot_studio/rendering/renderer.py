"""The only drawing path: preview and export both call render(). No Qt, no pyplot."""

from collections.abc import Mapping
from contextlib import AbstractContextManager
from dataclasses import dataclass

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
    spec: FigureSpec, tables: Mapping[str, pd.DataFrame], figure: Figure | None = None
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
    return figure, diagnostics


def _draw_panel(ax, panel: PanelSpec, tables, diagnostics) -> None:
    handles, labels = [], []
    for index, layer in enumerate(panel.layers):
        if not layer.visible:
            continue
        name = layer.label or layer.y
        data = _resolve(layer, name, tables, diagnostics)
        if data is None:
            continue
        handle = _draw_layer(ax, layer, *data, color=layer.color or f"C{index % 10}")
        if layer.in_legend:
            handles.append(handle)
            labels.append(name)

    ax.set_title(panel.title)
    ax.set_xlabel(panel.x_axis.label)
    ax.set_ylabel(panel.y_axis.label)
    ax.set_xlim(panel.x_axis.min, panel.x_axis.max)
    ax.set_ylim(panel.y_axis.min, panel.y_axis.max)
    if panel.grid:
        ax.grid(True, linestyle="--", alpha=0.4)
    if panel.legend and handles:
        ax.legend(handles, labels, ncols=panel.legend_columns, loc=panel.legend_location)


def _resolve(layer: LayerSpec, name: str, tables, diagnostics):
    table = tables.get(layer.source)
    if table is None:
        diagnostics.append(Diagnostic("error", f"{name}: fonte de dados ausente"))
        return None
    for column in (layer.x, layer.y):
        if column not in table.columns:
            diagnostics.append(Diagnostic("error", f"{name}: coluna '{column}' não existe"))
            return None
    x, y = table[layer.x], table[layer.y]
    if not pd.api.types.is_numeric_dtype(y):
        diagnostics.append(Diagnostic("error", f"{name}: coluna Y '{layer.y}' não é numérica"))
        return None
    return x.to_numpy(), y.to_numpy(dtype=np.float64, na_value=np.nan)


def _draw_layer(ax, layer: LayerSpec, x, y, color: str):
    return ax.plot(
        x,
        y,
        color=color,
        linewidth=layer.linewidth,
        linestyle=layer.linestyle,
        marker=layer.marker,
        markersize=layer.markersize,
        alpha=layer.alpha,
    )[0]
