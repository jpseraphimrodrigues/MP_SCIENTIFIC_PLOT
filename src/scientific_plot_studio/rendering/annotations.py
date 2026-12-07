"""Text boxes: manual text, linked statistics and optional arrow."""

from ..data.statistics import StatisticError, compute
from ..models import LayerSpec
from .series import Diagnostic, filter_mask

COORDINATE_SYSTEMS = {"axes": "axes fraction", "data": "data", "figure": "figure fraction"}


def annotation_text(layer: LayerSpec, tables, diagnostics: list[Diagnostic]) -> str:
    lines = [layer.text] if layer.text else []
    for stat in layer.stats:
        label = stat.label or f"{stat.op}({stat.column})"
        try:
            table = tables.get(layer.source)
            if table is None:
                raise StatisticError("fonte de dados ausente")
            if layer.filters:
                table = table[filter_mask(table, layer.filters)]
            value, notes = compute(stat, table)
        except ValueError as error:  # StatisticError and invalid filters
            diagnostics.append(Diagnostic("error", f"{label}: {error}"))
            lines.append(f"{label}: indisponível")
            continue
        diagnostics += [Diagnostic("warning", f"{label}: {note}") for note in notes]
        lines.append(f"{label}: {value:.{stat.decimals}f} {stat.unit}".rstrip())
    return "\n".join(lines)


def draw_annotation(ax, layer: LayerSpec, content: str, data_axes):
    position = (layer.value, layer.value2)
    system = COORDINATE_SYSTEMS[layer.coords]
    # in fraction coordinates the box grows towards the inside of the panel
    inside = layer.coords != "data"
    options = {
        "ha": "right" if inside and layer.value > 0.5 else "left",
        "va": "top" if inside and layer.value2 > 0.5 else "bottom",
        "color": layer.color or "black",
        "zorder": 90 if layer.zorder is None else layer.zorder,
    }
    if layer.monospace:
        options["family"] = "monospace"
    if layer.boxed:
        options["bbox"] = {
            "boxstyle": "round",
            "facecolor": "white",
            "edgecolor": "#999999",
            "alpha": layer.alpha,
        }
    if layer.arrow_x is None:
        return ax.annotate(content, xy=position, xycoords=system, **options)
    return ax.annotate(
        content,
        xy=(layer.arrow_x, layer.arrow_y),
        xycoords=data_axes.transData,  # ax may be the other Y axis, drawn on top
        xytext=position,
        textcoords=system,
        arrowprops={"arrowstyle": "->", "color": options["color"]},
        **options,
    )
