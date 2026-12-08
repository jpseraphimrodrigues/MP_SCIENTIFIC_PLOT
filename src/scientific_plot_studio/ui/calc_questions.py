"""Step 2 of "Calcular": only the questions of the chosen operation, in plain words."""

import uuid
from collections.abc import Mapping

import pandas as pd
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QTreeWidget,
    QTreeWidgetItem,
    QWidget,
)

from ..models import (
    COLUMN_OPS,
    FILTER_OPERATORS,
    FilterSpec,
    SpecError,
    TransformSpec,
)
from .calc_catalog import AGGREGATION_NAMES, TIME_NAMES
from .table_model import type_name
from .widgets import combo, narrow, search_combo

MANY = ("sum", "product", "row_min", "row_max", "row_mean", "range")  # any source, any number
PAIR = ("difference", "ratio")  # two columns, in the chosen order
ONE = ("scale", "normalize", "cumsum", "derivative", "integral", "pivot")
LIST = ("group", "resample", "unpivot")  # several columns of one source
DATA = Qt.ItemDataRole.UserRole

# which rows each operation shows, with the words before each answer
ROWS = {
    "range": {"tree": "O menor e o maior de", "keys": "Para cada"},
    "group": {"source": "Fonte", "list": "Resumir", "by": "Para cada", "agg": "Usando"},
    "resample": {
        "source": "Fonte",
        "list": "Resumir",
        "x": "Coluna do tempo",
        "width": "A cada",
        "time_unit": "Unidade do intervalo",
        "agg": "Usando",
    },
    "filter": {
        "source": "Fonte",
        "filter_column": "Manter as linhas em que",
        "filter_op": "é",
        "filter_value": "do valor",
        "extra": "",
    },
    "sum": {"tree": "Somar", "keys": "Casar as linhas por"},
    "product": {"tree": "Multiplicar", "keys": "Casar as linhas por"},
    "row_min": {"tree": "O menor de", "keys": "Casar as linhas por"},
    "row_max": {"tree": "O maior de", "keys": "Casar as linhas por"},
    "row_mean": {"tree": "A média de", "keys": "Casar as linhas por"},
    "difference": {"first": "De", "second": "subtrair", "keys": "Casar as linhas por"},
    "ratio": {"first": "Dividir", "second": "por", "keys": "Casar as linhas por"},
    "scale": {"source": "Fonte", "column": "Multiplicar", "factor": "por", "offset": "e somar"},
    "normalize": {"source": "Fonte", "column": "Dividir", "nominal": "pelo valor"},
    "cumsum": {"source": "Fonte", "column": "Acumular"},
    "derivative": {
        "source": "Fonte",
        "column": "Derivar",
        "x": "no tempo",
        "time_unit": "Unidade de tempo",
    },
    "integral": {
        "source": "Fonte",
        "column": "Integrar",
        "x": "no tempo",
        "time_unit": "Unidade de tempo",
        "method": "Método",
    },
    "join": {
        "source": "Juntar",
        "other": "com",
        "key": "casando a coluna",
        "other_key": "com a coluna",
        "how": "Manter",
    },
    "pivot": {
        "source": "Fonte",
        "column": "Valores de",
        "key": "Uma linha para cada",
        "by": "Uma coluna para cada",
    },
    "unpivot": {"source": "Fonte", "list": "Transformar em linhas", "key": "Manter a coluna"},
}


class Slot(QWidget):
    """One operand: which source and which of its columns."""

    changed = Signal()

    def __init__(self, tables: Mapping[str, pd.DataFrame], names: Mapping[str, str]):
        super().__init__()
        self._tables = tables
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.source, self.column = narrow(QComboBox()), search_combo()
        for table_id, name in names.items():
            if table_id in tables:
                self.source.addItem(name, table_id)
        layout.addWidget(self.source, 1)
        layout.addWidget(self.column, 1)
        self.source.currentIndexChanged.connect(lambda _: self._fill())
        self.column.currentIndexChanged.connect(lambda _: self.changed.emit())
        self._fill()

    def set(self, table_id: str, column: str) -> None:
        self.source.setCurrentIndex(self.source.findData(table_id))
        self.column.setCurrentIndex(self.column.findData(column))

    def value(self) -> tuple[str, str]:
        return self.source.currentData() or "", self.column.currentData() or ""

    def _fill(self) -> None:
        fill(self.column, self._tables.get(self.source.currentData()))
        self.changed.emit()


def fill(box: QComboBox, table: pd.DataFrame | None, current: str = "") -> None:
    box.blockSignals(True)
    box.clear()
    for name in [] if table is None else table.columns:
        box.addItem(name, name)
    if current and box.findData(current) >= 0:
        box.setCurrentIndex(box.findData(current))
    box.blockSignals(False)


def numeric_column(table: pd.DataFrame) -> str:
    """A likely value column: the first number after the first column (usually the time)."""
    names = [c for c in table.columns[1:] if type_name(table[c]) == "número"]
    return names[0] if names else table.columns[0]


class Questions(QWidget):
    changed = Signal()

    def __init__(self, tables, names, source: str | None = None):
        super().__init__()
        self.tables, self.names = tables, {k: v for k, v in names.items() if k in tables}
        self.op = "range"
        self.each: dict[str, QComboBox] = {}  # source -> column that matches the rows
        self._chosen_keys: dict[str, str] = {}
        self._extra: list[FilterSpec] = []  # more conditions than the form edits
        self.source, self.other = narrow(QComboBox()), narrow(QComboBox())
        for table_id, name in self.names.items():
            self.source.addItem(name, table_id)
            self.other.addItem(name, table_id)
        if source in self.names:
            self.source.setCurrentIndex(self.source.findData(source))
        self.first, self.second = Slot(tables, self.names), Slot(tables, self.names)
        for slot in (self.first, self.second):
            slot.source.setCurrentIndex(self.source.currentIndex())
        self.tree = QTreeWidget(headerHidden=True, minimumHeight=150)
        for table_id, name in self.names.items():
            parent = QTreeWidgetItem(self.tree, [name])
            parent.setData(0, DATA, table_id)
            for column in tables[table_id].columns:
                child = QTreeWidgetItem(parent, [column])
                child.setCheckState(0, Qt.CheckState.Unchecked)
            parent.setExpanded(table_id == self.source.currentData() or len(self.names) <= 2)
        self.list = QListWidget(minimumHeight=110)
        self.column, self.x, self.key, self.other_key, self.by = (search_combo() for _ in range(5))
        self.filter_column = search_combo()
        self.filter_op = combo({op: op for op in FILTER_OPERATORS})
        self.filter_value = QLineEdit()
        self.extra = QLabel(objectName="hint")
        self.time_unit = combo(TIME_NAMES)
        self.method = combo(
            {"trapezoid": "trapézio", "left": "retângulo à esquerda", "right": "à direita"}
        )
        self.agg = combo(AGGREGATION_NAMES)
        self.how = combo(
            {
                "inner": "só as chaves que estão nas duas",
                "left": "todas as linhas da primeira",
                "outer": "todas as linhas das duas",
            }
        )
        self.factor, self.offset = QLineEdit("1"), QLineEdit("0")
        self.nominal = QLineEdit(placeholderText="vazio = usar o máximo")
        self.width = QLineEdit("1")
        self.keys = QWidget()
        keys_form = QFormLayout(self.keys)
        keys_form.setContentsMargins(0, 0, 0, 0)

        self._form = QFormLayout(self)
        self._form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        for name in (
            "source",
            "other",
            "tree",
            "list",
            "first",
            "second",
            "column",
            "x",
            "key",
            "other_key",
            "by",
            "keys",
            "filter_column",
            "filter_op",
            "filter_value",
            "extra",
            "factor",
            "offset",
            "nominal",
            "width",
            "time_unit",
            "method",
            "agg",
            "how",
        ):
            self._form.addRow(" ", getattr(self, name))

        self.source.currentIndexChanged.connect(lambda _: self._fill_source())
        self.other.currentIndexChanged.connect(lambda _: self._fill_other())
        self.tree.itemChanged.connect(lambda *_: self._touched())
        self.list.itemChanged.connect(lambda _: self._touched())
        for slot in (self.first, self.second):
            slot.changed.connect(self._touched)
        for box in (
            self.column,
            self.x,
            self.key,
            self.other_key,
            self.by,
            self.filter_column,
            self.filter_op,
            self.time_unit,
            self.method,
            self.agg,
            self.how,
        ):
            box.currentIndexChanged.connect(lambda _: self.changed.emit())
        for edit in (self.filter_value, self.factor, self.offset, self.nominal, self.width):
            edit.textChanged.connect(lambda _: self.changed.emit())
        self._fill_source()
        self._fill_other()

    # what is shown

    def set_op(self, op: str) -> None:
        self.op = op
        rows = ROWS[op]
        for index in range(self._form.rowCount()):
            widget = self._form.itemAt(index, QFormLayout.ItemRole.FieldRole)
            widget = widget.widget() if widget else None
            if widget is None:
                continue
            name = next(n for n in vars(self) if vars(self)[n] is widget)
            if name in rows:
                self._form.labelForField(widget).setText(rows[name])
            self._form.setRowVisible(widget, name in rows)
        self._touched()

    def _touched(self) -> None:
        """The chosen columns may now come from other sources: ask for their keys."""
        tables = list(dict.fromkeys(t for t, c in self._pairs() if c))
        if self.op != "range" and len(tables) < 2:
            tables = []
        if set(tables) != set(self.each):
            self._build_keys(tables)
        if "keys" in ROWS[self.op]:
            self._form.setRowVisible(self.keys, bool(tables))
        extra = len(self._extra)
        self.extra.setText(f"e mais {extra} condição(ões), mantidas" if extra else "")
        if "extra" in ROWS[self.op]:
            self._form.setRowVisible(self.extra, bool(extra))
        self.changed.emit()

    def _build_keys(self, tables: list[str]) -> None:
        form = self.keys.layout()
        while form.rowCount():
            form.removeRow(0)
        self.each = {}
        shared = [
            c
            for c in (self.tables[tables[0]].columns if tables else [])
            if all(c in self.tables[t].columns for t in tables)
        ]
        for table_id in tables:
            box = search_combo()
            fill(
                box,
                self.tables[table_id],
                self._chosen_keys.get(table_id) or next(iter(shared), ""),
            )
            self._chosen_keys[table_id] = box.currentData()
            box.currentIndexChanged.connect(lambda _, t=table_id, b=box: self._key_chosen(t, b))
            form.addRow(self.names[table_id], box)
            self.each[table_id] = box

    def _key_chosen(self, table_id: str, box: QComboBox) -> None:
        self._chosen_keys[table_id] = box.currentData()
        self.changed.emit()

    def _fill_source(self) -> None:
        table = self.tables.get(self.source.currentData())
        for box in (self.x, self.key, self.by, self.filter_column):
            fill(box, table)
        fill(self.column, table, "" if table is None else numeric_column(table))
        self.list.blockSignals(True)
        self.list.clear()
        for name in [] if table is None else table.columns:
            item = QListWidgetItem(name, self.list)
            item.setCheckState(Qt.CheckState.Unchecked)
        self.list.blockSignals(False)
        self._touched()

    def _fill_other(self) -> None:
        fill(self.other_key, self.tables.get(self.other.currentData()))
        self.changed.emit()

    def check(self, column: str, table_id: str | None = None) -> None:
        """Mark a column, in the list of one source or in the tree of all of them."""
        if table_id is None or self.op in LIST:
            item = self.list.findItems(column, Qt.MatchFlag.MatchExactly)[0]
            item.setCheckState(Qt.CheckState.Checked)
            return
        for index in range(self.tree.topLevelItemCount()):
            parent = self.tree.topLevelItem(index)
            if parent.data(0, DATA) == table_id:
                for row in range(parent.childCount()):
                    if parent.child(row).text(0) == column:
                        parent.child(row).setCheckState(0, Qt.CheckState.Checked)
                        parent.setExpanded(True)
                        return
        raise KeyError(column)

    # the answers

    def _pairs(self) -> list[tuple[str, str]]:
        """(source, column) of every operand, in order."""
        if self.op in MANY:
            found = []
            for index in range(self.tree.topLevelItemCount()):
                parent = self.tree.topLevelItem(index)
                found += [
                    (parent.data(0, DATA), parent.child(row).text(0))
                    for row in range(parent.childCount())
                    if parent.child(row).checkState(0) == Qt.CheckState.Checked
                ]
            return found
        if self.op in PAIR:
            return [self.first.value(), self.second.value()]
        source = self.source.currentData()
        if self.op in ONE:
            return [(source, self.column.currentData() or "")]
        if self.op in LIST:
            return [
                (source, self.list.item(i).text())
                for i in range(self.list.count())
                if self.list.item(i).checkState() == Qt.CheckState.Checked
            ]
        return []

    def spec(self, op_id: str, output: str, unit: str, new_table: bool) -> TransformSpec:
        """Raises SpecError when an answer cannot be read."""
        op = self.op
        pairs = [(t, c) for t, c in self._pairs() if c]
        if self.op in MANY and op != "range" and len(pairs) < 2:
            raise SpecError("marque ao menos duas colunas")
        if op in (*MANY, *LIST) and not pairs:
            raise SpecError("marque ao menos uma coluna")
        source = pairs[0][0] if pairs else self.source.currentData() or ""
        tables = [t for t, _ in pairs]
        values: dict = {}
        if len(set(tables)) > 1:
            values["sources"] = tables
            values["keys"] = {t: self.each[t].currentData() or "" for t in dict.fromkeys(tables)}
            new_table = True
        elif op == "range" and source in self.each:
            values["by"] = self.each[source].currentData() or ""
        rows = ROWS[op]
        for name in ("x", "key", "other_key", "by", "time_unit", "method", "agg", "how", "other"):
            if name in rows:
                values[name] = getattr(self, name).currentData() or ""
        for name in ("factor", "offset", "nominal", "width"):
            text = getattr(self, name).text().strip().replace(",", ".")
            if name in rows and text:
                try:
                    values[name] = float(text)
                except ValueError:
                    raise SpecError(f"número inválido: '{text}'") from None
        if op == "filter" and self.filter_value.text().strip():
            rule = FilterSpec(
                self.filter_column.currentData(),
                self.filter_op.currentData(),
                self.filter_value.text().strip(),
            )
            values["filters"] = [rule, *self._extra]
        return TransformSpec(
            id=op_id or uuid.uuid4().hex[:8],
            op=op,
            source=source,
            output=output,
            columns=[c for _, c in pairs],
            unit=unit if op in COLUMN_OPS else "",
            new_table=new_table and op in COLUMN_OPS,
            **values,
        )

    def load(self, spec: TransformSpec) -> None:
        """Fill the form with a stored calculation."""
        self._extra = list(spec.filters[1:])
        self.set_op(spec.op)
        self.source.setCurrentIndex(self.source.findData(spec.source))
        self._chosen_keys.update(spec.keys)
        if spec.op == "range" and spec.by:
            self._chosen_keys[spec.source] = spec.by
        pairs = list(zip(spec.column_tables(), spec.columns, strict=True))
        pairs = [(t, c) for t, c in pairs if c in self.tables[t].columns]  # the rest is gone
        if spec.op in MANY:
            for table_id, column in pairs:
                self.check(column, table_id)
        elif spec.op in PAIR:
            for slot, table_id, column in zip(
                (self.first, self.second), spec.column_tables(), spec.columns, strict=True
            ):
                slot.set(table_id, column)  # a missing column is left empty
        elif spec.op in ONE:
            self.column.setCurrentIndex(self.column.findData(spec.columns[0]))
        elif spec.op in LIST:
            for _, column in pairs:
                self.check(column)
        if spec.other:
            self.other.setCurrentIndex(self.other.findData(spec.other))
        for name in ("x", "key", "other_key", "by", "time_unit", "method", "agg", "how"):
            box = getattr(self, name)
            if box.findData(getattr(spec, name)) >= 0:
                box.setCurrentIndex(box.findData(getattr(spec, name)))
        self.factor.setText(f"{spec.factor:.15g}")
        self.offset.setText(f"{spec.offset:.15g}")
        self.nominal.setText("" if spec.nominal is None else f"{spec.nominal:.15g}")
        self.width.setText("1" if spec.width is None else f"{spec.width:.15g}")
        if spec.filters:
            rule = spec.filters[0]
            self.filter_column.setCurrentIndex(self.filter_column.findData(rule.column))
            self.filter_op.setCurrentIndex(self.filter_op.findData(rule.op))
            self.filter_value.setText(str(rule.value))
        self._touched()
