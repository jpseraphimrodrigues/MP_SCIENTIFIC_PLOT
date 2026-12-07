import operator
import re

import numpy as np
import pandas as pd

from ..models import FilterSpec
from .importer import ISO_DATE

OPERATORS = {
    "==": operator.eq,
    "!=": operator.ne,
    "<": operator.lt,
    "<=": operator.le,
    ">": operator.gt,
    ">=": operator.ge,
}


def filter_mask(table: pd.DataFrame, filters: list[FilterSpec]) -> np.ndarray:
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
