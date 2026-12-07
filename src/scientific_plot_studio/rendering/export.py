from collections.abc import Mapping
from pathlib import Path

import matplotlib
import pandas as pd
from matplotlib.legend import Legend

from ..models import FigureSpec, validate_figure
from ..persistence.atomic import atomic_path
from .renderer import layout_check, render, style_context
from .series import Diagnostic

EXPORT_FORMATS = ("png", "svg", "pdf", "tif", "tiff", "eps")


def export_figure(
    spec: FigureSpec,
    tables: Mapping[str, pd.DataFrame],
    path: str | Path,
    units: Mapping[str, Mapping[str, str]] | None = None,
    overwrite: bool = False,
) -> list[Diagnostic]:
    path = Path(path)
    file_format = path.suffix.lower().lstrip(".")
    if file_format not in EXPORT_FORMATS:
        raise ValueError(f"Formato não suportado: use {', '.join(EXPORT_FORMATS)}.")
    if path.exists() and not overwrite:
        raise FileExistsError(f"O arquivo já existe: {path.name}")
    validate_figure(spec)
    figure, diagnostics = render(spec, tables, units=units)
    options = {}
    if file_format in ("tif", "tiff"):
        file_format, options = "tiff", {"pil_kwargs": {"compression": "tiff_lzw"}}
    if file_format == "eps":
        diagnostics += _make_opaque(figure)
    # pdf.fonttype 42 embeds TrueType, so text stays editable in the PDF
    with style_context(spec.font_size), matplotlib.rc_context({"pdf.fonttype": 42}):
        with atomic_path(path) as temporary, layout_check(diagnostics):
            figure.savefig(temporary, format=file_format, dpi=spec.dpi, **options)
    return diagnostics


def _make_opaque(figure) -> list[Diagnostic]:
    """PostScript has no transparency: draw opaque and say so."""
    for legend in figure.findobj(Legend):
        legend.get_frame().set_alpha(1)
    translucent = figure.findobj(lambda a: a.get_alpha() is not None and a.get_alpha() < 1)
    if not translucent:
        return []
    for artist in translucent:
        artist.set_alpha(1)
    message = "EPS não suporta transparência: elementos translúcidos foram exportados opacos."
    return [Diagnostic("warning", message)]
