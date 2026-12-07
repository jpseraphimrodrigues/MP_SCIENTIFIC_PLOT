"""Declared transformations: create, remove, and keep the derived tables up to date."""

from PySide6.QtWidgets import QDialog, QInputDialog, QMessageBox

from ..data import evaluate
from ..models import COLUMN_OPS, TransformSpec
from ..persistence.template import layer_columns
from .transform_dialog import OPERATIONS, TransformDialog


class TransformActions:
    def derive(self) -> None:
        """self.tables = loaded sources + transformations. Call after either of them changes."""
        units = {source.id: source.units for source in self.project.sources}
        self.tables, self._table_units, self._transform_messages = evaluate(
            self.project.transforms, self.raw, units
        )

    def choose_transform(self) -> None:
        if not self.tables:
            QMessageBox.warning(self, "Transformação", "Abra um CSV primeiro.")
            return
        dialog = TransformDialog(
            self.tables,
            self._units(),
            self._source_names(),
            self,
            self.source_combo.currentData(),
        )
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.add_transform(dialog.spec())

    def add_transform(self, spec: TransformSpec) -> None:
        current = spec.source if spec.op in COLUMN_OPS else spec.id
        self.project.transforms.append(spec)
        self.derive()
        self._fill_sources(current)
        self._select_layer(self.layer_list.currentRow())
        self.mark_changed(commit=True)

    def remove_transform(self, transform_id: str) -> bool:
        spec = next(t for t in self.project.transforms if t.id == transform_id)
        used = self._users_of(spec)
        if used:
            QMessageBox.warning(
                self, "Remover transformação", "Remova antes o que a utiliza:\n" + "\n".join(used)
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
            QMessageBox.warning(self, "Transformação", "O projeto não tem transformações.")
            return
        names = self._source_names()
        entries = [
            f"{number}. {t.output} — {OPERATIONS[t.op]} (de {names.get(t.source, '?')})"
            for number, t in enumerate(self.project.transforms, start=1)
        ]
        chosen, accepted = QInputDialog.getItem(
            self, "Remover transformação", "Transformação:", entries, 0, False
        )
        if accepted:
            self.remove_transform(self.project.transforms[entries.index(chosen)].id)

    def _users_of(self, spec: TransformSpec) -> list[str]:
        column = spec.output if spec.op in COLUMN_OPS else None
        table = spec.source if column else spec.id

        def reads(source: str, names) -> bool:
            return source == table and (column is None or column in names)

        used = [
            f"painel {number}: {self._layer_text(layer)}"
            for number, panel in enumerate(self.project.figure.panels, start=1)
            for layer in panel.layers
            if reads(layer.source, layer_columns(layer))
        ]
        for other in self.project.transforms:
            rules = [rule.column for rule in other.filters]
            names = [*other.columns, other.x, other.key, other.by, *rules]
            if other is not spec and (
                reads(other.source, names) or reads(other.other, [other.other_key])
            ):
                used.append(f"transformação: {other.output}")
        return used
