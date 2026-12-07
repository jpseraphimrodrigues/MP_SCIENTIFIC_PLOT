"""Panel (axes, legend) and figure (grid, size, presets) editors."""

from collections.abc import Callable

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QCheckBox, QFormLayout, QLineEdit, QSpinBox, QWidget

from ..models import FigureSpec, PanelSpec, SpecError, set_grid
from ..models.presets import PALETTES, SIZE_PRESETS, apply_palette, apply_size_preset
from .fields import mark, number_text, parse_number, spin
from .widgets import combo

LEGEND_LOCATIONS = {
    "best": "automática",
    "upper left": "acima, à esquerda",
    "upper right": "acima, à direita",
    "lower left": "abaixo, à esquerda",
    "lower right": "abaixo, à direita",
    "center": "centro",
    "outside right": "fora, à direita",
    "outside bottom": "fora, abaixo",
    "custom": "onde foi arrastada",
}
AXES = {"x_axis": "X", "y_axis": "Y esquerdo", "y2_axis": "Y direito"}
GRIDS = ("1x1", "2x1", "3x1", "4x1", "1x2", "2x2", "2x3", "3x2")
CM_PER_INCH = 2.54


class PanelInspector(QWidget):
    changed = Signal()

    def __init__(self):
        super().__init__()
        self._panel: PanelSpec | None = None
        form = QFormLayout(self)
        self.title = QLineEdit()
        self.axis = combo(AXES)
        self.label = QLineEdit()
        self.minimum, self.maximum = QLineEdit(), QLineEdit()
        self.scale = combo({"linear": "linear", "log": "logarítmica"})
        self.invert = QCheckBox("invertido")
        self.tick_step = QLineEdit()
        self.decimals = QSpinBox(minimum=-1, maximum=10)
        self.decimals.setSpecialValueText("automáticas")
        self.date_format = QLineEdit()
        self.date_format.setPlaceholderText("ex.: %H:%M")
        self.rotation = spin(-90, 90, 15, 0)
        self.grid = QCheckBox("mostrar")
        self.minor_grid = QCheckBox("mostrar")
        self.group_bars = QCheckBox("lado a lado")
        self.legend = QCheckBox("mostrar")
        self.legend_location = combo(LEGEND_LOCATIONS)
        self.legend_columns = QSpinBox(minimum=1, maximum=12)
        self.legend_size = spin(0, 40, 1, 1)
        self.legend_size.setSpecialValueText("automático")
        for limit in (self.minimum, self.maximum, self.tick_step):
            limit.setPlaceholderText("automático")
        for title, widget in (
            ("&Título do painel", self.title),
            ("&Eixo a editar", self.axis),
            ("&Rótulo", self.label),
            ("Mínimo", self.minimum),
            ("Máximo", self.maximum),
            ("Escala", self.scale),
            ("Sentido", self.invert),
            ("Passo das marcas", self.tick_step),
            ("Casas decimais", self.decimals),
            ("Formato de data", self.date_format),
            ("Rotação", self.rotation),
            ("&Grade", self.grid),
            ("Grade menor", self.minor_grid),
            ("Grupos de barras", self.group_bars),
            ("&Legenda", self.legend),
            ("Posição", self.legend_location),
            ("Colunas", self.legend_columns),
            ("Tamanho (pt)", self.legend_size),
        ):
            form.addRow(title, widget)

        self.title.textChanged.connect(lambda v: self._set("title", v))
        self.axis.currentIndexChanged.connect(lambda _: self._show_axis())
        self.label.textChanged.connect(lambda v: self._set_axis("label", v))
        for name, widget in (("min", self.minimum), ("max", self.maximum)):
            widget.textChanged.connect(lambda text, n=name, w=widget: self._set_number(n, w, text))
        self.tick_step.textChanged.connect(
            lambda text: self._set_number("tick_step", self.tick_step, text, positive=True)
        )
        self.scale.currentIndexChanged.connect(
            lambda _: self._set_axis("scale", self.scale.currentData())
        )
        self.invert.toggled.connect(lambda v: self._set_axis("invert", v))
        self.decimals.valueChanged.connect(
            lambda v: self._set_axis("decimals", None if v < 0 else v)
        )
        self.date_format.textChanged.connect(lambda v: self._set_axis("date_format", v[:40]))
        self.rotation.valueChanged.connect(lambda v: self._set_axis("rotation", v))
        for name in ("grid", "minor_grid", "group_bars", "legend"):
            getattr(self, name).toggled.connect(lambda v, n=name: self._set(n, v))
        self.legend_location.currentIndexChanged.connect(
            lambda _: self._set("legend_location", self.legend_location.currentData())
        )
        self.legend_columns.valueChanged.connect(lambda v: self._set("legend_columns", v))
        self.legend_size.valueChanged.connect(
            lambda v: self._set("legend_size", v if v >= 4 else None)
        )

    def set_panel(self, panel: PanelSpec) -> None:
        self._panel = None  # nothing is written while the widgets are being filled
        self.title.setText(panel.title)
        for name in ("grid", "minor_grid", "group_bars", "legend"):
            getattr(self, name).setChecked(getattr(panel, name))
        self.legend_location.setCurrentIndex(self.legend_location.findData(panel.legend_location))
        self.legend_columns.setValue(panel.legend_columns)
        self.legend_size.setValue(panel.legend_size or 0)
        self._panel = panel
        self._show_axis()

    def _show_axis(self) -> None:
        panel, self._panel = self._panel, None
        if panel is None:
            return
        axis = getattr(panel, self.axis.currentData())
        self.label.setText(axis.label)
        for widget, value in (
            (self.minimum, axis.min),
            (self.maximum, axis.max),
            (self.tick_step, axis.tick_step),
        ):
            mark(widget, "")
            widget.setText(number_text(value))
        self.scale.setCurrentIndex(self.scale.findData(axis.scale))
        self.invert.setChecked(axis.invert)
        self.decimals.setValue(-1 if axis.decimals is None else axis.decimals)
        self.date_format.setText(axis.date_format)
        self.rotation.setValue(axis.rotation)
        self._panel = panel

    def _set(self, name: str, value) -> None:
        if self._panel is not None:
            setattr(self._panel, name, value)
            self.changed.emit()

    def _set_axis(self, name: str, value) -> None:
        if self._panel is not None:
            setattr(getattr(self._panel, self.axis.currentData()), name, value)
            self.changed.emit()

    def _set_number(self, name: str, widget: QLineEdit, text: str, positive=False) -> None:
        if self._panel is None:
            return
        ok, value = parse_number(widget, text)
        if ok and positive and value is not None and value <= 0:
            mark(widget, "Use um número positivo.")
        elif ok:
            self._set_axis(name, value)


class FigureInspector(QWidget):
    changed = Signal()
    grid_changed = Signal()  # panels were added or removed
    restyled = Signal()  # a preset rewrote several fields

    def __init__(self):
        super().__init__()
        self._figure: FigureSpec | None = None
        form = QFormLayout(self)
        self.title = QLineEdit()
        self.grid_preset = combo({"": "escolher…", **{g: g.replace("x", " × ") for g in GRIDS}})
        self.rows = QSpinBox(minimum=1, maximum=8)
        self.cols = QSpinBox(minimum=1, maximum=8)
        self.row_heights = QLineEdit()
        self.col_widths = QLineEdit()
        for widget in (self.row_heights, self.col_widths):
            widget.setPlaceholderText("iguais; ex.: 2 1")
        self.share_x = QCheckBox("compartilhar X")
        self.share_y = QCheckBox("compartilhar Y")
        self.hide_inner_labels = QCheckBox("só nas bordas")
        self.global_legend = combo(
            {"": "não (uma por painel)", "bottom": "abaixo", "right": "à direita", "top": "acima"}
        )
        self.global_legend_columns = QSpinBox(minimum=1, maximum=12)
        self.size_preset = combo(
            {"": "personalizado", **{k: v[0] for k, v in SIZE_PRESETS.items()}}
        )
        self.width_cm = spin(1.3, 254, 0.5)
        self.height_cm = spin(1.3, 254, 0.5)
        self.font_size = spin(4, 40, 1, 1)
        self.dpi = QSpinBox(minimum=50, maximum=2400, singleStep=50)
        self.palette_preset = combo({"": "aplicar…", **PALETTES})
        for title, widget in (
            ("Título &geral", self.title),
            ("Grade pronta", self.grid_preset),
            ("Linhas", self.rows),
            ("Colunas", self.cols),
            ("Alturas relativas", self.row_heights),
            ("Larguras relativas", self.col_widths),
            ("Eixos", self.share_x),
            ("", self.share_y),
            ("Rótulos repetidos", self.hide_inner_labels),
            ("Legenda única", self.global_legend),
            ("Colunas dela", self.global_legend_columns),
            ("Tamanho pronto", self.size_preset),
            ("Largura (cm)", self.width_cm),
            ("Altura (cm)", self.height_cm),
            ("Fonte (pt)", self.font_size),
            ("&DPI (PNG/TIFF)", self.dpi),
            ("Paleta", self.palette_preset),
        ):
            form.addRow(title, widget)

        self.title.textChanged.connect(lambda v: self._set("title", v))
        self.grid_preset.activated.connect(lambda _: self._apply_grid_preset())
        self.rows.valueChanged.connect(lambda _: self._resize_grid())
        self.cols.valueChanged.connect(lambda _: self._resize_grid())
        self.row_heights.textChanged.connect(
            lambda t: self._set_ratios("row_heights", "rows", self.row_heights, t)
        )
        self.col_widths.textChanged.connect(
            lambda t: self._set_ratios("col_widths", "cols", self.col_widths, t)
        )
        for name in ("share_x", "share_y", "hide_inner_labels"):
            getattr(self, name).toggled.connect(lambda v, n=name: self._set(n, v))
        self.global_legend.currentIndexChanged.connect(
            lambda _: self._set("global_legend", self.global_legend.currentData())
        )
        self.global_legend_columns.valueChanged.connect(
            lambda v: self._set("global_legend_columns", v)
        )
        self.width_cm.valueChanged.connect(lambda v: self._set("width_in", v / CM_PER_INCH))
        self.height_cm.valueChanged.connect(lambda v: self._set("height_in", v / CM_PER_INCH))
        self.font_size.valueChanged.connect(lambda v: self._set("font_size", v))
        self.dpi.valueChanged.connect(lambda v: self._set("dpi", v))
        self.size_preset.activated.connect(
            lambda _: self._apply(apply_size_preset, self.size_preset)
        )
        self.palette_preset.activated.connect(
            lambda _: self._apply(apply_palette, self.palette_preset)
        )

    def set_figure(self, figure: FigureSpec) -> None:
        self._figure = None
        self.title.setText(figure.title)
        self.rows.setValue(figure.rows)
        self.cols.setValue(figure.cols)
        for widget, ratios in (
            (self.row_heights, figure.row_heights),
            (self.col_widths, figure.col_widths),
        ):
            mark(widget, "")
            widget.setText(" ".join(number_text(r) for r in ratios))
        for name in ("share_x", "share_y", "hide_inner_labels"):
            getattr(self, name).setChecked(getattr(figure, name))
        self.global_legend.setCurrentIndex(self.global_legend.findData(figure.global_legend))
        self.global_legend_columns.setValue(figure.global_legend_columns)
        self.width_cm.setValue(figure.width_in * CM_PER_INCH)
        self.height_cm.setValue(figure.height_in * CM_PER_INCH)
        self.font_size.setValue(figure.font_size)
        self.dpi.setValue(figure.dpi)
        for box in (self.grid_preset, self.size_preset, self.palette_preset):
            box.setCurrentIndex(0)
        self._figure = figure

    def _set(self, name: str, value) -> None:
        if self._figure is not None:
            setattr(self._figure, name, value)
            self.changed.emit()

    def _set_ratios(self, name: str, count: str, widget: QLineEdit, text: str) -> None:
        if self._figure is None:
            return
        parts = text.replace(";", " ").split()
        parsed = [parse_number(widget, part) for part in parts]
        values = [value for ok, value in parsed if ok and value and value > 0]
        if parts and len(values) != getattr(self._figure, count):
            mark(widget, f"Informe {getattr(self._figure, count)} números positivos.")
            return
        mark(widget, "")
        self._set(name, values)

    def _apply_grid_preset(self) -> None:
        if self.grid_preset.currentData():
            rows, cols = map(int, self.grid_preset.currentData().split("x"))
            self._change_grid(rows, cols)
            self.grid_preset.setCurrentIndex(0)

    def _resize_grid(self) -> None:
        self._change_grid(self.rows.value(), self.cols.value())

    def _change_grid(self, rows: int, cols: int) -> None:
        figure = self._figure
        if figure is None:
            return
        try:
            set_grid(figure, rows, cols)
        except SpecError as error:
            self.set_figure(figure)  # revert the spin boxes
            self.rows.setToolTip(f"Grade não alterada: {error}")
            return
        self.set_figure(figure)
        self.grid_changed.emit()

    def _apply(self, preset: Callable[[FigureSpec, str], None], box) -> None:
        figure, name = self._figure, box.currentData()
        if figure is None or not name:
            return
        preset(figure, name)
        self.set_figure(figure)
        self.restyled.emit()
