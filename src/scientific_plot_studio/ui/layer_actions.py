"""Layers of the selected panel: add, edit, reorder, style."""

import copy
import uuid

from matplotlib.colors import TABLEAU_COLORS
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QVBoxLayout,
)

from ..models import (
    ANNOTATION_KINDS,
    DATA_KINDS,
    REFERENCE_KINDS,
    FilterSpec,
    LayerSpec,
    StatSpec,
)
from .fields import KINDS, filter_text
from .stat_dialog import StatDialog
from .table_model import type_name

ID = Qt.ItemDataRole.UserRole
MAX_SPLIT = 32  # layers created at once by "separar por"
STYLE_FIELDS = (
    "color",
    "linewidth",
    "linestyle",
    "marker",
    "markersize",
    "alpha",
    "hatch",
    "edgecolor",
    "fill",
    "zorder",
)


class LayerActions:
    def add_layers(self, axis: str = "left", columns: list[str] | None = None) -> None:
        kind = self.kind_combo.currentData()
        if kind in REFERENCE_KINDS:
            self._append([_new_reference(kind)])
            return
        if kind in ANNOTATION_KINDS:
            self._append([_new_annotation(self.source_combo.currentData() or "")])
            return
        source_id = self.source_combo.currentData()
        x = self.x_combo.currentData()
        chosen = columns or [item.data(ID) for item in self.columns.selectedItems()]
        if source_id is None or x is None or not chosen:
            self.statusBar().showMessage("Escolha o eixo X e ao menos uma coluna Y.")
            return
        table = self.tables[source_id]
        invalid = [c for c in chosen if type_name(table[c]) != "número"]
        if invalid:
            QMessageBox.warning(
                self,
                "Camada",
                f"Y precisa ser numérico. Colunas não numéricas: {', '.join(invalid)}.",
            )
            return
        panel = self.panel
        palette = list(TABLEAU_COLORS.values())
        split = self.split_combo.currentData()
        values: list = [None]
        if split:
            values = list(table[split].dropna().unique())
            if not 0 < len(values) * len(chosen) <= MAX_SPLIT:
                QMessageBox.warning(
                    self,
                    "Camada",
                    f"'{split}' geraria {len(values) * len(chosen)} camadas "
                    f"(o máximo de uma vez é {MAX_SPLIT}).",
                )
                return
        layers = []
        for column in sorted(chosen, key=list(table.columns).index):
            for value in values:
                label, filters = column, []
                if value is not None:
                    text = filter_text(value)
                    label = text if isinstance(value, str) else f"{split} {text}"
                    label = label if len(chosen) == 1 else f"{label} — {column}"
                    filters = [FilterSpec(split, "==", text)]
                layers.append(
                    LayerSpec(
                        id=uuid.uuid4().hex[:8],
                        kind=kind,
                        source=source_id,
                        x=x,
                        y=column,
                        label=label,
                        color=palette[(len(panel.layers) + len(layers)) % len(palette)],
                        marker="o" if kind == "scatter" else "",
                        alpha=0.3 if kind == "area" else 1.0,
                        axis=axis,
                        filters=filters,
                    )
                )
        if not panel.x_axis.label:
            panel.x_axis.label = x
            self.panel_inspector.set_panel(panel)
        self._append(layers)

    def _append(self, new: list[LayerSpec]) -> None:
        layers = self.panel.layers
        layers.extend(new)
        self._fill_layers(len(layers) - 1)
        self.mark_changed(commit=True)

    def remove_layer(self) -> None:
        row = self.layer_list.currentRow()
        if row < 0:
            return
        del self.panel.layers[row]
        self._fill_layers(min(row, len(self.panel.layers) - 1))
        self.mark_changed(commit=True)

    def duplicate_layer(self) -> None:
        row = self.layer_list.currentRow()
        if row < 0:
            return
        layers = self.panel.layers
        clone = copy.deepcopy(layers[row])
        clone.id = uuid.uuid4().hex[:8]
        layers.insert(row + 1, clone)
        self._fill_layers(row + 1)
        self.mark_changed(commit=True)

    def move_layer(self, step: int) -> None:
        """The list order is the legend order and the stacking order."""
        row = self.layer_list.currentRow()
        layers = self.panel.layers
        if row < 0 or not 0 <= row + step < len(layers):
            return
        layers[row], layers[row + step] = layers[row + step], layers[row]
        self._fill_layers(row + step)
        self.mark_changed(commit=True)

    def _layer_text(self, layer: LayerSpec) -> str:
        if layer.kind in ANNOTATION_KINDS:
            name = layer.label or (layer.text.splitlines() or ["estatísticas"])[0][:40]
        else:
            name = layer.label or layer.y or f"{layer.value:g}"  # references have no column
        return f"{KINDS[layer.kind]}: {name}"

    def _fill_layers(self, current: int) -> None:
        self.layer_list.blockSignals(True)
        self.layer_list.clear()
        for layer in self.panel.layers:
            item = QListWidgetItem(self._layer_text(layer))
            item.setData(ID, layer.id)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if layer.visible else Qt.CheckState.Unchecked)
            self.layer_list.addItem(item)
        self.layer_list.setCurrentRow(current)
        self.layer_list.blockSignals(False)
        self._select_layer(current)

    def _select_layer(self, row: int) -> None:
        layers = self.panel.layers
        layer = layers[row] if 0 <= row < len(layers) else None
        self.layer_inspector.set_layer(layer, self.tables, self._source_names())
        for button in self._layer_buttons:
            button.setEnabled(layer is not None)
        highlighted = self.preview.highlighted
        if highlighted and (layer is None or highlighted != f"{self.panel.id}/{layer.id}"):
            self.preview.highlight(None)
        self._show_legend()

    def _show_legend(self) -> None:
        self.legend_inspector.set_panel(self.panel, bool(self.project.figure.global_legend))

    def _legend_item_edited(self, layer_id: str) -> None:
        for row, layer in enumerate(self.panel.layers):
            if layer.id != layer_id:
                continue
            self.layer_list.blockSignals(True)
            self.layer_list.item(row).setText(self._layer_text(layer))
            self.layer_list.blockSignals(False)
            if row == self.layer_list.currentRow():
                self.layer_inspector.set_layer(layer, self.tables, self._source_names())
        self.mark_changed()

    def copy_filters(self, target_ids: list[str]) -> None:
        """Replace the filters of other layers of the panel with those of the selected one."""
        row = self.layer_list.currentRow()
        if row < 0:
            return
        filters = self.panel.layers[row].filters
        skipped = []
        for layer in self.panel.layers:
            if layer.id not in target_ids:
                continue
            table = self.tables.get(layer.source)
            if table is None or any(rule.column not in table.columns for rule in filters):
                skipped.append(self._layer_text(layer))
                continue
            layer.filters = copy.deepcopy(filters)
        if skipped:
            QMessageBox.warning(self, "Filtros", "Sem as colunas do filtro:\n" + "\n".join(skipped))
        self.mark_changed(commit=True)

    def choose_filter_targets(self) -> None:
        row = self.layer_list.currentRow()
        others = [
            layer
            for index, layer in enumerate(self.panel.layers)
            if index != row and (layer.kind in DATA_KINDS or layer.stats)
        ]
        if not others:
            QMessageBox.warning(self, "Filtros", "Não há outra camada de dados neste painel.")
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("Copiar filtros")
        layout = QVBoxLayout(dialog)
        layout.addWidget(QLabel("Os filtros destas camadas serão substituídos:"))
        choices = QListWidget()
        for layer in others:
            item = QListWidgetItem(self._layer_text(layer))
            item.setData(ID, layer.id)
            item.setCheckState(Qt.CheckState.Unchecked)
            choices.addItem(item)
        layout.addWidget(choices)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            items = [choices.item(i) for i in range(choices.count())]
            self.copy_filters(
                [i.data(ID) for i in items if i.checkState() == Qt.CheckState.Checked]
            )

    def _toggle_layer(self, item: QListWidgetItem) -> None:
        row = self.layer_list.row(item)
        if row >= len(self.panel.layers):
            return
        layer = self.panel.layers[row]
        visible = item.checkState() == Qt.CheckState.Checked
        if visible != layer.visible:
            layer.visible = visible
            self.mark_changed(commit=True)

    def _layer_edited(self) -> None:
        row = self.layer_list.currentRow()
        layer = self.panel.layers[row]
        self.layer_list.blockSignals(True)
        self.layer_list.item(row).setText(self._layer_text(layer))
        self.layer_list.blockSignals(False)
        self._show_legend()
        self.mark_changed()

    def apply_list_order(self) -> None:
        """After a drag and drop in the list, make the model follow it."""
        order = [self.layer_list.item(i).data(ID) for i in range(self.layer_list.count())]
        by_id = {layer.id: layer for layer in self.panel.layers}
        if sorted(order) != sorted(by_id):
            return
        self.panel.layers[:] = [by_id[layer_id] for layer_id in order]
        self._fill_layers(self.layer_list.currentRow())
        self.mark_changed(commit=True)

    def drop_columns(self, target: str, names: list[str]) -> None:
        if not names:
            return
        if target == "x":
            self.x_combo.setCurrentIndex(self.x_combo.findData(names[0]))
        else:
            if self.kind_combo.currentData() in (*REFERENCE_KINDS, *ANNOTATION_KINDS):
                self.kind_combo.setCurrentIndex(self.kind_combo.findData("line"))
            self.add_layers(axis=target, columns=names)

    def copy_style(self) -> None:
        row = self.layer_list.currentRow()
        if row >= 0:
            layer = self.panel.layers[row]
            self._style = {name: getattr(layer, name) for name in STYLE_FIELDS}

    def paste_style(self) -> None:
        row = self.layer_list.currentRow()
        if row < 0 or not self._style:
            return
        for name, value in self._style.items():
            setattr(self.panel.layers[row], name, value)
        self._select_layer(row)
        self.mark_changed(commit=True)

    def choose_statistic(self) -> None:
        row = self.layer_list.currentRow()
        table = self.tables.get(self.panel.layers[row].source) if row >= 0 else None
        if table is None:
            QMessageBox.warning(self, "Estatística", "Escolha a fonte de dados da anotação.")
            return
        dialog = StatDialog(table, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.add_statistic(dialog.stat())

    def add_statistic(self, stat: StatSpec) -> None:
        row = self.layer_list.currentRow()
        if row < 0:
            return
        self.panel.layers[row].stats.append(stat)
        self.layer_inspector.refresh_stats()
        self.mark_changed(commit=True)


def _new_reference(kind: str) -> LayerSpec:
    if kind == "rect":
        return LayerSpec(
            id=uuid.uuid4().hex[:8],
            kind=kind,
            value=0.0,
            value2=1.0,
            y_start=0.0,
            y_end=1.0,
            color="#2c3e50",
            fill=False,
        )
    band = kind in ("hspan", "vspan")
    return LayerSpec(
        id=uuid.uuid4().hex[:8],
        kind=kind,
        value=0.0,
        value2=1.0 if band else None,
        color="#c0392b",
        linestyle="-" if band else "--",
        alpha=0.2 if band else 1.0,
    )


def _new_annotation(source: str) -> LayerSpec:
    return LayerSpec(
        id=uuid.uuid4().hex[:8],
        kind="text",
        source=source,
        text="Texto",
        value=0.02,
        value2=0.98,
        color="#000000",
    )
