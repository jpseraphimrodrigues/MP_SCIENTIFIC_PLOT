"""Layers of the selected panel: add, edit, reorder, style."""

import copy
import math
import uuid

import pandas as pd
from matplotlib.colors import TABLEAU_COLORS
from PySide6.QtCore import QItemSelectionModel, Qt
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QVBoxLayout,
)

from ..models import (
    ANNOTATION_KINDS,
    DATA_KINDS,
    REFERENCE_KINDS,
    ZOOM_KINDS,
    FilterSpec,
    LayerSpec,
    StatSpec,
)
from .fields import KINDS, date_text, filter_text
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
        if kind in ZOOM_KINDS:
            self.add_zoom_box()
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

    def add_zoom_box(self) -> None:
        """Box with the region on screen; without a previous zoom, the middle of the X axis."""
        panel = self.panel
        data = [layer for layer in panel.layers if layer.visible and layer.kind in DATA_KINDS]
        if not any(ax.get_gid() == panel.id for ax in self.preview.home):
            self.refresh()
        axes = [ax for ax in self.preview.figure.axes if ax.get_gid() == panel.id]
        if not data or not axes:
            self.statusBar().showMessage("Adicione dados ao painel antes da caixa de zoom.")
            return
        side = "left" if any(layer.axis == "left" for layer in data) else "right"
        ax = axes[-1] if side == "right" else axes[0]
        x_limits, y_limits = ax.get_xlim(), ax.get_ylim()
        home = self.preview.home.get(ax)
        if home is None or (x_limits, y_limits) == home:  # not zoomed
            low, high = sorted(x_limits)
            x_limits = (low + (high - low) / 3, high - (high - low) / 3)
        (value, value2), (y_start, y_end) = _rounded(x_limits), _rounded(y_limits)
        first = next(layer for layer in data if layer.axis == side)
        table = self.tables.get(first.source)
        dated = table is not None and first.x in table.columns
        dated = dated and pd.api.types.is_datetime64_any_dtype(table[first.x])
        layer = LayerSpec(
            id=uuid.uuid4().hex[:8],
            kind="zoom",
            value=value,
            value2=value2,
            y_start=y_start,
            y_end=y_end,
            axis=side,
            color="#555555",
            date_values=bool(dated),
            box=_free_corner(axes),
        )
        # leave the magnifier / pan tool, otherwise the new box cannot be dragged
        if self.navigation.mode:
            (self.navigation.zoom if "zoom" in self.navigation.mode else self.navigation.pan)()
        self._append([layer])

    def ask_point_action(self, name: str) -> bool:
        menu = QMenu(self)
        action = menu.addAction(f"Anotar este ponto ({name})")
        return menu.exec(QCursor.pos()) is action

    def annotate_point(self, layer: LayerSpec, row: int, point, fraction) -> None:
        """Text box with the values of one row and an arrow to where it is drawn."""
        record = self.tables[layer.source]
        unit = self._units().get(layer.source, {}).get(layer.y, "")
        y = f"{record[layer.y].iloc[row]:.5g} {unit}".rstrip()
        x = record[layer.x].iloc[row]
        if hasattr(x, "strftime"):
            x = x.strftime("%Y-%m-%d %H:%M")
        elif not isinstance(x, str):
            x = f"{x:.10g}"
        name = layer.label or layer.y
        lines = [name, f"{layer.x}: {x}"] if name != layer.y else [f"{layer.x}: {x}"]
        # the box goes from the point towards the middle of the panel
        position = [
            round(min(max(f + (step if f < 0.5 else -step), 0.02), 0.98), 3)
            for f, step in zip(fraction, (0.1, 0.18), strict=True)
        ]
        note = _new_annotation(layer.source)
        note.text = "\n".join([*lines, f"{layer.y}: {y}"])
        note.value, note.value2 = position
        note.arrow_x, note.arrow_y = point
        note.axis = layer.axis
        self._append([note])
        self.inspectors.setCurrentIndex(0)  # without reopening a collapsed panel

    def selected_rows(self) -> list[int]:
        """Selected layers, the one shown in the inspector first."""
        rows = sorted(self.layer_list.row(item) for item in self.layer_list.selectedItems())
        current = self.layer_list.currentRow()
        if current in rows or (not rows and current >= 0):
            rows = [current, *(row for row in rows if row != current)]
        return [row for row in rows if row < len(self.panel.layers)]

    def _current_row(self) -> int:
        return next(iter(self.selected_rows()), -1)

    def remove_layer(self) -> None:
        rows = self.selected_rows()
        if not rows:
            return
        for row in sorted(rows, reverse=True):
            del self.panel.layers[row]
        self._fill_layers(min(min(rows), len(self.panel.layers) - 1))
        self.mark_changed(commit=True)

    def duplicate_layer(self) -> None:
        rows = sorted(self.selected_rows())
        if not rows:
            return
        layers = self.panel.layers
        for offset, row in enumerate(rows):
            clone = copy.deepcopy(layers[row + offset])
            clone.id = uuid.uuid4().hex[:8]
            layers.insert(row + offset + 1, clone)
        clones = [row + offset + 1 for offset, row in enumerate(rows)]
        self._fill_layers(clones[0], clones)
        self.mark_changed(commit=True)

    def move_layer(self, step: int) -> None:
        """The list order is the legend order and the stacking order."""
        rows = self.selected_rows()
        layers = self.panel.layers
        if len(rows) != 1 or not 0 <= rows[0] + step < len(layers):
            return
        row = rows[0]
        layers[row], layers[row + step] = layers[row + step], layers[row]
        self._fill_layers(row + step)
        self.mark_changed(commit=True)

    def _layer_text(self, layer: LayerSpec) -> str:
        if layer.kind in ZOOM_KINDS:
            show = date_text if layer.date_values else "{:g}".format
            name = layer.label or f"{show(layer.value)} a {show(layer.value2)}"
        elif layer.kind in ANNOTATION_KINDS:
            name = layer.label or (layer.text.splitlines() or ["estatísticas"])[0][:40]
        else:
            name = layer.label or layer.y or f"{layer.value:g}"  # references have no column
        return f"{KINDS[layer.kind]}: {name}"

    def _fill_layers(self, current: int, selected: list[int] | None = None) -> None:
        self.layer_list.blockSignals(True)
        self.layer_list.clear()
        for layer in self.panel.layers:
            item = QListWidgetItem(self._layer_text(layer))
            item.setData(ID, layer.id)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if layer.visible else Qt.CheckState.Unchecked)
            self.layer_list.addItem(item)
        self.layer_list.setCurrentRow(current, QItemSelectionModel.SelectionFlag.ClearAndSelect)
        for row in selected or []:
            self.layer_list.item(row).setSelected(True)
        self.layer_list.blockSignals(False)
        self._select_layer()

    def _select_layer(self, *_) -> None:
        rows = self.selected_rows()
        self._fill_inspector(rows)
        for button in self._layer_buttons:
            button.setEnabled(bool(rows))
        for button in self._layer_buttons[2:]:  # moving works on one layer at a time
            button.setEnabled(len(rows) == 1)
        gids = tuple(f"{self.panel.id}/{self.panel.layers[row].id}" for row in sorted(rows))
        if len(gids) > 1:
            self.preview.highlight(*gids)
        elif self.preview.highlighted and self.preview.highlighted != gids:
            self.preview.highlight()
        self._show_legend()

    def _fill_inspector(self, rows: list[int]) -> None:
        layers = [self.panel.layers[row] for row in rows]
        first = layers[0] if layers else None
        self.layer_inspector.set_layer(first, self.tables, self._source_names(), layers[1:])

    def highlight_selection(self) -> None:
        gids = (f"{self.panel.id}/{self.panel.layers[r].id}" for r in sorted(self.selected_rows()))
        self.preview.highlight(*gids)

    def _show_legend(self) -> None:
        self.legend_inspector.set_panel(self.panel, bool(self.project.figure.global_legend))

    def _legend_item_edited(self, layer_id: str) -> None:
        for row, layer in enumerate(self.panel.layers):
            if layer.id != layer_id:
                continue
            self.layer_list.blockSignals(True)
            self.layer_list.item(row).setText(self._layer_text(layer))
            self.layer_list.blockSignals(False)
            if row in self.selected_rows():
                self._fill_inspector(self.selected_rows())
        self.mark_changed()

    def copy_filters(self, target_ids: list[str]) -> None:
        """Replace the filters of other layers of the panel with those of the selected one."""
        row = self._current_row()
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
        row = self._current_row()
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
        visible = item.checkState() == Qt.CheckState.Checked
        if visible == self.panel.layers[row].visible:
            return
        rows = self.selected_rows()
        self.layer_list.blockSignals(True)
        for target in rows if row in rows else [row]:  # a checkbox of the selection acts on all
            self.panel.layers[target].visible = visible
            self.layer_list.item(target).setCheckState(item.checkState())
        self.layer_list.blockSignals(False)
        self.mark_changed(commit=True)

    def _layer_edited(self) -> None:
        self.layer_list.blockSignals(True)
        for row in self.selected_rows():
            self.layer_list.item(row).setText(self._layer_text(self.panel.layers[row]))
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
            if self.kind_combo.currentData() not in DATA_KINDS:
                self.kind_combo.setCurrentIndex(self.kind_combo.findData("line"))
            self.add_layers(axis=target, columns=names)

    def copy_style(self) -> None:
        row = self._current_row()
        if row >= 0:
            layer = self.panel.layers[row]
            self._style = {name: getattr(layer, name) for name in STYLE_FIELDS}

    def paste_style(self) -> None:
        rows = self.selected_rows()
        if not rows or not self._style:
            return
        for row in rows:
            for name, value in self._style.items():
                setattr(self.panel.layers[row], name, value)
        self._fill_inspector(rows)
        self.mark_changed(commit=True)

    def choose_statistic(self) -> None:
        row = self._current_row()
        table = self.tables.get(self.panel.layers[row].source) if row >= 0 else None
        if table is None:
            QMessageBox.warning(self, "Estatística", "Escolha a fonte de dados da anotação.")
            return
        dialog = StatDialog(table, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.add_statistic(dialog.stat())

    def add_statistic(self, stat: StatSpec) -> None:
        row = self._current_row()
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


def _free_corner(axes) -> list[float]:
    """Corner of the panel with the least data under it, keeping away from the legend."""
    host = axes[-1]
    to_fraction = host.transAxes.inverted()
    points = [
        to_fraction.transform(ax.transData.transform(line.get_xydata()))
        for ax in axes
        for line in ax.lines
        if line.get_transform() == ax.transData  # not the reference lines
    ]
    legends = [ax.get_legend() for ax in axes if ax.get_legend() is not None]
    taken = [to_fraction.transform(x.get_window_extent().get_points()) for x in legends]
    width = height = 0.38

    def cost(corner) -> float:
        x, y = corner
        inside = sum(
            int(
                (
                    (p[:, 0] >= x)
                    & (p[:, 0] <= x + width)
                    & (p[:, 1] >= y)
                    & (p[:, 1] <= y + height)
                ).sum()
            )
            for p in points
        )
        covered = any(
            x < x1 and x + width > x0 and y < y1 and y + height > y0 for (x0, y0), (x1, y1) in taken
        )
        return inside + (1e12 if covered else 0)

    # the margins leave room for the tick labels of the box
    x, y = min(((x, y) for y in (0.58, 0.1) for x in (0.58, 0.1)), key=cost)
    return [x, y, width, height]


def _rounded(limits) -> tuple[float, float]:
    """Ascending, keeping about four significant digits of the span."""
    low, high = sorted(float(v) for v in limits)
    decimals = max(3 - math.floor(math.log10(high - low)), 0)
    return round(low, decimals), round(high, decimals)
