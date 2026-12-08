"""Calculations: create, edit, copy, remove, and keep the derived tables up to date."""

import uuid

from matplotlib.colors import TABLEAU_COLORS
from PySide6.QtWidgets import QInputDialog, QMessageBox

from ..data import evaluate
from ..models import LayerSpec, TransformSpec
from ..persistence.template import layer_columns
from .calc_catalog import OPERATIONS, describe
from .calc_dialog import CalcDialog


class TransformActions:
    def derive(self) -> None:
        """self.tables = loaded sources + calculations. Call after either of them changes."""
        units = {source.id: source.units for source in self.project.sources}
        self.tables, self._table_units, self._transform_messages = evaluate(
            self.project.transforms, self.raw, units
        )

    def choose_transform(self) -> None:
        if not self.tables:
            QMessageBox.warning(self, "Calcular", "Abra um CSV primeiro.")
            return
        dialog = CalcDialog(
            self.tables,
            self._units(),
            self._source_names(),
            self,
            self.source_combo.currentData(),
        )
        if dialog.exec():
            self.save_calc(dialog.spec(), dialog.draw_requested)

    def edit_calc(self, transform_id: str) -> None:
        spec = self._calc(transform_id)
        used = self._users_of(spec)
        tables, units = self.tables, self._units()
        if not used:  # changed in place: it must not see its own result
            others = [t for t in self.project.transforms if t is not spec]
            declared = {source.id: source.units for source in self.project.sources}
            tables, units, _ = evaluate(others, self.raw, declared)
        if any(table not in tables for table in spec.reads()):
            QMessageBox.warning(
                self, "Editar cálculo", "Falta uma das fontes deste cálculo; veja os avisos."
            )
            return
        dialog = CalcDialog(tables, units, self._source_names(), self, editing=spec, used_by=used)
        if dialog.exec():
            self.save_calc(dialog.spec(), dialog.draw_requested)

    def save_calc(self, spec: TransformSpec, draw: bool = False) -> None:
        """Add a calculation, or replace the unused one with the same id. One undo step."""
        transforms = self.project.transforms
        index = next((i for i, t in enumerate(transforms) if t.id == spec.id), None)
        if index is None:
            transforms.append(spec)
        elif self._users_of(transforms[index]):  # never change what is in use
            QMessageBox.warning(self, "Cálculo", "Este cálculo está em uso e não pode mudar.")
            return
        else:
            transforms[index] = spec
        self.derive()
        self._fill_sources(spec.table)
        if draw and spec.table in self.tables:
            self._draw_band(spec)
        else:
            self._select_layer(self.layer_list.currentRow())
        self.mark_changed(commit=True)

    add_transform = save_calc

    def _draw_band(self, spec: TransformSpec) -> None:
        panel = self.panel
        key = self.tables[spec.table].columns[0]
        palette = list(TABLEAU_COLORS.values())
        panel.layers.append(
            LayerSpec(
                id=uuid.uuid4().hex[:8],
                kind="area",
                source=spec.table,
                x=key,
                y="maior",
                y2="menor",
                label=spec.output,
                color=palette[len(panel.layers) % len(palette)],
                alpha=0.3,
            )
        )
        if not panel.x_axis.label:
            panel.x_axis.label = key
            self.panel_inspector.set_panel(panel)
        self._fill_layers(len(panel.layers) - 1)

    def remove_transform(self, transform_id: str) -> bool:
        spec = self._calc(transform_id)
        used = self._users_of(spec)
        if used:
            QMessageBox.warning(
                self, "Remover cálculo", "Remova antes o que o utiliza:\n" + "\n".join(used)
            )
            return False
        self.project.transforms.remove(spec)
        self.derive()
        self._fill_sources(self.source_combo.currentData())
        self._select_layer(self.layer_list.currentRow())
        self.mark_changed(commit=True)
        return True

    def choose_transform_removal(self) -> None:
        if not self.project.transforms:
            QMessageBox.warning(self, "Cálculo", "O projeto não tem cálculos.")
            return
        names = self._source_names()
        entries = [
            f"{number}. {t.output} — {OPERATIONS[t.op][0]}: {describe(t, names)}"
            for number, t in enumerate(self.project.transforms, start=1)
        ]
        chosen, accepted = QInputDialog.getItem(
            self, "Remover cálculo", "Cálculo:", entries, 0, False
        )
        if accepted:
            self.remove_transform(self.project.transforms[entries.index(chosen)].id)

    def _calc(self, transform_id: str) -> TransformSpec:
        return next(t for t in self.project.transforms if t.id == transform_id)

    def _users_of(self, spec: TransformSpec) -> list[str]:
        column = spec.output if spec.adds_column else None
        table = spec.table

        def reads(source: str, names) -> bool:
            return source == table and (column is None or column in names)

        used = [
            f"painel {number}: {self._layer_text(layer)}"
            for number, panel in enumerate(self.project.figure.panels, start=1)
            for layer in panel.layers
            if reads(layer.source, layer_columns(layer))
        ]
        used += [
            f"cálculo: {other.output}"
            for other in self.project.transforms
            if other is not spec and any(reads(*item) for item in other.reads().items())
        ]
        return used
