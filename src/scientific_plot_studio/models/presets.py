"""Publication sizes and palettes. Illustrative starting points, not a journal's rules."""

from .spec import ANNOTATION_KINDS, REFERENCE_KINDS, FigureSpec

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
            if layer.kind in ANNOTATION_KINDS or layer.kind in REFERENCE_KINDS:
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
