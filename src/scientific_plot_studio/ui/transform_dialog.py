"""Build one transformation from lists and fields, with a preview. No typed expressions."""

import uuid

from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLineEdit,
    QListWidget,
    QPlainTextEdit,
    QVBoxLayout,
)

from ..data import evaluate
from ..models import (
    AGGREGATIONS,
    COLUMN_OPS,
    FilterSpec,
    SpecError,
    TransformSpec,
    validate_transform,
)
from .widgets import combo, search_combo

OPERATIONS = {
    "sum": "Soma: a + b + …",
    "difference": "Diferença: a − b",
    "product": "Produto: a × b × …",
    "ratio": "Razão: a ÷ b",
    "row_min": "Mínimo por linha",
    "row_max": "Máximo por linha",
    "row_mean": "Média por linha",
    "scale": "Escala e deslocamento: a × fator + deslocamento",
    "normalize": "Normalizar: a ÷ máximo (ou nominal)",
    "cumsum": "Acumulado",
    "derivative": "Derivada no tempo",
    "integral": "Integral acumulada no tempo",
    "filter": "Filtrar linhas (nova tabela)",
    "group": "Agrupar (nova tabela)",
    "resample": "Reamostrar por intervalo (nova tabela)",
    "join": "Alinhar duas fontes por chave (nova tabela)",
    "pivot": "Formato longo → largo (nova tabela)",
    "unpivot": "Formato largo → longo (nova tabela)",
}
AGGREGATION_NAMES = ("média", "soma", "mínimo", "máximo", "primeiro", "último", "contagem")
FIELDS = {
    "scale": ("factor", "offset", "unit"),
    "normalize": ("nominal",),
    "derivative": ("x", "time_unit", "unit"),
    "integral": ("x", "time_unit", "method", "unit"),
    "filter": ("filter_column", "filter_op", "filter_value"),
    "group": ("by", "agg"),
    "resample": ("x", "width", "time_unit", "agg"),
    "join": ("other", "key", "other_key", "how"),
    "pivot": ("key", "by"),
    "unpivot": ("key",),
}


class TransformDialog(QDialog):
    def __init__(self, tables, units, names, parent=None, source: str | None = None):
        super().__init__(parent)
        self.setWindowTitle("Nova transformação")
        self._tables, self._units = tables, units
        self._id = uuid.uuid4().hex[:8]

        self.op = combo(OPERATIONS)
        self.source = QComboBox()
        self.other = QComboBox()
        for table_id, name in names.items():
            if table_id in tables:
                self.source.addItem(name, table_id)
                self.other.addItem(name, table_id)
        if source in tables:
            self.source.setCurrentIndex(self.source.findData(source))
        self.columns = QListWidget(selectionMode=QAbstractItemView.SelectionMode.MultiSelection)
        self.columns.setMaximumHeight(110)
        self.x, self.key, self.other_key, self.by = (search_combo() for _ in range(4))
        self.filter_column = search_combo()
        self.filter_op = combo({op: op for op in ("==", "!=", "<", "<=", ">", ">=")})
        self.filter_value = QLineEdit()
        self.time_unit = combo({"h": "horas", "min": "minutos", "s": "segundos"})
        self.method = combo(
            {"trapezoid": "trapézio", "left": "retângulo à esquerda", "right": "à direita"}
        )
        self.agg = combo(dict(zip(AGGREGATIONS, AGGREGATION_NAMES, strict=True)))
        self.how = combo(
            {
                "inner": "só chaves nas duas",
                "left": "todas da primeira",
                "outer": "todas das duas",
            }
        )
        self.factor = QLineEdit("1")
        self.offset = QLineEdit("0")
        self.nominal = QLineEdit(placeholderText="vazio = usar o máximo")
        self.width = QLineEdit("1")
        self.unit = QLineEdit(placeholderText="automática")
        self.output = QLineEdit()
        self.preview = QPlainTextEdit(readOnly=True)
        self.preview.setFont(QFont("monospace"))

        self._form = QFormLayout()
        for name, title in (
            ("op", "&Operação"),
            ("source", "&Fonte"),
            ("other", "&Segunda fonte"),
            ("columns", "&Colunas (na ordem da lista)"),
            ("x", "Coluna de &tempo"),
            ("key", "Coluna-&chave"),
            ("other_key", "Chave na segunda"),
            ("by", "A&grupar / nomes por"),
            ("filter_column", "Filtrar coluna"),
            ("filter_op", "Condição"),
            ("filter_value", "&Valor"),
            ("factor", "Fator"),
            ("offset", "Deslocamento"),
            ("nominal", "Valor &nominal"),
            ("width", "&Intervalo"),
            ("time_unit", "Unidade de tempo"),
            ("method", "&Método"),
            ("agg", "A&gregação"),
            ("how", "Linhas mantidas"),
            ("unit", "&Unidade do resultado"),
            ("output", "Nome do &resultado"),
        ):
            self._form.addRow(title, getattr(self, name))
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        self.ok_button = buttons.button(QDialogButtonBox.StandardButton.Ok)
        layout = QVBoxLayout(self)
        layout.addLayout(self._form)
        layout.addWidget(self.preview)
        layout.addWidget(buttons)
        self.resize(560, 640)

        self.op.currentIndexChanged.connect(self._show_rows)
        self.source.currentIndexChanged.connect(self._fill_columns)
        self.other.currentIndexChanged.connect(self._fill_columns)
        self.columns.itemSelectionChanged.connect(self._update)
        for box in (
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
            box.currentIndexChanged.connect(self._update)
        for edit in (
            self.filter_value,
            self.factor,
            self.offset,
            self.nominal,
            self.width,
            self.unit,
            self.output,
        ):
            edit.textChanged.connect(self._update)
        self._fill_columns()
        self._show_rows()

    def spec(self) -> TransformSpec:
        """Raises SpecError when a number cannot be read."""
        op = self.op.currentData()
        shown = FIELDS.get(op, ())
        values = {}
        for name in ("x", "key", "other_key", "by", "time_unit", "method", "agg", "how", "other"):
            if name in shown:
                values[name] = getattr(self, name).currentData() or ""
        for name in ("factor", "offset", "nominal", "width"):
            text = getattr(self, name).text().strip().replace(",", ".")
            if name in shown and text:
                try:
                    values[name] = float(text)
                except ValueError:
                    raise SpecError(f"número inválido: '{text}'") from None
        if "unit" in shown:
            values["unit"] = self.unit.text().strip()
        if op == "filter" and self.filter_value.text().strip():
            column = self.filter_column.currentData()
            rule = FilterSpec(
                column, self.filter_op.currentData(), self.filter_value.text().strip()
            )
            values["filters"] = [rule]
        chosen = []
        if op != "filter" and op != "join":
            chosen = [
                self.columns.item(row).text()
                for row in range(self.columns.count())
                if self.columns.item(row).isSelected()
            ]
        return TransformSpec(
            id=self._id,
            op=op,
            source=self.source.currentData() or "",
            output=self.output.text().strip(),
            columns=chosen,
            **values,
        )

    def _fill_columns(self) -> None:
        table = self._tables.get(self.source.currentData())
        names = [] if table is None else list(table.columns)
        self.columns.clear()
        self.columns.addItems(names)
        other = self._tables.get(self.other.currentData())
        for box, options in (
            (self.x, names),
            (self.key, names),
            (self.by, names),
            (self.filter_column, names),
            (self.other_key, [] if other is None else list(other.columns)),
        ):
            box.blockSignals(True)
            box.clear()
            for name in options:
                box.addItem(name, name)
            box.blockSignals(False)
        self._update()

    def _show_rows(self) -> None:
        op = self.op.currentData()
        shown = FIELDS.get(op, ())
        for name in (
            "other",
            "x",
            "key",
            "other_key",
            "by",
            "filter_column",
            "filter_op",
            "filter_value",
            "factor",
            "offset",
            "nominal",
            "width",
            "time_unit",
            "method",
            "agg",
            "how",
            "unit",
        ):
            self._form.setRowVisible(getattr(self, name), name in shown)
        self._form.setRowVisible(self.columns, op not in ("filter", "join"))
        self._update()

    def _update(self) -> None:
        ok, text = self._try()
        self.ok_button.setEnabled(ok)
        wrap = QPlainTextEdit.LineWrapMode  # messages wrap; the table preview does not
        self.preview.setLineWrapMode(wrap.NoWrap if ok else wrap.WidgetWidth)
        self.preview.setPlainText(text)

    def _try(self) -> tuple[bool, str]:
        try:
            spec = self.spec()
            validate_transform(spec)
        except SpecError as error:
            return False, str(error)
        tables, units, messages = evaluate([spec], self._tables, self._units)
        key = spec.source if spec.op in COLUMN_OPS else spec.id
        result = tables.get(key)
        done = not any("não aplicada" in message for message in messages)
        if not done or result is None:
            return False, "\n".join(messages)
        if spec.op in COLUMN_OPS:
            shown = result[[c for c in (spec.x, *spec.columns, spec.output) if c]]
            unit = units.get(key, {}).get(spec.output, "") or "não declarada"
            messages.insert(0, f"Unidade de '{spec.output}': {unit}")
        else:
            shown = result
            messages.insert(0, f"Nova tabela: {len(result)} linha(s)")
        return True, "\n".join(messages) + "\n\n" + shown.head(12).to_string(index=False)
