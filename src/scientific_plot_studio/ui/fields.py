"""Labels and small input helpers shared by the inspectors."""

import math

from matplotlib.dates import date2num, num2date
from PySide6.QtWidgets import QDoubleSpinBox, QLineEdit

KINDS = {
    "line": "Linha",
    "step": "Degraus",
    "scatter": "Dispersão",
    "bar": "Barra",
    "area": "Área / entre curvas",
    "hline": "Referência horizontal",
    "vline": "Referência vertical",
    "hspan": "Faixa horizontal",
    "vspan": "Faixa vertical",
    "rect": "Retângulo",
    "text": "Anotação / estatísticas",
    "zoom": "Caixa de zoom",
}


def spin(minimum: float, maximum: float, step: float, decimals: int = 2) -> QDoubleSpinBox:
    box = QDoubleSpinBox(decimals=decimals, singleStep=step)
    box.setRange(minimum, maximum)
    return box


def number_text(value: float | None) -> str:
    return "" if value is None else f"{value:.15g}".replace(".", ",")


def date_text(value: float | None) -> str:
    return "" if value is None else num2date(value).strftime("%Y-%m-%d %H:%M")


def mark(widget, problem: str) -> None:
    widget.setStyleSheet("border: 1px solid red;" if problem else "")
    widget.setToolTip(problem)


def parse_number(widget: QLineEdit, text: str) -> tuple[bool, float | None]:
    """Accept decimal comma; mark the field instead of applying something invalid."""
    try:
        value = float(text.strip().replace(",", ".")) if text.strip() else None
        if value is not None and not math.isfinite(value):
            raise ValueError
    except ValueError:
        mark(widget, "Digite um número.")
        return False, None
    mark(widget, "")
    return True, value


def filter_text(value) -> str:
    """A cell value written the way a filter reads it back."""
    if hasattr(value, "strftime"):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(value, str):
        return value
    return f"{float(value):.15g}"


def parse_date(text: str) -> float | None:
    """Matplotlib date number of an ISO date, or None."""
    import re

    import pandas as pd

    from ..data.importer import ISO_DATE

    if not re.fullmatch(ISO_DATE, text.strip()):
        return None
    try:
        return float(date2num(pd.Timestamp(text.strip())))
    except ValueError:
        return None
