from collections.abc import Mapping
from pathlib import Path

import matplotlib
import pandas as pd

from ..models import FigureSpec, validate_figure
from ..persistence.atomic import atomic_path
from .renderer import layout_check, render, style_context
from .series import Diagnostic

EXPORT_FORMATS = ("png", "svg", "pdf")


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
    # pdf.fonttype 42 embeds TrueType, so text stays editable in the PDF
    with style_context(), matplotlib.rc_context({"pdf.fonttype": 42}), layout_check(diagnostics):
        with atomic_path(path) as temporary:
            figure.savefig(temporary, format=file_format, dpi=spec.dpi)
    return diagnostics
