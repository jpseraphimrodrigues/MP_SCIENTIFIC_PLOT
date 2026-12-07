"""Numbers shown in annotation boxes. Refuse rather than guess; never change the table."""

import numpy as np
import pandas as pd

from ..models import StatSpec

HOURS_PER = {"h": 1.0, "min": 1 / 60, "s": 1 / 3600}


class StatisticError(ValueError):
    """The statistic cannot be computed (message is shown to the user)."""


def compute(stat: StatSpec, table: pd.DataFrame) -> tuple[float, list[str]]:
    """Return the value and notes about anything left out of the computation."""
    y = numbers(table, stat.column)
    if stat.op == "integral":
        return _integral(stat, table, y)

    present = np.isfinite(y)
    if stat.op == "rmse":
        reference = numbers(table, stat.reference)
        present &= np.isfinite(reference)
        y = y - reference
    values = y[present]
    notes = []
    if len(values) < len(y):
        notes.append(f"{len(y) - len(values)} valor(es) ausente(s) ou infinito(s) fora do cálculo")
    if values.size == 0 or (stat.op == "std" and values.size <= stat.ddof):
        raise StatisticError("não há valores suficientes")
    if stat.op == "rmse":
        return float(np.sqrt(np.mean(values**2))), notes
    if stat.op == "std":
        return float(np.std(values, ddof=stat.ddof)), notes
    return float(getattr(np, stat.op)(values)), notes


def numbers(table: pd.DataFrame, column: str) -> np.ndarray:
    if column not in table.columns:
        raise StatisticError(f"coluna '{column}' não existe")
    if not pd.api.types.is_numeric_dtype(table[column]):
        raise StatisticError(f"coluna '{column}' não é numérica")
    return table[column].to_numpy(dtype=np.float64, na_value=np.nan)


def elapsed_hours(table: pd.DataFrame, column: str, time_unit: str):
    """The time column and the same instants as a number of hours."""
    if column not in table.columns:
        raise StatisticError(f"coluna de tempo '{column}' não existe")
    time = table[column]
    if pd.api.types.is_datetime64_any_dtype(time):
        if time.isna().any():
            raise StatisticError("há instantes ausentes")
        return time, (time - time.iloc[0]).dt.total_seconds().to_numpy() / 3600
    return time, numbers(table, column) * HOURS_PER[time_unit]


def _integral(stat: StatSpec, table: pd.DataFrame, y: np.ndarray) -> tuple[float, list[str]]:
    """Time integral in value·hour."""
    time, hours = elapsed_hours(table, stat.x, stat.time_unit)
    if not (np.isfinite(y).all() and np.isfinite(hours).all()):
        raise StatisticError("há lacunas: a integral não atravessa valores ausentes")
    steps = np.diff(hours)
    if (steps <= 0).any():
        raise StatisticError("o tempo precisa ser estritamente crescente")

    if stat.method == "trapezoid":
        if len(y) < 2:
            raise StatisticError("a regra do trapézio precisa de duas amostras")
        return float(np.sum((y[1:] + y[:-1]) / 2 * steps)), []

    # each sample is the value over one interval; one of them has no neighbour to delimit it
    values = y[:-1] if stat.method == "left" else y[1:]
    total = float(np.sum(values * steps))
    open_sample = y[-1] if stat.method == "left" else y[0]
    if stat.last_duration is None:
        which = "última" if stat.method == "left" else "primeira"
        return total, [f"{which} amostra fora da integral (duração não informada)"]
    duration = stat.last_duration * (
        1.0 if pd.api.types.is_datetime64_any_dtype(time) else HOURS_PER[stat.time_unit]
    )
    return total + float(open_sample * duration), []
