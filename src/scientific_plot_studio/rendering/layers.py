"""Draw one layer, and lay out grouped and stacked bars."""

from dataclasses import dataclass

import matplotlib
import numpy as np
import pandas as pd
from matplotlib.cm import ScalarMappable
from matplotlib.colors import Normalize
from matplotlib.patches import Rectangle

from ..models import LayerSpec, PanelSpec
from .series import Diagnostic, Series

# default order: bands behind, then areas, bars, references and, in front, lines and points
ZORDER = {
    "hspan": 0.5,
    "vspan": 0.5,
    "area": 1,
    "bar": 2,
    "hline": 2.5,
    "vline": 2.5,
    "rect": 2.8,
    "line": 3,
    "step": 3,
    "scatter": 3,
}


@dataclass
class Bar:
    position: np.ndarray
    height: np.ndarray
    bottom: np.ndarray | float
    width: float


def layout_bars(
    ax,
    panel: PanelSpec,
    series: dict[str, Series],
    units,
    diagnostics: list[Diagnostic],
) -> dict[str, Bar]:
    """Side-by-side slots (one per stack or lone layer) with positive/negative stacking."""
    slots: dict[tuple, list[LayerSpec]] = {}
    for layer in panel.layers:
        if layer.kind == "bar" and layer.id in series:
            if layer.base_column and layer.stack:
                name = layer.label or layer.y
                message = f"{name}: barra com base em coluna não participa de pilha"
                diagnostics.append(Diagnostic("error", message))
                continue
            key = (layer.axis, "stack", layer.stack) if layer.stack else (layer.axis, layer.id)
            members = slots.setdefault(key, [])
            if members and not _compatible(layer, members, series, units, diagnostics):
                continue
            members.append(layer)
    if not slots:
        return {}

    def positions(layer: LayerSpec) -> np.ndarray:
        data = series[layer.id]
        if data.kind == "número":
            return data.x
        return np.asarray(ax.xaxis.convert_units(data.x), dtype=np.float64)

    members_x = np.concatenate([positions(m) for members in slots.values() for m in members])
    steps = np.diff(np.unique(members_x[np.isfinite(members_x)]))
    step = steps.min() if steps.size else 1.0
    count = len(slots) if panel.group_bars else 1
    group_width = max(m.bar_width for members in slots.values() for m in members) * step

    bars: dict[str, Bar] = {}
    for index, members in enumerate(slots.values()):
        offset = (index - (count - 1) / 2) * group_width / count if count > 1 else 0.0
        if not members[0].stack:
            layer = members[0]
            y, base = series[layer.id].y, series[layer.id].base
            if base is None:
                height = np.where(np.isfinite(y), y - layer.baseline, np.nan)  # inf breaks bars
                base = layer.baseline
            else:
                height = np.where(np.isfinite(y) & np.isfinite(base), y, np.nan)
                base = np.where(np.isfinite(base), base, 0.0)  # height NaN: nothing is drawn
            width = group_width / count if count > 1 else layer.bar_width * step
            bars[layer.id] = Bar(positions(layer) + offset, height, base, width)
            continue

        # a missing component would silently count as zero: leave the whole column empty
        valid = np.logical_and.reduce([np.isfinite(series[m.id].y) for m in members])
        if not valid.all():
            message = (
                f"Pilha '{members[0].stack}': {(~valid).sum()} posição(ões) com componente "
                "ausente não foram desenhadas."
            )
            diagnostics.append(Diagnostic("warning", message))
        if any(m.baseline for m in members):
            message = f"Pilha '{members[0].stack}': empilhamento parte de zero (base ignorada)."
            diagnostics.append(Diagnostic("warning", message))
        above = np.zeros(len(valid))
        below = np.zeros(len(valid))
        for layer in members:
            height = np.where(valid, series[layer.id].y, np.nan)
            bottom = np.where(height >= 0, above, below)
            width = group_width / count if count > 1 else members[0].bar_width * step
            bars[layer.id] = Bar(positions(layer) + offset, height, bottom, width)
            above = above + np.where(height > 0, height, 0)
            below = below + np.where(height < 0, height, 0)
    return bars


def _compatible(layer, members, series, units, diagnostics) -> bool:
    name = layer.label or layer.y
    if not pd.Series(series[layer.id].x).equals(pd.Series(series[members[0].id].x)):
        message = f"{name}: valores de X diferentes do restante da pilha '{layer.stack}'"
        diagnostics.append(Diagnostic("error", message))
        return False
    declared = {units.get(m.source, {}).get(m.y, "") for m in [*members, layer]} - {""}
    if len(declared) > 1:
        message = f"{name}: unidade incompatível com a pilha ({', '.join(sorted(declared))})"
        diagnostics.append(Diagnostic("error", message))
        return False
    return True


def _fill_style(layer: LayerSpec, color: str, outline: bool) -> dict:
    edge = layer.edgecolor or (color if outline or layer.hatch or not layer.fill else "none")
    return {
        "facecolor": color if layer.fill else "none",
        "edgecolor": edge,
        "hatch": layer.hatch or None,
        "alpha": layer.alpha,
        "linewidth": 0 if edge == "none" else layer.linewidth,
    }


def color_scale(layer: LayerSpec, data: Series) -> ScalarMappable:
    present = data.color[np.isfinite(data.color)]
    found = (present.min(), present.max()) if present.size else (0.0, 1.0)
    low = found[0] if layer.color_min is None else layer.color_min
    high = found[1] if layer.color_max is None else layer.color_max
    if low > high:  # a single fixed limit beyond the data
        low = high = layer.color_min if layer.color_min is not None else layer.color_max
    cmap = matplotlib.colormaps[layer.colormap].with_extremes(bad="#bbbbbb")
    return ScalarMappable(Normalize(low, high), cmap)


def draw_data(ax, layer: LayerSpec, data: Series, bar: Bar | None, color: str):
    zorder = ZORDER[layer.kind] if layer.zorder is None else layer.zorder
    if layer.kind == "bar":
        style = _fill_style(layer, color, outline=False)
        if data.color is not None and layer.fill:
            scale = color_scale(layer, data)
            style["facecolor"] = scale.to_rgba(np.ma.masked_invalid(data.color))
        return ax.bar(
            bar.position, bar.height, bar.width, bottom=bar.bottom, zorder=zorder, **style
        )
    if layer.kind == "area":
        other = layer.baseline if data.y2 is None else data.y2
        where = None
        if layer.condition:
            where = data.y > other if layer.condition == "greater" else data.y < other
        return ax.fill_between(
            data.x,
            data.y,
            other,
            where=where,
            interpolate=layer.interpolate and where is not None,
            zorder=zorder,
            **_fill_style(layer, color, outline=True),
        )
    if layer.kind == "scatter":
        options = {"color": color}
        if data.color is not None:
            scale = color_scale(layer, data)
            options = {"c": scale.to_rgba(np.ma.masked_invalid(data.color))}
        marker = layer.marker or "o"
        if marker in ("x", "+", "_"):  # stroke-only markers
            options["linewidths"] = layer.linewidth
        return ax.scatter(
            data.x,
            data.y,
            s=layer.markersize**2,
            marker=marker,
            alpha=layer.alpha,
            zorder=zorder,
            **options,
        )
    style = {
        "color": color,
        "linewidth": layer.linewidth,
        "linestyle": layer.linestyle,
        "marker": layer.marker,
        "markersize": layer.markersize,
        "alpha": layer.alpha,
        "zorder": zorder,
    }
    if layer.kind == "step":
        return ax.step(data.x, data.y, where=layer.step_where, **style)[0]
    return ax.plot(data.x, data.y, **style)[0]


def draw_reference(ax, layer: LayerSpec, color: str):
    zorder = ZORDER[layer.kind] if layer.zorder is None else layer.zorder
    if layer.kind in ("hline", "vline"):
        draw = ax.axhline if layer.kind == "hline" else ax.axvline
        return draw(
            layer.value,
            color=color,
            linewidth=layer.linewidth,
            linestyle=layer.linestyle,
            alpha=layer.alpha,
            zorder=zorder,
        )
    style = _fill_style(layer, color, outline=False)
    if layer.kind == "rect":
        width, height = layer.value2 - layer.value, layer.y_end - layer.y_start
        corner = (layer.value, layer.y_start)
        patch = ax.add_patch(Rectangle(corner, width, height, zorder=zorder, **style))
        ax.autoscale_view()
        return patch
    draw = ax.axhspan if layer.kind == "hspan" else ax.axvspan
    return draw(layer.value, layer.value2, zorder=zorder, **style)
