"""Layer editor. Each widget writes only its own model field, then emits `changed`."""

import pandas as pd
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QIcon
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QLabel,
    QLineEdit,
    QListWidget,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QToolButton,
    QWidget,
)

from ..data.importer import parse_date
from ..models import (
    ANNOTATION_KINDS,
    DATA_KINDS,
    REFERENCE_KINDS,
    ZOOM_KINDS,
    FilterSpec,
    LayerSpec,
)
from . import samples
from .fields import (
    KINDS,
    date_text,
    filter_text,
    mark,
    number_text,
    parse_number,
    spin,
)
from .widgets import combo, narrow, property_form, search_combo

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
HATCHES = ("", "/", "//", "\\\\", "|", "-", "+", "x", "xx", "o", ".", "*")
AUTOMATIC_ORDER = -1000.0
COLORMAPS = ("viridis", "plasma", "cividis", "magma", "Blues", "YlGnBu", "Greys", "coolwarm")
DATED_KINDS = ("vline", "vspan", "rect", "zoom")  # X may be typed as a date
COLOR_FIELDS = ("color_column", "colormap", "color_min", "color_max", "colorbar")
NUMBER_FIELDS = ("color_min", "color_max", "y_start", "y_end")

LINE_FIELDS = ("linewidth", "linestyle", "marker", "markersize")
FILL_FIELDS = ("fill", "hatch", "edgecolor")
FIELDS_BY_KIND = {
    "line": LINE_FIELDS,
    "step": (*LINE_FIELDS, "step_where"),
    "scatter": ("marker", "markersize", "linewidth", *COLOR_FIELDS),
    "bar": (*FILL_FIELDS, "linewidth", "baseline", "bar_width", "stack", "base_column")
    + COLOR_FIELDS,
    "area": (*FILL_FIELDS, "linewidth", "y2", "baseline", "condition", "interpolate"),
    "hline": ("value", "linewidth", "linestyle"),
    "vline": ("value", "linewidth", "linestyle"),
    "hspan": (*FILL_FIELDS, "value", "value2", "linewidth"),
    "vspan": (*FILL_FIELDS, "value", "value2", "linewidth"),
    "rect": (*FILL_FIELDS, "value", "value2", "y_start", "y_end", "linewidth"),
    "text": (
        "text",
        "value",
        "value2",
        "coords",
        "arrow_x",
        "arrow_y",
        "boxed",
        "monospace",
        "stat_list",
    ),
    "zoom": ("value", "value2", "y_start", "y_end")
    + ("box_x", "box_y", "box_width", "box_height", "connect"),
}
SPIN_FIELDS = ("linewidth", "markersize", "alpha", "baseline", "bar_width", "zorder")
BOX_FIELDS = ("box_x", "box_y", "box_width", "box_height")
# what still makes sense when several layers are edited together
SHARED_FIELDS = (
    ("kind", "axis", "color", "alpha", "zorder", "in_legend")
    + ("fill", "hatch", "edgecolor", "linewidth", "linestyle", "marker", "markersize")
    + ("baseline", "bar_width", "stack", "step_where", "condition", "interpolate")
    + ("boxed", "monospace", "colormap", "connect")
)
DATA_FIELDS = ("source", "x", "y", "filter_list", "filter_column", "filter_op", "filter_value")
# order of the rows; a section without any row for the selected kind disappears
SECTIONS = {
    "Dados": ("label", "kind", "text", "source", "x", "y", "y2", "axis", "value", "value2",
              "y_start", "y_end", "base_column", "stack", "baseline", "condition", "arrow_x",
              "arrow_y", "stat_list", "box_x", "box_y", "box_width", "box_height", "connect"),
    "Aparência": ("color", "fill", "hatch", "edgecolor", "linewidth", "linestyle", "marker",
                  "markersize", "alpha", "bar_width", "step_where", "boxed", "monospace",
                  "color_column", "colormap", "colorbar", "in_legend"),
    "Avançado": ("zorder", "interpolate", "color_min", "color_max", "coords"),
    "Filtros": ("filter_list", "filter_column", "filter_op", "filter_value"),
}  # fmt: skip
SECTION_OF = {name: section for section, names in SECTIONS.items() for name in names}
MAX_OFFERED = 200  # distinct values listed for a filter


class LayerInspector(QWidget):
    changed = Signal()
    statistic_requested = Signal()
    copy_filters_requested = Signal()

    def __init__(self):
        super().__init__()
        self._layer: LayerSpec | None = None
        self._others: list[LayerSpec] = []  # also selected: edits are written to them too
        self._mixed: set[str] = set()  # fields whose value differs between the selected layers
        self._titles: dict[str, str] = {}
        self._tables: dict[str, pd.DataFrame] = {}
        self._form = property_form(self)
        self.hint = QLabel("Nenhuma camada selecionada.", objectName="hint", wordWrap=True)
        self._form.addRow(self.hint)

        self.label = QLineEdit()
        self.kind = narrow(QComboBox())
        self.source = search_combo()
        self.x = search_combo()
        self.y = search_combo()
        self.y2 = search_combo()
        self.axis = combo({"left": "esquerdo", "right": "direito"})
        self.base_column = search_combo()
        self.base_column.setToolTip("Barra flutuante: vai da base até base + Y")
        self.color_column = search_combo()
        self.colormap = combo({name: name for name in COLORMAPS})
        self.color_min = QLineEdit(placeholderText="menor valor")
        self.color_max = QLineEdit(placeholderText="maior valor")
        self.colorbar = QLineEdit(placeholderText="sem barra de cores")
        self.y_start = QLineEdit()
        self.y_end = QLineEdit()
        self.value = QLineEdit()
        self.value2 = QLineEdit()
        self.color = QPushButton()
        self.fill = QCheckBox("preencher")
        self.hatch = narrow(QComboBox(editable=True))
        self.hatch.addItems(HATCHES)
        self.hatch.setToolTip("Repita o símbolo para uma hachura mais densa, ex.: ////")
        self.edgecolor = QPushButton()
        self.linewidth = spin(0, 50, 0.25)
        self.linestyle = combo(LINE_STYLES)
        self.marker = combo(MARKERS)
        self.markersize = spin(0, 100, 0.5)
        self.alpha = spin(0, 1, 0.05)
        self.baseline = spin(-1e12, 1e12, 1)
        self.baseline.setDecimals(6)
        self.bar_width = spin(0.01, 1, 0.05)
        self.stack = QLineEdit()
        self.stack.setPlaceholderText("mesmo nome = empilhadas")
        self.step_where = combo({"post": "após o ponto", "pre": "antes", "mid": "centrado"})
        self.condition = combo({"": "sempre", "greater": "onde Y > base", "less": "onde Y < base"})
        self.interpolate = QCheckBox("interpolar")
        self.interpolate.setToolTip("Estende o preenchimento condicional até o cruzamento")
        self.zorder = spin(AUTOMATIC_ORDER, 1000, 1)
        self.in_legend = QCheckBox("mostrar")
        self.filter_list = QListWidget(maximumHeight=70)
        self.filter_column = search_combo()
        self.filter_op = combo({op: op for op in ("==", "!=", "<", "<=", ">", ">=")})
        self.filter_value = narrow(
            QComboBox(editable=True, insertPolicy=QComboBox.InsertPolicy.NoInsert)
        )
        self.add_filter_button = QPushButton("Adicionar filtro")
        self.update_filter_button = QPushButton("Atualizar filtro selecionado")
        self.copy_filters_button = QPushButton("Copiar filtros para…")
        self.remove_filter_button = QPushButton("Remover filtro")
        self.text = QPlainTextEdit(maximumHeight=70)
        self.coords = combo({"axes": "fração do painel", "data": "dados", "figure": "figura"})
        self.arrow_x = QLineEdit()
        self.arrow_y = QLineEdit()
        self.arrow_x.setPlaceholderText("sem seta")
        self.arrow_y.setPlaceholderText("sem seta")
        self.boxed = QCheckBox("com caixa")
        self.monospace = QCheckBox("fonte monoespaçada")
        self.stat_list = QListWidget(maximumHeight=90)
        self.add_stat_button = QPushButton("Adicionar estatística…")
        self.remove_stat_button = QPushButton("Remover estatística")
        self.box_x = spin(-1, 2, 0.05)
        self.box_y = spin(-1, 2, 0.05)
        self.box_width = spin(0.05, 1, 0.05)
        self.box_height = spin(0.05, 1, 0.05)
        self.connect = QCheckBox("ligar à região")

        titles = dict(
            (
                ("label", "&Nome na legenda"),
                ("kind", "&Tipo"),
                ("text", "Texto"),
                ("source", "&Fonte"),
                ("x", "Coluna &X"),
                ("y", "Coluna &Y"),
                ("y2", "Segunda curva"),
                ("value", "Va&lor / início"),
                ("value2", "Fim / posição Y"),
                ("y_start", "Y inicial"),
                ("y_end", "Y final"),
                ("base_column", "Base por coluna"),
                ("color_column", "Cor por coluna"),
                ("colormap", "Escala de cores"),
                ("color_min", "Cor: mínimo"),
                ("color_max", "Cor: máximo"),
                ("colorbar", "Título da barra de cores"),
                ("box_x", "Caixa: posição X"),
                ("box_y", "Caixa: posição Y"),
                ("box_width", "Caixa: largura"),
                ("box_height", "Caixa: altura"),
                ("connect", "Ligação"),
                ("coords", "Coordenadas"),
                ("arrow_x", "Seta até X"),
                ("arrow_y", "Seta até Y"),
                ("boxed", "Caixa"),
                ("monospace", ""),
                ("stat_list", "Estatísticas"),
                ("axis", "E&ixo Y"),
                ("color", "C&or"),
                ("fill", "Preenchimento"),
                ("hatch", "&Hachura"),
                ("edgecolor", "Cor do contorno"),
                ("linewidth", "E&spessura"),
                ("linestyle", "Tra&ço"),
                ("marker", "&Marcador"),
                ("markersize", "Tamanho do marcador"),
                ("alpha", "Opac&idade"),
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
            )
        )
        self.headers: dict[str, QToolButton] = {}
        self._open = {"Dados": True, "Aparência": True, "Avançado": False, "Filtros": False}
        self._applicable: set[str] = set()
        for section, names in SECTIONS.items():
            header = QToolButton(
                text=section,
                checkable=True,
                checked=self._open[section],
                toolButtonStyle=Qt.ToolButtonStyle.ToolButtonTextBesideIcon,
                objectName="section",
            )
            header.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            header.clicked.connect(lambda checked, s=section: self._toggle(s, checked))
            self.headers[section] = header
            self._form.addRow(header)
            for name in names:
                self._form.addRow(titles[name], getattr(self, name))
                self._titles[name] = titles[name]
                if name == "stat_list":  # its buttons belong right below it
                    self._form.addRow(self.add_stat_button)
                    self._form.addRow(self.remove_stat_button)
        for button in (
            self.add_filter_button,
            self.update_filter_button,
            self.remove_filter_button,
            self.copy_filters_button,
        ):
            self._form.addRow(button)
        for name, suffix in (("linewidth", " pt"), ("markersize", " pt")):
            getattr(self, name).setSuffix(suffix)
        self.draw_samples()

        for name in ("label", "stack", "colorbar"):
            getattr(self, name).textChanged.connect(lambda text, n=name: self._set(n, text))
        for name in (
            "kind",
            "axis",
            "linestyle",
            "marker",
            "step_where",
            "condition",
            "coords",
            "x",
            "y",
            "base_column",
            "color_column",
            "colormap",
        ):
            box = getattr(self, name)
            box.currentIndexChanged.connect(lambda _, n=name, b=box: self._set(n, b.currentData()))
        self.y2.currentIndexChanged.connect(lambda _: self._set("y2", self.y2.currentData()))
        self.hatch.currentTextChanged.connect(self._set_hatch)
        self.source.currentIndexChanged.connect(self._change_source)
        for name in SPIN_FIELDS:
            getattr(self, name).valueChanged.connect(lambda value, n=name: self._set_spin(n, value))
        for name in ("value", "value2"):
            widget = getattr(self, name)
            widget.textChanged.connect(lambda text, n=name, w=widget: self._set_value(n, w, text))
        for name in NUMBER_FIELDS:
            widget = getattr(self, name)
            widget.textChanged.connect(lambda text, n=name, w=widget: self._set_number(n, w, text))
        for index, name in enumerate(BOX_FIELDS):
            getattr(self, name).valueChanged.connect(lambda v, i=index: self._set_box(i, v))
        for name in ("fill", "interpolate", "in_legend", "boxed", "monospace", "connect"):
            getattr(self, name).toggled.connect(lambda value, n=name: self._set(n, value))
        self.color.clicked.connect(lambda: self._pick_color("color"))
        self.edgecolor.clicked.connect(lambda: self._pick_color("edgecolor"))
        self.text.textChanged.connect(lambda: self._set("text", self.text.toPlainText()))
        for name in ("arrow_x", "arrow_y"):
            widget = getattr(self, name)
            widget.textChanged.connect(lambda text, n=name, w=widget: self._set_arrow(n, w, text))
        self.add_stat_button.clicked.connect(lambda: self.statistic_requested.emit())
        self.remove_stat_button.clicked.connect(self._remove_stat)
        self.add_filter_button.clicked.connect(self._add_filter)
        self.update_filter_button.clicked.connect(self._update_filter)
        self.copy_filters_button.clicked.connect(lambda: self.copy_filters_requested.emit())
        self.filter_list.currentRowChanged.connect(self._show_filter)
        self.filter_column.currentIndexChanged.connect(lambda _: self._offer_values())
        self.remove_filter_button.clicked.connect(self._remove_filter)
        self.set_layer(None, {}, {})

    def set_layer(
        self,
        layer: LayerSpec | None,
        tables: dict[str, pd.DataFrame],
        source_names: dict[str, str],
        others: list[LayerSpec] | None = None,
    ) -> None:
        self._layer = None  # nothing is written while the widgets are being filled
        self._others, self._mixed = list(others or []), set()
        for name, title in self._titles.items():
            self._set_title(name, title)
        for name in SPIN_FIELDS:
            getattr(self, name).setSpecialValueText("automática" if name == "zorder" else "")
        if layer is not None and layer.kind in ("rect", "zoom"):
            self._set_title("value", "X inicial")
            self._set_title("value2", "X final")
        self._tables = tables
        self.setEnabled(layer is not None)
        self._form.setRowVisible(self.hint, layer is None)
        if layer is None:
            self._applicable = set()
            for row in range(1, self._form.rowCount()):
                self._form.setRowVisible(row, False)
            return
        self.label.setText(layer.label)
        self.stack.setText(layer.stack)
        self.colorbar.setText(layer.colorbar)
        self.colormap.setCurrentIndex(self.colormap.findData(layer.colormap))
        if self.colormap.currentIndex() < 0:  # a map set by hand in the project file
            self.colormap.addItem(layer.colormap, layer.colormap)
            self.colormap.setCurrentIndex(self.colormap.findData(layer.colormap))
        for name in NUMBER_FIELDS:
            mark(getattr(self, name), "")
            getattr(self, name).setText(number_text(getattr(layer, name)))
        self.kind.clear()  # data layers, references and annotations do not turn into each other
        for kind in _family(layer.kind):
            self.kind.addItem(KINDS[kind], kind)
        for name in ("kind", "axis", "linestyle", "marker", "step_where", "condition", "coords"):
            box = getattr(self, name)
            box.setCurrentIndex(box.findData(getattr(layer, name)))
        self.hatch.setCurrentText(layer.hatch)
        self.source.clear()
        for source_id, source_name in source_names.items():
            self.source.addItem(source_name, source_id)
        self.source.setCurrentIndex(self.source.findData(layer.source))
        self._fill_columns(layer)
        for name in SPIN_FIELDS:
            value = getattr(layer, name)
            getattr(self, name).setValue(AUTOMATIC_ORDER if value is None else value)
        for name, value in zip(BOX_FIELDS, layer.box, strict=False):
            getattr(self, name).setValue(value)
        for name in ("value", "value2"):
            mark(getattr(self, name), "")
            show = date_text if layer.date_values else number_text
            getattr(self, name).setText(show(getattr(layer, name)))
        for name in ("arrow_x", "arrow_y"):
            mark(getattr(self, name), "")
            getattr(self, name).setText(number_text(getattr(layer, name)))
        self.text.setPlainText(layer.text)
        for name in ("fill", "interpolate", "in_legend", "boxed", "monospace", "connect"):
            getattr(self, name).setChecked(getattr(layer, name))
        self._show_mixed(layer)
        self._layer = layer
        self._offer_values()
        self._show_filters()
        self._show_stats()
        self._show_colors()
        self._show_rows()

    def isRowShown(self, name: str) -> bool:
        """The field applies to the selection, even if its section is closed."""
        return name in self._applicable

    def draw_samples(self) -> None:
        """Pictures inside the choices; drawn again when the theme changes."""
        for index in range(self.linestyle.count()):
            self.linestyle.setItemIcon(index, samples.line_style(self.linestyle.itemData(index)))
        for index in range(self.marker.count()):
            self.marker.setItemIcon(index, samples.marker(self.marker.itemData(index)))
        for index in range(self.hatch.count()):
            self.hatch.setItemIcon(index, samples.hatch(self.hatch.itemText(index)))
        for box in (self.linestyle, self.marker, self.hatch):
            box.setIconSize(samples.SIZE)
        if self._layer is not None:
            self._show_colors()

    def _toggle(self, section: str, opened: bool) -> None:
        self._open[section] = opened
        self._show_sections()

    def _show_sections(self) -> None:
        for section, names in SECTIONS.items():
            applies = any(name in self._applicable for name in names)
            header = self.headers[section]
            self._form.setRowVisible(header, applies)
            header.setChecked(self._open[section])
            arrow = Qt.ArrowType.DownArrow if self._open[section] else Qt.ArrowType.RightArrow
            header.setArrowType(arrow)
        for name in self._titles:
            shown = name in self._applicable and self._open[SECTION_OF[name]]
            self._form.setRowVisible(getattr(self, name), shown)
        for button in (
            self.add_filter_button,
            self.update_filter_button,
            self.remove_filter_button,
            self.copy_filters_button,
        ):
            self._form.setRowVisible(
                button, "filter_list" in self._applicable and self._open["Filtros"]
            )
        for button in (self.add_stat_button, self.remove_stat_button):
            self._form.setRowVisible(
                button, "stat_list" in self._applicable and self._open["Dados"]
            )

    def row_title(self, name: str) -> str:
        label = self._form.labelForField(getattr(self, name))
        return "" if label is None else label.text()

    def _set_title(self, name: str, title: str) -> None:
        label = self._form.labelForField(getattr(self, name))
        if label is not None:
            label.setText(title)

    def _show_mixed(self, layer: LayerSpec) -> None:
        """Blank the fields whose value is not the same in every selected layer."""
        for name in SHARED_FIELDS:
            if all(getattr(other, name) == getattr(layer, name) for other in self._others):
                continue
            self._mixed.add(name)
            self._set_title(name, f"{self._titles[name] or name} (vários)")
            widget = getattr(self, name)
            if name in SPIN_FIELDS:
                widget.setSpecialValueText("vários")
                widget.setValue(widget.minimum())
            elif name == "hatch":
                widget.setCurrentText("")
            elif isinstance(widget, QComboBox):
                widget.setCurrentIndex(-1)
            elif isinstance(widget, QCheckBox):
                widget.setChecked(False)

    def _set_spin(self, name: str, value: float) -> None:
        if name in self._mixed and value == getattr(self, name).minimum():
            return  # still showing "vários"
        self._set(name, None if name == "zorder" and value == AUTOMATIC_ORDER else value)

    def _set_box(self, index: int, value: float) -> None:
        if self._layer is None:
            return
        box = list(self._layer.box)
        box[index] = value
        self._set("box", box)

    def _fill_columns(self, layer: LayerSpec) -> None:
        table = self._tables.get(layer.source)
        columns = [] if table is None else list(table.columns)
        empty = {
            self.y2: "(linha de base)",
            self.base_column: "(nenhuma)",
            self.color_column: "(cor única)",
        }
        for box, current in (
            (self.x, layer.x),
            (self.y, layer.y),
            (self.y2, layer.y2),
            (self.base_column, layer.base_column),
            (self.color_column, layer.color_column),
        ):
            box.clear()
            if box in empty:
                box.addItem(empty[box], "")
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
        if self._layer is None or (value is None and name == "kind"):
            return
        for layer in (self._layer, *self._others):
            if name != "kind" or value in _family(layer.kind):
                setattr(layer, name, value)
        if name in self._mixed:
            self._mixed.discard(name)
            self._set_title(name, self._titles[name])
        if name == "kind":
            self._show_rows()
        self.changed.emit()

    def _set_hatch(self, text: str) -> None:
        if set(text) <= set("/\\|-+xo.*") and len(text) <= 12:
            mark(self.hatch, "")
            self._set("hatch", text)
        else:
            mark(self.hatch, "Use / \\ | - + x o . *")

    def _set_number(self, name: str, widget: QLineEdit, text: str) -> None:
        if self._layer is None:
            return
        ok, value = parse_number(widget, text)
        if ok:
            self._set(name, value)

    def _set_value(self, name: str, widget: QLineEdit, text: str) -> None:
        if self._layer is None:
            return
        if self._layer.kind in DATED_KINDS:
            when = parse_date(text)
            if when is not None:
                mark(widget, "")
                self._layer.date_values = True
                self._set(name, when)
                return
        ok, value = parse_number(widget, text)
        if ok and value is not None:
            if self._layer.kind in DATED_KINDS:
                self._layer.date_values = False
            self._set(name, value)

    def _set_arrow(self, name: str, widget: QLineEdit, text: str) -> None:
        if self._layer is None:
            return
        ok, value = parse_number(widget, text)
        if not ok:
            return
        # the arrow needs both coordinates: apply them together
        other = "arrow_y" if name == "arrow_x" else "arrow_x"
        ok, paired = parse_number(getattr(self, other), getattr(self, other).text())
        if value is None:
            self._layer.arrow_x = self._layer.arrow_y = None
            self.changed.emit()
        elif ok and paired is not None:
            setattr(self._layer, other, paired)
            self._set(name, value)

    def refresh_stats(self) -> None:
        self._show_stats()

    def _show_stats(self) -> None:
        self.stat_list.clear()
        for stat in self._layer.stats:
            self.stat_list.addItem(f"{stat.label or stat.op}: {stat.op}({stat.column})")

    def _remove_stat(self) -> None:
        row = self.stat_list.currentRow()
        if self._layer is None or row < 0:
            return
        del self._layer.stats[row]
        self._show_stats()
        self.changed.emit()

    def _offer_values(self) -> None:
        """List the values that exist in the chosen column."""
        self.filter_value.clear()
        table = None if self._layer is None else self._tables.get(self._layer.source)
        column = self.filter_column.currentData()
        if table is not None and column in table.columns:
            values = table[column].dropna().unique()
            if len(values) <= MAX_OFFERED:
                self.filter_value.addItems([filter_text(value) for value in values])
        self.filter_value.setCurrentIndex(-1)
        self.filter_value.clearEditText()

    def _show_filter(self, row: int) -> None:
        """Selecting a filter loads it into the fields, ready to be changed."""
        if self._layer is None or not 0 <= row < len(self._layer.filters):
            return
        rule = self._layer.filters[row]
        self.filter_column.setCurrentIndex(self.filter_column.findData(rule.column))
        self.filter_op.setCurrentIndex(self.filter_op.findData(rule.op))
        self.filter_value.setCurrentText(rule.value)

    def _typed_filter(self) -> FilterSpec | None:
        column = self.filter_column.currentData()
        value = self.filter_value.currentText().strip()
        if self._layer is None or column is None or not value:
            return None
        return FilterSpec(column, self.filter_op.currentData(), value)

    def _add_filter(self) -> None:
        rule = self._typed_filter()
        if rule is None:
            return
        self._layer.filters.append(rule)
        self.filter_value.clearEditText()
        self._show_filters()
        self.changed.emit()

    def _update_filter(self) -> None:
        row = self.filter_list.currentRow()
        rule = self._typed_filter()
        if rule is None or row < 0:
            return
        self._layer.filters[row] = rule
        self._show_filters()
        self.filter_list.setCurrentRow(row)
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
        layers = [self._layer, *self._others]
        visible = set.intersection(*(_fields(layer.kind) for layer in layers))
        if self._others:
            visible &= set(SHARED_FIELDS)
            if len({_family(layer.kind) for layer in layers}) > 1:
                visible.discard("kind")
        self._applicable = visible
        if self._layer.filters:  # active filters change the data: never hidden by default
            self._open["Filtros"] = True
        self._show_sections()

    def _show_colors(self) -> None:
        for name in ("color", "edgecolor"):
            button, color = getattr(self, name), getattr(self._layer, name)
            if name in self._mixed:
                color = ""
            button.setText("vários" if name in self._mixed else color or "automática")
            button.setIconSize(samples.SIZE)
            button.setIcon(samples.colour(color) if color.startswith("#") else QIcon())

    def _pick_color(self, name: str) -> None:
        current = getattr(self._layer, name) or "#1f77b4"
        color = QColorDialog.getColor(QColor(current), self)
        if color.isValid():
            self._set(name, color.name())
            self._show_colors()


def _family(kind: str) -> tuple[str, ...]:
    """Kinds a layer can turn into."""
    families = (DATA_KINDS, REFERENCE_KINDS, ANNOTATION_KINDS, ZOOM_KINDS)
    return next(family for family in families if kind in family)


def _fields(kind: str) -> set[str]:
    """Rows that apply to one layer of this kind."""
    names = {*FIELDS_BY_KIND[kind], "kind", "axis", "color"}
    if kind not in ZOOM_KINDS:
        names |= {"label", "alpha", "zorder", "in_legend"}
    if kind in DATA_KINDS:
        names |= set(DATA_FIELDS)
    if kind in ANNOTATION_KINDS:
        names |= set(DATA_FIELDS) - {"x", "y"}
    return names
