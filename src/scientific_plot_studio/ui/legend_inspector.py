"""Legend of the selected panel: which items appear, their names and where the box goes."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QSpinBox,
    QWidget,
)

from ..models import DATA_KINDS, REFERENCE_KINDS, LayerSpec, PanelSpec
from .fields import spin
from .widgets import combo, property_form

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
UNNAMED = "(sem nome)"
ID = Qt.ItemDataRole.UserRole


class LegendInspector(QWidget):
    changed = Signal()  # panel settings
    item_changed = Signal(str)  # id of the layer whose name or presence changed

    def __init__(self):
        super().__init__()
        self._panel: PanelSpec | None = None
        form = self._form = property_form(self)
        self.show_legend = QCheckBox("mostrar")
        self.location = combo(LEGEND_LOCATIONS)
        self.columns = QSpinBox(minimum=1, maximum=12)
        self.size = spin(0, 40, 1, 1)
        self.size.setSpecialValueText("automático")
        self.items = QListWidget()
        self.items.setMinimumHeight(180)
        self.items.setToolTip("Marque o que aparece. Duplo clique (ou F2) muda o nome.")
        self.note = QLabel(wordWrap=True)
        for title, widget in (
            ("&Legenda", self.show_legend),
            ("Posição", self.location),
            ("Colunas", self.columns),
            ("Tamanho (pt)", self.size),
        ):
            form.addRow(title, widget)
        form.addRow(QLabel("Itens (duplo clique renomeia):"))
        form.addRow(self.items)
        form.addRow(self.note)

        self.show_legend.toggled.connect(lambda v: self._set("legend", v))
        self.location.currentIndexChanged.connect(
            lambda _: self._set("legend_location", self.location.currentData())
        )
        self.columns.valueChanged.connect(lambda v: self._set("legend_columns", v))
        self.size.valueChanged.connect(lambda v: self._set("legend_size", v if v >= 4 else None))
        self.items.itemChanged.connect(self._edit_item)

    def set_panel(self, panel: PanelSpec, global_legend: bool) -> None:
        self._panel = None  # nothing is written while the widgets are being filled
        self.show_legend.setChecked(panel.legend)
        self.location.setCurrentIndex(self.location.findData(panel.legend_location))
        self.columns.setValue(panel.legend_columns)
        self.size.setValue(panel.legend_size or 0)
        row = self.items.currentRow()
        self.items.blockSignals(True)
        self.items.clear()
        for layer in panel.layers:
            if layer.kind in DATA_KINDS + REFERENCE_KINDS:
                self.items.addItem(_item(layer))
        self.items.setCurrentRow(row)
        self.items.blockSignals(False)
        self.note.setText(
            "A legenda única da figura está ativa: posição e colunas ficam na aba Figura."
            if global_legend
            else "A ordem é a da lista de camadas."
        )
        self._panel = panel
        self._global = global_legend
        self._show_relevant()

    def _show_relevant(self) -> None:
        own = self._panel.legend and not self._global  # otherwise nothing here places a box
        for widget in (self.location, self.columns, self.size):
            self._form.setRowVisible(widget, own)

    def _set(self, name: str, value) -> None:
        if self._panel is not None:
            setattr(self._panel, name, value)
            self._show_relevant()
            self.changed.emit()

    def _edit_item(self, item: QListWidgetItem) -> None:
        if self._panel is None:
            return
        layer = next((x for x in self._panel.layers if x.id == item.data(ID)), None)
        if layer is None:
            return
        layer.in_legend = item.checkState() == Qt.CheckState.Checked
        text = item.text().strip()
        if text != _name(layer):
            layer.label = "" if text == UNNAMED else text
        self.item_changed.emit(layer.id)


def _name(layer: LayerSpec) -> str:
    fallback = layer.y if layer.kind in DATA_KINDS else ""
    return layer.label or fallback or UNNAMED


def _item(layer: LayerSpec) -> QListWidgetItem:
    item = QListWidgetItem(_name(layer))
    item.setData(ID, layer.id)
    item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEditable)
    item.setCheckState(Qt.CheckState.Checked if layer.in_legend else Qt.CheckState.Unchecked)
    if layer.color:
        swatch = QPixmap(12, 12)
        swatch.fill(QColor(layer.color))
        item.setIcon(QIcon(swatch))
    return item
