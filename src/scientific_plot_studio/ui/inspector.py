"""Property editors. Each widget writes only its own model field, then emits `changed`."""

import math

import pandas as pd
from PySide6.QtCore import Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QDoubleSpinBox,
    QFormLayout,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QWidget,
)

from ..models import FigureSpec, LayerSpec
from .widgets import combo, search_combo

KINDS = {"line": "Linha", "scatter": "Dispersão", "bar": "Barra", "area": "Área"}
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
FIELDS_BY_KIND = {
    "line": ("linewidth", "linestyle", "marker", "markersize"),
    "scatter": ("marker", "markersize"),
    "bar": ("baseline", "bar_width"),
    "area": ("linewidth", "baseline"),
}
CM_PER_INCH = 2.54


def _spin(minimum: float, maximum: float, step: float) -> QDoubleSpinBox:
    box = QDoubleSpinBox(decimals=2, singleStep=step)
    box.setRange(minimum, maximum)
    return box


class LayerInspector(QWidget):
    changed = Signal()

    def __init__(self):
        super().__init__()
        self._layer: LayerSpec | None = None
        self._tables: dict[str, pd.DataFrame] = {}
        self._form = QFormLayout(self)

        self.label = QLineEdit()
        self.kind = combo(KINDS)
        self.source = search_combo()
        self.x = search_combo()
        self.y = search_combo()
        self.color = QPushButton()
        self.linewidth = _spin(0, 50, 0.25)
        self.linestyle = combo(LINE_STYLES)
        self.marker = combo(MARKERS)
        self.markersize = _spin(0, 100, 0.5)
        self.alpha = _spin(0, 1, 0.05)
        self.baseline = _spin(-1e12, 1e12, 1)
        self.baseline.setDecimals(6)
        self.bar_width = _spin(0.01, 1, 0.05)
        self.in_legend = QCheckBox("mostrar")

        for name, title in (
            ("label", "&Nome na legenda"),
            ("kind", "&Tipo"),
            ("source", "&Fonte"),
            ("x", "Coluna &X"),
            ("y", "Coluna &Y"),
            ("color", "C&or"),
            ("linewidth", "&Espessura"),
            ("linestyle", "Tra&ço"),
            ("marker", "&Marcador"),
            ("markersize", "Tamanho do marcador"),
            ("alpha", "O&pacidade"),
            ("baseline", "Linha de &base"),
            ("bar_width", "&Largura da barra"),
            ("in_legend", "Na &legenda"),
        ):
            self._form.addRow(title, getattr(self, name))

        self.label.textChanged.connect(lambda text: self._set("label", text))
        for name in ("kind", "linestyle", "marker"):
            box = getattr(self, name)
            box.currentIndexChanged.connect(lambda _, n=name, b=box: self._set(n, b.currentData()))
        for name in ("x", "y"):
            box = getattr(self, name)
            box.currentIndexChanged.connect(lambda _, n=name, b=box: self._set(n, b.currentData()))
        self.source.currentIndexChanged.connect(self._change_source)
        for name in ("linewidth", "markersize", "alpha", "baseline", "bar_width"):
            getattr(self, name).valueChanged.connect(lambda value, n=name: self._set(n, value))
        self.in_legend.toggled.connect(lambda value: self._set("in_legend", value))
        self.color.clicked.connect(self._pick_color)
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
        for name in ("kind", "linestyle", "marker"):
            box = getattr(self, name)
            box.setCurrentIndex(box.findData(getattr(layer, name)))
        self.source.clear()
        for source_id, source_name in source_names.items():
            self.source.addItem(source_name, source_id)
        self.source.setCurrentIndex(self.source.findData(layer.source))
        self._fill_columns(layer)
        for name in ("linewidth", "markersize", "alpha", "baseline", "bar_width"):
            getattr(self, name).setValue(getattr(layer, name))
        self.in_legend.setChecked(layer.in_legend)
        self._layer = layer
        self._show_color()
        self._show_rows()

    def _fill_columns(self, layer: LayerSpec) -> None:
        table = self._tables.get(layer.source)
        columns = [] if table is None else list(table.columns)
        for box, current in ((self.x, layer.x), (self.y, layer.y)):
            box.clear()
            for column in columns:
                box.addItem(column, column)
            if current not in columns:  # never fall back to a column by position
                box.addItem(f"{current} (ausente)", current)
            box.setCurrentIndex(box.findData(current))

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

    def _show_rows(self) -> None:
        for name in ("linewidth", "linestyle", "marker", "markersize", "baseline", "bar_width"):
            visible = name in FIELDS_BY_KIND[self._layer.kind]
            self._form.setRowVisible(getattr(self, name), visible)

    def _show_color(self) -> None:
        color = self._layer.color
        self.color.setText(color or "automática")
        self.color.setStyleSheet(
            f"border-left: 24px solid {color}; padding: 4px;" if color.startswith("#") else ""
        )

    def _pick_color(self) -> None:
        color = QColorDialog.getColor(QColor(self._layer.color or "#1f77b4"), self)
        if color.isValid():
            self._set("color", color.name())
            self._show_color()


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
        self.x_min, self.x_max = QLineEdit(), QLineEdit()
        self.y_min, self.y_max = QLineEdit(), QLineEdit()
        self.grid = QCheckBox("mostrar")
        self.legend = QCheckBox("mostrar")
        self.legend_location = combo(LEGEND_LOCATIONS)
        self.legend_columns = QSpinBox(minimum=1, maximum=12)
        self.width_cm = _spin(1.3, 254, 0.5)
        self.height_cm = _spin(1.3, 254, 0.5)
        self.dpi = QSpinBox(minimum=50, maximum=2400, singleStep=50)
        for limit in (self.x_min, self.x_max, self.y_min, self.y_max):
            limit.setPlaceholderText("automático")
        for title, widget in (
            ("&Título", self.title),
            ("Rótulo &X", self.x_label),
            ("Rótulo &Y", self.y_label),
            ("X mínimo", self.x_min),
            ("X máximo", self.x_max),
            ("Y mínimo", self.y_min),
            ("Y máximo", self.y_max),
            ("&Grade", self.grid),
            ("&Legenda", self.legend),
            ("Posição da legenda", self.legend_location),
            ("Colunas da legenda", self.legend_columns),
            ("Largura (cm)", self.width_cm),
            ("Altura (cm)", self.height_cm),
            ("&DPI (exportação PNG)", self.dpi),
        ):
            form.addRow(title, widget)

        self.title.textChanged.connect(lambda v: self._set(lambda f: f, "title", v))
        self.x_label.textChanged.connect(lambda v: self._set(_x_axis, "label", v))
        self.y_label.textChanged.connect(lambda v: self._set(_y_axis, "label", v))
        for widget, axis, name in self._limits():
            widget.textChanged.connect(
                lambda text, w=widget, a=axis, n=name: self._set_limit(w, a, n, text)
            )
        self.grid.toggled.connect(lambda v: self._set(_panel, "grid", v))
        self.legend.toggled.connect(lambda v: self._set(_panel, "legend", v))
        self.legend_location.currentIndexChanged.connect(
            lambda _: self._set(_panel, "legend_location", self.legend_location.currentData())
        )
        self.legend_columns.valueChanged.connect(lambda v: self._set(_panel, "legend_columns", v))
        self.width_cm.valueChanged.connect(
            lambda v: self._set(lambda f: f, "width_in", v / CM_PER_INCH)
        )
        self.height_cm.valueChanged.connect(
            lambda v: self._set(lambda f: f, "height_in", v / CM_PER_INCH)
        )
        self.dpi.valueChanged.connect(lambda v: self._set(lambda f: f, "dpi", v))

    def _limits(self):
        return (
            (self.x_min, _x_axis, "min"),
            (self.x_max, _x_axis, "max"),
            (self.y_min, _y_axis, "min"),
            (self.y_max, _y_axis, "max"),
        )

    def set_figure(self, figure: FigureSpec) -> None:
        self._figure = None
        panel = figure.panels[0]
        self.title.setText(figure.title)
        self.x_label.setText(panel.x_axis.label)
        self.y_label.setText(panel.y_axis.label)
        for widget, axis, name in self._limits():
            value = getattr(axis(figure), name)
            widget.setStyleSheet("")
            widget.setText("" if value is None else f"{value:.15g}".replace(".", ","))
        self.grid.setChecked(panel.grid)
        self.legend.setChecked(panel.legend)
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
        try:
            value = float(text.strip().replace(",", ".")) if text.strip() else None
            if value is not None and not math.isfinite(value):
                raise ValueError
        except ValueError:
            widget.setStyleSheet("border: 1px solid red;")
            widget.setToolTip("Digite um número ou deixe vazio.")
            return
        widget.setStyleSheet("")
        widget.setToolTip("")
        self._set(axis, name, value)


def _panel(figure: FigureSpec):
    return figure.panels[0]


def _x_axis(figure: FigureSpec):
    return figure.panels[0].x_axis


def _y_axis(figure: FigureSpec):
    return figure.panels[0].y_axis
