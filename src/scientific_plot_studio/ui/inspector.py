"""Property editors. Each widget writes only its own model field, then emits `changed`."""

import math

import pandas as pd
from PySide6.QtCore import Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QLineEdit,
    QListWidget,
    QPushButton,
    QSpinBox,
    QWidget,
)

from ..models import DATA_KINDS, REFERENCE_KINDS, FigureSpec, FilterSpec, LayerSpec
from .widgets import combo, search_combo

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
}
LINE_STYLES = {
    "-": "contínuo",
    "--": "tracejado",
    "-.": "traço-ponto",
    ":": "pontilhado",
    "none": "nenhum",
}
MARKERS = {
    "": "nenhum",
    "o": "círculo",
    "s": "quadrado",
    "^": "triângulo",
    "v": "triângulo invertido",
    "D": "losango",
    "x": "x",
    "+": "+",
    ".": "ponto",
    "*": "estrela",
}
LEGEND_LOCATIONS = {
    "best": "automática",
    "upper left": "acima, à esquerda",
    "upper right": "acima, à direita",
    "lower left": "abaixo, à esquerda",
    "lower right": "abaixo, à direita",
    "center": "centro",
    "outside right": "fora, à direita",
    "outside bottom": "fora, abaixo",
}
HATCHES = ("", "/", "//", "\\\\", "|", "-", "+", "x", "xx", "o", ".", "*")
AUTOMATIC_ORDER = -1000.0

LINE_FIELDS = ("linewidth", "linestyle", "marker", "markersize")
FILL_FIELDS = ("fill", "hatch", "edgecolor")
FIELDS_BY_KIND = {
    "line": LINE_FIELDS,
    "step": (*LINE_FIELDS, "step_where"),
    "scatter": ("marker", "markersize"),
    "bar": (*FILL_FIELDS, "linewidth", "baseline", "bar_width", "stack"),
    "area": (*FILL_FIELDS, "linewidth", "y2", "baseline", "condition", "interpolate"),
    "hline": ("value", "linewidth", "linestyle"),
    "vline": ("value", "linewidth", "linestyle"),
    "hspan": (*FILL_FIELDS, "value", "value2", "linewidth"),
    "vspan": (*FILL_FIELDS, "value", "value2", "linewidth"),
}
DATA_FIELDS = ("source", "x", "y", "filter_list", "filter_column", "filter_op", "filter_value")
OPTIONAL_FIELDS = sorted({name for fields in FIELDS_BY_KIND.values() for name in fields})
CM_PER_INCH = 2.54


def _spin(minimum: float, maximum: float, step: float) -> QDoubleSpinBox:
    box = QDoubleSpinBox(decimals=2, singleStep=step)
    box.setRange(minimum, maximum)
    return box


def _number_text(value: float | None) -> str:
    return "" if value is None else f"{value:.15g}".replace(".", ",")


def _parse_number(widget: QLineEdit, text: str) -> tuple[bool, float | None]:
    """Accept decimal comma; mark the field instead of applying something invalid."""
    try:
        value = float(text.strip().replace(",", ".")) if text.strip() else None
        if value is not None and not math.isfinite(value):
            raise ValueError
    except ValueError:
        widget.setStyleSheet("border: 1px solid red;")
        widget.setToolTip("Digite um número.")
        return False, None
    widget.setStyleSheet("")
    widget.setToolTip("")
    return True, value


class LayerInspector(QWidget):
    changed = Signal()

    def __init__(self):
        super().__init__()
        self._layer: LayerSpec | None = None
        self._tables: dict[str, pd.DataFrame] = {}
        self._form = QFormLayout(self)

        self.label = QLineEdit()
        self.kind = QComboBox()
        self.source = search_combo()
        self.x = search_combo()
        self.y = search_combo()
        self.y2 = search_combo()
        self.axis = combo({"left": "esquerdo", "right": "direito"})
        self.value = QLineEdit()
        self.value2 = QLineEdit()
        self.color = QPushButton()
        self.fill = QCheckBox("preencher")
        self.hatch = QComboBox(editable=True)
        self.hatch.addItems(HATCHES)
        self.hatch.setToolTip("Repita o símbolo para uma hachura mais densa, ex.: ////")
        self.edgecolor = QPushButton()
        self.linewidth = _spin(0, 50, 0.25)
        self.linestyle = combo(LINE_STYLES)
        self.marker = combo(MARKERS)
        self.markersize = _spin(0, 100, 0.5)
        self.alpha = _spin(0, 1, 0.05)
        self.baseline = _spin(-1e12, 1e12, 1)
        self.baseline.setDecimals(6)
        self.bar_width = _spin(0.01, 1, 0.05)
        self.stack = QLineEdit()
        self.stack.setPlaceholderText("mesmo nome = empilhadas")
        self.step_where = combo({"post": "após o ponto", "pre": "antes", "mid": "centrado"})
        self.condition = combo({"": "sempre", "greater": "onde Y > base", "less": "onde Y < base"})
        self.interpolate = QCheckBox("interpolar")
        self.interpolate.setToolTip("Estende o preenchimento condicional até o cruzamento")
        self.zorder = _spin(AUTOMATIC_ORDER, 1000, 1)
        self.zorder.setSpecialValueText("automática")
        self.in_legend = QCheckBox("mostrar")
        self.filter_list = QListWidget(maximumHeight=70)
        self.filter_column = search_combo()
        self.filter_op = combo({op: op for op in ("==", "!=", "<", "<=", ">", ">=")})
        self.filter_value = QLineEdit()
        self.add_filter_button = QPushButton("Adicionar filtro")
        self.remove_filter_button = QPushButton("Remover filtro")

        for name, title in (
            ("label", "&Nome na legenda"),
            ("kind", "&Tipo"),
            ("source", "&Fonte"),
            ("x", "Coluna &X"),
            ("y", "Coluna &Y"),
            ("y2", "Segunda curva"),
            ("value", "&Valor / início"),
            ("value2", "Fim"),
            ("axis", "E&ixo Y"),
            ("color", "C&or"),
            ("fill", "Preenchimento"),
            ("hatch", "&Hachura"),
            ("edgecolor", "Cor do contorno"),
            ("linewidth", "&Espessura"),
            ("linestyle", "Tra&ço"),
            ("marker", "&Marcador"),
            ("markersize", "Tamanho do marcador"),
            ("alpha", "O&pacidade"),
            ("baseline", "Linha de &base"),
            ("bar_width", "&Largura da barra"),
            ("stack", "Pilha"),
            ("step_where", "Degrau"),
            ("condition", "Preencher"),
            ("interpolate", ""),
            ("zorder", "Ordem de desenho"),
            ("in_legend", "Na &legenda"),
            ("filter_list", "Filtros"),
            ("filter_column", "Filtrar coluna"),
            ("filter_op", "Condição"),
            ("filter_value", "Valor do filtro"),
        ):
            self._form.addRow(title, getattr(self, name))
        self._form.addRow(self.add_filter_button)
        self._form.addRow(self.remove_filter_button)

        for name in ("label", "stack"):
            getattr(self, name).textChanged.connect(lambda text, n=name: self._set(n, text))
        for name in ("kind", "axis", "linestyle", "marker", "step_where", "condition", "x", "y"):
            box = getattr(self, name)
            box.currentIndexChanged.connect(lambda _, n=name, b=box: self._set(n, b.currentData()))
        self.y2.currentIndexChanged.connect(lambda _: self._set("y2", self.y2.currentData()))
        self.hatch.currentTextChanged.connect(self._set_hatch)
        self.source.currentIndexChanged.connect(self._change_source)
        for name in ("linewidth", "markersize", "alpha", "baseline", "bar_width"):
            getattr(self, name).valueChanged.connect(lambda value, n=name: self._set(n, value))
        self.zorder.valueChanged.connect(
            lambda v: self._set("zorder", None if v == AUTOMATIC_ORDER else v)
        )
        for name in ("value", "value2"):
            widget = getattr(self, name)
            widget.textChanged.connect(lambda text, n=name, w=widget: self._set_value(n, w, text))
        for name in ("fill", "interpolate", "in_legend"):
            getattr(self, name).toggled.connect(lambda value, n=name: self._set(n, value))
        self.color.clicked.connect(lambda: self._pick_color("color"))
        self.edgecolor.clicked.connect(lambda: self._pick_color("edgecolor"))
        self.add_filter_button.clicked.connect(self._add_filter)
        self.remove_filter_button.clicked.connect(self._remove_filter)
        self.set_layer(None, {}, {})

    def set_layer(
        self,
        layer: LayerSpec | None,
        tables: dict[str, pd.DataFrame],
        source_names: dict[str, str],
    ) -> None:
        self._layer = None  # nothing is written while the widgets are being filled
        self._tables = tables
        self.setEnabled(layer is not None)
        if layer is None:
            return
        self.label.setText(layer.label)
        self.stack.setText(layer.stack)
        self.kind.clear()  # data layers and references do not turn into each other
        for kind in DATA_KINDS if layer.kind in DATA_KINDS else REFERENCE_KINDS:
            self.kind.addItem(KINDS[kind], kind)
        for name in ("kind", "axis", "linestyle", "marker", "step_where", "condition"):
            box = getattr(self, name)
            box.setCurrentIndex(box.findData(getattr(layer, name)))
        self.hatch.setCurrentText(layer.hatch)
        self.source.clear()
        for source_id, source_name in source_names.items():
            self.source.addItem(source_name, source_id)
        self.source.setCurrentIndex(self.source.findData(layer.source))
        self._fill_columns(layer)
        for name in ("linewidth", "markersize", "alpha", "baseline", "bar_width"):
            getattr(self, name).setValue(getattr(layer, name))
        self.zorder.setValue(AUTOMATIC_ORDER if layer.zorder is None else layer.zorder)
        for name in ("value", "value2"):
            getattr(self, name).setStyleSheet("")
            getattr(self, name).setText(_number_text(getattr(layer, name)))
        for name in ("fill", "interpolate", "in_legend"):
            getattr(self, name).setChecked(getattr(layer, name))
        self.filter_value.clear()
        self._layer = layer
        self._show_filters()
        self._show_colors()
        self._show_rows()

    def _fill_columns(self, layer: LayerSpec) -> None:
        table = self._tables.get(layer.source)
        columns = [] if table is None else list(table.columns)
        for box, current in ((self.x, layer.x), (self.y, layer.y), (self.y2, layer.y2)):
            box.clear()
            if box is self.y2:
                box.addItem("(linha de base)", "")
            for column in columns:
                box.addItem(column, column)
            if box.findData(current) < 0:  # never fall back to a column by position
                box.addItem(f"{current} (ausente)", current)
            box.setCurrentIndex(box.findData(current))
        self.filter_column.clear()
        for column in columns:
            self.filter_column.addItem(column, column)

    def _change_source(self) -> None:
        layer = self._layer
        if layer is None:
            return
        layer.source = self.source.currentData()
        self._layer = None
        self._fill_columns(layer)
        self._layer = layer
        self.changed.emit()

    def _set(self, name: str, value) -> None:
        if self._layer is None:
            return
        setattr(self._layer, name, value)
        if name == "kind":
            self._show_rows()
        self.changed.emit()

    def _set_hatch(self, text: str) -> None:
        if set(text) <= set("/\\|-+xo.*") and len(text) <= 12:
            self.hatch.setStyleSheet("")
            self._set("hatch", text)
        else:
            self.hatch.setStyleSheet("border: 1px solid red;")

    def _set_value(self, name: str, widget: QLineEdit, text: str) -> None:
        if self._layer is None:
            return
        ok, value = _parse_number(widget, text)
        if ok and value is not None:
            self._set(name, value)

    def _add_filter(self) -> None:
        column = self.filter_column.currentData()
        value = self.filter_value.text().strip()
        if self._layer is None or column is None or not value:
            return
        self._layer.filters.append(FilterSpec(column, self.filter_op.currentData(), value))
        self.filter_value.clear()
        self._show_filters()
        self.changed.emit()

    def _remove_filter(self) -> None:
        row = self.filter_list.currentRow()
        if self._layer is None or row < 0:
            return
        del self._layer.filters[row]
        self._show_filters()
        self.changed.emit()

    def _show_filters(self) -> None:
        self.filter_list.clear()
        for rule in self._layer.filters:
            self.filter_list.addItem(f"{rule.column} {rule.op} {rule.value}")

    def _show_rows(self) -> None:
        kind = self._layer.kind
        is_data = kind in DATA_KINDS
        for name in OPTIONAL_FIELDS:
            self._form.setRowVisible(getattr(self, name), name in FIELDS_BY_KIND[kind])
        for name in DATA_FIELDS:
            self._form.setRowVisible(getattr(self, name), is_data)
        self._form.setRowVisible(self.add_filter_button, is_data)
        self._form.setRowVisible(self.remove_filter_button, is_data)

    def _show_colors(self) -> None:
        for name in ("color", "edgecolor"):
            button, color = getattr(self, name), getattr(self._layer, name)
            button.setText(color or "automática")
            button.setStyleSheet(
                f"border-left: 24px solid {color}; padding: 4px;" if color.startswith("#") else ""
            )

    def _pick_color(self, name: str) -> None:
        current = getattr(self._layer, name) or "#1f77b4"
        color = QColorDialog.getColor(QColor(current), self)
        if color.isValid():
            self._set(name, color.name())
            self._show_colors()


class PanelInspector(QWidget):
    """Axes, legend and figure size."""

    changed = Signal()

    def __init__(self):
        super().__init__()
        self._figure: FigureSpec | None = None
        form = QFormLayout(self)
        self.title = QLineEdit()
        self.x_label = QLineEdit()
        self.y_label = QLineEdit()
        self.y2_label = QLineEdit()
        self.x_min, self.x_max = QLineEdit(), QLineEdit()
        self.y_min, self.y_max = QLineEdit(), QLineEdit()
        self.y2_min, self.y2_max = QLineEdit(), QLineEdit()
        self.grid = QCheckBox("mostrar")
        self.group_bars = QCheckBox("lado a lado")
        self.legend = QCheckBox("mostrar")
        self.legend_location = combo(LEGEND_LOCATIONS)
        self.legend_columns = QSpinBox(minimum=1, maximum=12)
        self.width_cm = _spin(1.3, 254, 0.5)
        self.height_cm = _spin(1.3, 254, 0.5)
        self.dpi = QSpinBox(minimum=50, maximum=2400, singleStep=50)
        for limit, _, _ in self._limits():
            limit.setPlaceholderText("automático")
        for title, widget in (
            ("&Título", self.title),
            ("Rótulo &X", self.x_label),
            ("X mínimo", self.x_min),
            ("X máximo", self.x_max),
            ("Rótulo &Y", self.y_label),
            ("Y mínimo", self.y_min),
            ("Y máximo", self.y_max),
            ("Rótulo Y direito", self.y2_label),
            ("Y direito mínimo", self.y2_min),
            ("Y direito máximo", self.y2_max),
            ("&Grade", self.grid),
            ("Grupos de barras", self.group_bars),
            ("&Legenda", self.legend),
            ("Posição da legenda", self.legend_location),
            ("Colunas da legenda", self.legend_columns),
            ("Largura (cm)", self.width_cm),
            ("Altura (cm)", self.height_cm),
            ("&DPI (exportação PNG)", self.dpi),
        ):
            form.addRow(title, widget)

        self.title.textChanged.connect(lambda v: self._set(_whole, "title", v))
        self.x_label.textChanged.connect(lambda v: self._set(_x_axis, "label", v))
        self.y_label.textChanged.connect(lambda v: self._set(_y_axis, "label", v))
        self.y2_label.textChanged.connect(lambda v: self._set(_y2_axis, "label", v))
        for widget, axis, name in self._limits():
            widget.textChanged.connect(
                lambda text, w=widget, a=axis, n=name: self._set_limit(w, a, n, text)
            )
        for name in ("grid", "group_bars", "legend"):
            getattr(self, name).toggled.connect(lambda v, n=name: self._set(_panel, n, v))
        self.legend_location.currentIndexChanged.connect(
            lambda _: self._set(_panel, "legend_location", self.legend_location.currentData())
        )
        self.legend_columns.valueChanged.connect(lambda v: self._set(_panel, "legend_columns", v))
        self.width_cm.valueChanged.connect(lambda v: self._set(_whole, "width_in", v / CM_PER_INCH))
        self.height_cm.valueChanged.connect(
            lambda v: self._set(_whole, "height_in", v / CM_PER_INCH)
        )
        self.dpi.valueChanged.connect(lambda v: self._set(_whole, "dpi", v))

    def _limits(self):
        return (
            (self.x_min, _x_axis, "min"),
            (self.x_max, _x_axis, "max"),
            (self.y_min, _y_axis, "min"),
            (self.y_max, _y_axis, "max"),
            (self.y2_min, _y2_axis, "min"),
            (self.y2_max, _y2_axis, "max"),
        )

    def set_figure(self, figure: FigureSpec) -> None:
        self._figure = None
        panel = figure.panels[0]
        self.title.setText(figure.title)
        self.x_label.setText(panel.x_axis.label)
        self.y_label.setText(panel.y_axis.label)
        self.y2_label.setText(panel.y2_axis.label)
        for widget, axis, name in self._limits():
            widget.setStyleSheet("")
            widget.setText(_number_text(getattr(axis(figure), name)))
        for name in ("grid", "group_bars", "legend"):
            getattr(self, name).setChecked(getattr(panel, name))
        self.legend_location.setCurrentIndex(self.legend_location.findData(panel.legend_location))
        self.legend_columns.setValue(panel.legend_columns)
        self.width_cm.setValue(figure.width_in * CM_PER_INCH)
        self.height_cm.setValue(figure.height_in * CM_PER_INCH)
        self.dpi.setValue(figure.dpi)
        self._figure = figure

    def _set(self, target, name: str, value) -> None:
        if self._figure is None:
            return
        setattr(target(self._figure), name, value)
        self.changed.emit()

    def _set_limit(self, widget: QLineEdit, axis, name: str, text: str) -> None:
        if self._figure is None:
            return
        ok, value = _parse_number(widget, text)
        if ok:
            self._set(axis, name, value)


def _whole(figure: FigureSpec):
    return figure


def _panel(figure: FigureSpec):
    return figure.panels[0]


def _x_axis(figure: FigureSpec):
    return figure.panels[0].x_axis


def _y_axis(figure: FigureSpec):
    return figure.panels[0].y_axis


def _y2_axis(figure: FigureSpec):
    return figure.panels[0].y2_axis
