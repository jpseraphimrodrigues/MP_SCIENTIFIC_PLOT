"""Turn a data layer into arrays: filters and validity checks, never altering the table."""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from ..data.filters import filter_mask
from ..models import LayerSpec


@dataclass(frozen=True)
class Diagnostic:
    level: str  # "error" (layer not drawn) or "warning"
    message: str


@dataclass
class Series:
    x: np.ndarray
    y: np.ndarray
    y2: np.ndarray | None
    kind: str  # of X: "número", "data" or "texto"
    base: np.ndarray | None = None  # floating bars
    color: np.ndarray | None = None  # value of each item on the colour scale


def resolve(layer: LayerSpec, name: str, tables, diagnostics: list[Diagnostic]) -> Series | None:
    def error(message: str) -> None:
        diagnostics.append(Diagnostic("error", f"{name}: {message}"))

    def warning(message: str) -> None:
        diagnostics.append(Diagnostic("warning", f"{name}: {message}"))

    table = tables.get(layer.source)
    if table is None:
        return error("fonte de dados ausente")
    y_columns = [layer.y] + ([layer.y2] if layer.kind == "area" and layer.y2 else [])
    extra = {
        "base": layer.base_column if layer.kind == "bar" else "",
        "color": layer.color_column if layer.kind in ("bar", "scatter") else "",
    }
    y_columns_all = [*y_columns, *(c for c in extra.values() if c)]
    for column in [layer.x, *y_columns_all]:
        if column not in table.columns:
            return error(f"coluna '{column}' não existe")
    for column in y_columns_all:
        if not pd.api.types.is_numeric_dtype(table[column]):
            return error(f"coluna Y '{column}' não é numérica")

    if layer.filters:
        try:
            mask = filter_mask(table, layer.filters)
        except ValueError as problem:
            return error(str(problem))
        if not mask.any():
            return error("o filtro não deixou nenhuma linha")
        warning(f"filtro ativo: {mask.sum()} de {len(table)} linhas")
        table = table[mask]

    x = table[layer.x]
    ys = [table[c].to_numpy(dtype=np.float64, na_value=np.nan) for c in y_columns]

    if pd.api.types.is_datetime64_any_dtype(x):
        kind, values = "data", x.to_numpy()
    elif pd.api.types.is_numeric_dtype(x):
        kind, values = "número", x.to_numpy(dtype=np.float64, na_value=np.nan)
    else:
        # Matplotlib would merge equal categories into one position: that is aggregation.
        # floating segments are the exception: several rows share a category on purpose
        if x.isna().any() or (x.duplicated().any() and not extra["base"]):
            return error(f"coluna X '{layer.x}' é texto com valores repetidos ou ausentes")
        kind, values = "texto", x.astype(str).to_numpy()

    if kind != "texto":
        present = x.dropna()
        problems = []
        if len(present) < len(x):
            problems.append(f"{len(x) - len(present)} ausentes")
        if not present.is_monotonic_increasing:
            problems.append("fora de ordem")
        if present.duplicated().any() and not extra["base"]:
            problems.append("repetidos")
        if problems:
            warning(f"valores de X {', '.join(problems)} (nada foi alterado)")
    if any(np.isinf(y).any() for y in ys):
        warning("valores infinitos não são desenhados")
    series = Series(values, ys[0], ys[1] if len(ys) > 1 else None, kind)
    for name, column in extra.items():
        if column:
            setattr(series, name, table[column].to_numpy(dtype=np.float64, na_value=np.nan))
    if series.color is not None and not np.isfinite(series.color).all():
        warning("itens sem valor de cor aparecem em cinza")
    return series
