"""Publication sizes and palettes. Illustrative starting points, not a journal's rules."""

import uuid

from .spec import DATA_KINDS, FigureSpec, LayerSpec

# name: label, width mm, height mm, font pt
SIZE_PRESETS = {
    "coluna": ("Coluna simples (85 mm)", 85, 62, 8),
    "pagina": ("Coluna dupla (180 mm)", 180, 100, 9),
    "apresentacao": ("Apresentação (254 mm)", 254, 143, 14),
}
PALETTES = {"padrao": "Padrão", "distinta": "Distinguível (Okabe-Ito)", "mono": "Monocromática"}

_DEFAULT = ["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd", "#8c564b", "#e377c2"]
_DISTINCT = ["#0072b2", "#e69f00", "#009e73", "#d55e00", "#cc79a7", "#56b4e9", "#000000"]
_GRAYS = ["#000000", "#555555", "#999999", "#333333", "#777777", "#bbbbbb"]
_LINES = ["-", "--", "-.", ":"]
_MARKERS = ["o", "s", "^", "D", "v", "x"]
_HATCHES = ["", "//", "..", "xx", "\\\\", "++"]


def apply_size_preset(figure: FigureSpec, name: str) -> None:
    _, width, height, font = SIZE_PRESETS[name]
    figure.width_in, figure.height_in = width / 25.4, height / 25.4
    figure.font_size = float(font)


def apply_palette(figure: FigureSpec, name: str) -> None:
    """Same series name, same style in every panel; monochrome never relies on colour alone."""
    order: dict[str, int] = {}
    for panel in figure.panels:
        for layer in panel.layers:
            if layer.kind not in DATA_KINDS:
                continue
            index = order.setdefault(layer.label or layer.y, len(order))
            colors = {"padrao": _DEFAULT, "distinta": _DISTINCT, "mono": _GRAYS}[name]
            layer.color = colors[index % len(colors)]
            if name == "mono":
                layer.linestyle = _LINES[index % len(_LINES)]
                if layer.kind in ("line", "step", "scatter"):
                    layer.marker = _MARKERS[index % len(_MARKERS)]
                if layer.kind in ("bar", "area"):
                    layer.hatch = _HATCHES[index % len(_HATCHES)]
                    layer.edgecolor = "#000000"


def new_reference(kind: str) -> LayerSpec:
    if kind == "rect":
        return LayerSpec(
            id=uuid.uuid4().hex[:8],
            kind=kind,
            value=0.0,
            value2=1.0,
            y_start=0.0,
            y_end=1.0,
            color="#2c3e50",
            fill=False,
        )
    band = kind in ("hspan", "vspan")
    return LayerSpec(
        id=uuid.uuid4().hex[:8],
        kind=kind,
        value=0.0,
        value2=1.0 if band else None,
        color="#c0392b",
        linestyle="-" if band else "--",
        alpha=0.2 if band else 1.0,
    )


def new_annotation(source: str) -> LayerSpec:
    return LayerSpec(
        id=uuid.uuid4().hex[:8],
        kind="text",
        source=source,
        text="Texto",
        value=0.02,
        value2=0.98,
        color="#000000",
    )
