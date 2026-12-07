"""Turn a data layer into arrays: filters and validity checks, never altering the table."""

import operator
import re
from dataclasses import dataclass

import numpy as np
import pandas as pd

from ..data.importer import ISO_DATE
from ..models import FilterSpec, LayerSpec

OPERATORS = {
    "==": operator.eq,
    "!=": operator.ne,
    "<": operator.lt,
    "<=": operator.le,
    ">": operator.gt,
    ">=": operator.ge,
}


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


def resolve(layer: LayerSpec, name: str, tables, diagnostics: list[Diagnostic]) -> Series | None:
    def error(message: str) -> None:
        diagnostics.append(Diagnostic("error", f"{name}: {message}"))

    def warning(message: str) -> None:
        diagnostics.append(Diagnostic("warning", f"{name}: {message}"))

    table = tables.get(layer.source)
    if table is None:
        return error("fonte de dados ausente")
    y_columns = [layer.y] + ([layer.y2] if layer.kind == "area" and layer.y2 else [])
    for column in [layer.x, *y_columns]:
        if column not in table.columns:
            return error(f"coluna '{column}' não existe")
    for column in y_columns:
        if not pd.api.types.is_numeric_dtype(table[column]):
            return error(f"coluna Y '{column}' não é numérica")

    if layer.filters:
        try:
            mask = _filter_mask(table, layer.filters)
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
            warning(f"valores de X {', '.join(problems)} (nada foi alterado)")
    if any(np.isinf(y).any() for y in ys):
        warning("valores infinitos não são desenhados")
    return Series(values, ys[0], ys[1] if len(ys) > 1 else None, kind)


def _filter_mask(table: pd.DataFrame, filters: list[FilterSpec]) -> np.ndarray:
    """Rows matching every filter. A missing value never matches."""
    mask = np.ones(len(table), dtype=bool)
    for rule in filters:
        if rule.column not in table.columns:
            raise ValueError(f"coluna de filtro '{rule.column}' não existe")
        column = table[rule.column]
        target: object = rule.value
        if pd.api.types.is_datetime64_any_dtype(column):
            if not re.fullmatch(ISO_DATE, rule.value):
                raise ValueError("data do filtro deve ser AAAA-MM-DD [HH:MM]")
            target = pd.Timestamp(rule.value)
        elif pd.api.types.is_numeric_dtype(column):
            try:
                target = float(rule.value.replace(",", "."))
            except ValueError:
                raise ValueError(f"valor de filtro não numérico: '{rule.value}'") from None
        elif rule.op not in ("==", "!="):
            raise ValueError(f"coluna de texto '{rule.column}' só aceita == ou !=")
        matches = OPERATORS[rule.op](column, target).to_numpy(dtype=bool, na_value=False)
        mask &= matches & column.notna().to_numpy()
    return mask
