import pandas as pd
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QFormLayout, QLineEdit, QSpinBox

from ..models import StatSpec
from .fields import parse_number
from .table_model import type_name
from .widgets import combo, search_combo

OPERATIONS = {
    "mean": "média",
    "min": "mínimo",
    "max": "máximo",
    "sum": "soma",
    "std": "desvio padrão",
    "rmse": "RMSE",
    "integral": "integral no tempo",
}
METHODS = {
    "trapezoid": "trapézio (amostras pontuais)",
    "left": "retângulo à esquerda (valor vale até a próxima)",
    "right": "retângulo à direita (valor vale desde a anterior)",
}


class StatDialog(QDialog):
    def __init__(self, table: pd.DataFrame, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Adicionar estatística")
        self._form = QFormLayout(self)
        self.op = combo(OPERATIONS)
        self.column, self.reference, self.x = search_combo(), search_combo(), search_combo()
        for column in table.columns:
            numeric = type_name(table[column]) == "número"
            if numeric:
                self.column.addItem(column, column)
                self.reference.addItem(column, column)
            if numeric or type_name(table[column]) == "data":
                self.x.addItem(column, column)
        self.label = QLineEdit()
        self.unit = QLineEdit()
        self.unit.setPlaceholderText("ex.: kWh (nada é convertido)")
        self.decimals = QSpinBox(maximum=10)
        self.method = combo(METHODS)
        self.time_unit = combo({"h": "horas", "min": "minutos", "s": "segundos"})
        self.last_duration = QLineEdit()
        self.last_duration.setPlaceholderText("na unidade do tempo")
        self.ddof = QSpinBox(maximum=10)
        for title, widget in (
            ("&Estatística", self.op),
            ("&Coluna", self.column),
            ("Coluna de referência", self.reference),
            ("Coluna de tempo", self.x),
            ("Método", self.method),
            ("Tempo em", self.time_unit),
            ("Duração da amostra aberta", self.last_duration),
            ("ddof", self.ddof),
            ("&Rótulo", self.label),
            ("&Unidade mostrada", self.unit),
            ("Casas &decimais", self.decimals),
        ):
            self._form.addRow(title, widget)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        self._form.addRow(buttons)
        self.op.currentIndexChanged.connect(self._show_rows)
        self._show_rows()

    def _show_rows(self) -> None:
        op = self.op.currentData()
        for widget in (self.x, self.method, self.time_unit, self.last_duration):
            self._form.setRowVisible(widget, op == "integral")
        self._form.setRowVisible(self.reference, op == "rmse")
        self._form.setRowVisible(self.ddof, op == "std")

    def stat(self) -> StatSpec:
        op = self.op.currentData()
        ok, duration = parse_number(self.last_duration, self.last_duration.text())
        return StatSpec(
            op=op,
            column=self.column.currentData() or "",
            label=self.label.text().strip() or f"{OPERATIONS[op]} de {self.column.currentData()}",
            decimals=self.decimals.value(),
            unit=self.unit.text().strip(),
            x=(self.x.currentData() or "") if op == "integral" else "",
            method=self.method.currentData(),
            time_unit=self.time_unit.currentData(),
            last_duration=duration if ok and op == "integral" and duration else None,
            ddof=self.ddof.value() if op == "std" else 0,
            reference=(self.reference.currentData() or "") if op == "rmse" else "",
        )
