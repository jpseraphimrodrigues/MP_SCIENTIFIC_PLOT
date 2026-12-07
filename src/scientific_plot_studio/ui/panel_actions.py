"""Panels of the grid: select, reorder, copy, remap and replicate."""

import copy
import math
import uuid

import pandas as pd
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QInputDialog, QListWidgetItem, QMessageBox

from ..models import DATA_KINDS, FigureSpec, FilterSpec, PanelSpec, Project, SpecError, set_grid
from ..persistence import Template, apply_template, make_template
from .template_dialog import TemplateDialog

ID = Qt.ItemDataRole.UserRole
MAX_REPLICAS = 64


class PanelActions:
    @property
    def panel(self) -> PanelSpec:
        return self.project.figure.panels[self.panel_index]

    def _fill_panels(self) -> None:
        panels = self.project.figure.panels
        self.panel_index = min(max(self.panel_index, 0), len(panels) - 1)
        self.panel_list.blockSignals(True)
        self.panel_list.clear()
        for number, panel in enumerate(panels, start=1):
            title = f" — {panel.title}" if panel.title else ""
            item = QListWidgetItem(f"{number}{title}")
            item.setData(ID, panel.id)
            self.panel_list.addItem(item)
        self.panel_list.setCurrentRow(self.panel_index)
        self.panel_list.blockSignals(False)

    def select_panel(self, index: int) -> None:
        if not 0 <= index < len(self.project.figure.panels):
            return
        self.panel_index = index
        self.panel_list.blockSignals(True)
        self.panel_list.setCurrentRow(index)
        self.panel_list.blockSignals(False)
        self.show_panel_values()
        self._fill_layers(0 if self.panel.layers else -1)

    def show_panel_values(self) -> None:
        self.panel_inspector.set_panel(self.panel)

    def select_by_id(self, panel_id: str, layer_id: str | None = None) -> None:
        ids = [panel.id for panel in self.project.figure.panels]
        if panel_id not in ids:
            return
        if ids.index(panel_id) != self.panel_index:
            self.select_panel(ids.index(panel_id))
        if layer_id is None:
            return
        for row, layer in enumerate(self.panel.layers):
            if layer.id == layer_id:
                self.layer_list.setCurrentRow(row)
                self.inspectors.setCurrentIndex(0)

    def move_panel(self, step: int) -> None:
        panels = self.project.figure.panels
        other = self.panel_index + step
        if not 0 <= other < len(panels):
            return
        panels[self.panel_index], panels[other] = panels[other], panels[self.panel_index]
        self.panel_index = other
        self._panels_changed()

    def apply_panel_order(self) -> None:
        order = [self.panel_list.item(i).data(ID) for i in range(self.panel_list.count())]
        by_id = {panel.id: panel for panel in self.project.figure.panels}
        if sorted(order) != sorted(by_id):
            return
        self.project.figure.panels[:] = [by_id[panel_id] for panel_id in order]
        self.panel_index = max(self.panel_list.currentRow(), 0)
        self._panels_changed()

    def _panels_changed(self) -> None:
        self._fill_panels()
        self.select_panel(self.panel_index)
        self.mark_changed(commit=True)

    def clear_panel(self) -> None:
        self.panel.layers.clear()
        self._panels_changed()

    def copy_panel(self, target: int) -> None:
        panels = self.project.figure.panels
        if target == self.panel_index or not 0 <= target < len(panels):
            return
        if panels[target].layers:
            answer = QMessageBox.question(
                self, "Copiar painel", f"Substituir o conteúdo do painel {target + 1}?"
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
        panels[target] = _clone(self.panel, panels[target].id)
        self._panels_changed()

    def choose_copy_target(self) -> None:
        count = len(self.project.figure.panels)
        if count < 2:
            QMessageBox.warning(self, "Copiar painel", "Aumente a grade na aba Figura.")
            return
        number, accepted = QInputDialog.getInt(
            self, "Copiar painel", "Copiar para o painel número:", 1, 1, count
        )
        if accepted:
            self.copy_panel(number - 1)

    def panel_template(self) -> Template:
        """The current panel seen as a reusable template, to remap its columns."""
        single = FigureSpec(panels=[copy.deepcopy(self.panel)])
        return make_template(
            Project(
                sources=self.project.sources,
                transforms=self.project.transforms,
                figure=single,
            )
        )

    def choose_remap(self) -> None:
        try:
            template = self.panel_template()
        except SpecError as error:
            QMessageBox.warning(self, "Remapear", str(error))
            return
        if not template.aliases:
            QMessageBox.warning(self, "Remapear", "O painel não usa colunas de dados.")
            return
        dialog = TemplateDialog(template, self.project.sources, self.tables, self)
        dialog.setWindowTitle("Remapear colunas do painel")
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.apply_to_panel(template, *dialog.mapping())

    def apply_to_panel(
        self, template: Template, sources: dict[str, str], columns: dict[str, dict[str, str]]
    ) -> None:
        try:
            figure = apply_template(template, sources, columns)
        except SpecError as error:
            QMessageBox.warning(self, "Remapear", str(error))
            return
        self.panel.layers = figure.panels[0].layers
        self.add_template_transforms(template, sources, columns)
        self._fill_sources(self.source_combo.currentData())
        self._panels_changed()

    def choose_replication(self) -> None:
        source = next((layer.source for layer in self.panel.layers if layer.kind in DATA_KINDS), "")
        table = self.tables.get(source)
        if table is None:
            QMessageBox.warning(self, "Replicar", "Adicione antes uma camada de dados ao painel.")
            return
        column, accepted = QInputDialog.getItem(
            self,
            "Replicar painel",
            "Criar um painel para cada valor da coluna:",
            list(table.columns),
            0,
            False,
        )
        if accepted:
            self.replicate_panel(column)

    def replicate_panel(self, column: str) -> None:
        """Copy the current panel once per value of a column, filtering each copy."""
        base = self.panel
        sources = {layer.source for layer in base.layers if layer.kind in DATA_KINDS}
        figure = self.project.figure
        try:
            if len(sources) != 1:
                raise SpecError("O painel precisa usar exatamente uma fonte de dados.")
            if any(panel.layers for panel in figure.panels if panel is not base):
                raise SpecError("Esvazie os outros painéis antes de replicar.")
            source = sources.pop()
            values = self.tables[source][column].dropna().unique()
            if not 0 < len(values) <= MAX_REPLICAS:
                raise SpecError(f"A coluna precisa ter de 1 a {MAX_REPLICAS} valores distintos.")
            replicas = []
            for value in values:
                text = _filter_value(value)
                panel = _clone(base, f"r{len(replicas) + 1}")
                panel.title = f"{column} {text}"
                for layer in panel.layers:
                    if layer.source == source:
                        layer.filters.append(FilterSpec(column, "==", text))
                replicas.append(panel)
            cols = math.ceil(math.sqrt(len(replicas)))
            rows = math.ceil(len(replicas) / cols)
            figure.panels = replicas
            figure.rows, figure.cols = len(replicas), 1
            set_grid(figure, rows, cols)
        except (SpecError, KeyError) as error:
            QMessageBox.warning(self, "Replicar painel", str(error))
            return
        self.panel_index = 0
        self.figure_inspector.set_figure(figure)
        self._panels_changed()


def _clone(panel: PanelSpec, panel_id: str) -> PanelSpec:
    result = copy.deepcopy(panel)
    result.id = panel_id
    for layer in result.layers:
        layer.id = uuid.uuid4().hex[:8]
    return result


def _filter_value(value) -> str:
    if isinstance(value, pd.Timestamp):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(value, str):
        return value
    return f"{float(value):.15g}"
