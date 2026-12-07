"""Data sources: import, relocate, units, removal."""

import dataclasses
import json
import uuid
from pathlib import Path

import pandas as pd
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QFileDialog, QInputDialog, QListWidgetItem, QMessageBox

from ..data import ImportFailure, Table, read_table
from ..models import DataSource, ImportOptions
from .import_dialog import ImportDialog
from .table_model import TableModel, type_name

ID = Qt.ItemDataRole.UserRole


class SourceActions:
    def choose_csv(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Abrir CSV", "", "Texto delimitado (*.csv *.tsv *.txt);;Todos (*)"
        )
        if path:
            self.open_csv(path)

    def open_csv(self, path: str | Path) -> None:
        try:
            dialog = ImportDialog(path, self)
        except ImportFailure as error:
            QMessageBox.warning(self, "Importação", str(error))
            return
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.add_source(path, dialog.options(), dialog.table)

    def add_source(self, path: str | Path, options: ImportOptions, table: Table) -> None:
        source = DataSource(
            id=uuid.uuid4().hex[:8],
            path=str(Path(path).resolve()),
            options=options,
            sha256=table.sha256,
        )
        self.project.sources.append(source)
        self._store(source, table.data)
        self._load_messages += [f"{Path(path).name}: {w}" for w in table.warnings]
        if table.rejected:
            self._load_messages.append(
                f"{Path(path).name}: {len(table.rejected)} linha(s) rejeitada(s)."
            )
        self._fill_sources(source.id)
        self.mark_changed(commit=True)

    def replace_source(self, source_id: str, options: ImportOptions, table: Table) -> None:
        source = self._source(source_id)
        source.options, source.sha256 = options, table.sha256
        self._store(source, table.data)
        self._fill_sources(source_id)
        self._select_layer(self.layer_list.currentRow())
        self.mark_changed(commit=True)

    def choose_options(self) -> None:
        source_id = self.source_combo.currentData()
        if source_id is None:
            return
        source = self._source(source_id)
        try:
            dialog = ImportDialog(source.path, self, options=source.options)
        except ImportFailure as error:
            QMessageBox.warning(self, "Importação", str(error))
            return
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.replace_source(source_id, dialog.options(), dialog.table)

    def remove_source(self, source_id: str) -> bool:
        used = [
            f"painel {number}: {self._layer_text(layer)}"
            for number, panel in enumerate(self.project.figure.panels, start=1)
            for layer in panel.layers
            if layer.source == source_id
        ]
        if used:
            QMessageBox.warning(
                self,
                "Remover fonte",
                "Remova antes as camadas que usam a fonte:\n" + "\n".join(used),
            )
            return False
        self.project.sources.remove(self._source(source_id))
        self.tables.pop(source_id, None)
        self._fill_sources()
        self.mark_changed(commit=True)
        return True

    def choose_removal(self) -> None:
        source_id = self.source_combo.currentData()
        if source_id is not None:
            self.remove_source(source_id)

    def _store(self, source: DataSource, data: pd.DataFrame) -> None:
        self.tables[source.id] = data
        self._cache[cache_key(source)] = data

    def relocate_source(self, source_id: str, path: str | Path) -> None:
        source = self._source(source_id)
        try:
            table = read_table(path, source.options)
        except ImportFailure as error:
            QMessageBox.warning(self, "Localizar arquivo", str(error))
            return
        source.path = str(Path(path).resolve())
        source.sha256 = table.sha256
        self._store(source, table.data)
        name = Path(path).name
        self._load_messages = [f"Fonte relocalizada para {name}; confira as camadas."]
        self._fill_sources(source_id)
        self._select_layer(self.layer_list.currentRow())
        self.mark_changed(commit=True)

    def choose_relocation(self) -> None:
        source_id = self.source_combo.currentData()
        if source_id is None:
            return
        path, _ = QFileDialog.getOpenFileName(self, "Localizar arquivo", "")
        if path:
            self.relocate_source(source_id, path)

    def choose_unit(self) -> None:
        source_id = self.source_combo.currentData()
        item = self.columns.currentItem()
        if source_id is None or item is None:
            self.statusBar().showMessage("Selecione uma coluna para definir a unidade.")
            return
        column = item.data(ID)
        units = self._source(source_id).units
        unit, accepted = QInputDialog.getText(
            self, "Unidade", f"Unidade de '{column}':", text=units.get(column, "")
        )
        if accepted:
            units[column] = unit.strip()
            x = self.x_combo.currentData()
            self._show_source()
            self.x_combo.setCurrentIndex(self.x_combo.findData(x))
            self.mark_changed(commit=True)

    def _source(self, source_id: str) -> DataSource:
        return next(s for s in self.project.sources if s.id == source_id)

    def _source_names(self) -> dict[str, str]:
        return {s.id: Path(s.path).name for s in self.project.sources}

    def _fill_sources(self, current: str | None = None) -> None:
        self.source_combo.blockSignals(True)
        self.source_combo.clear()
        for source_id, name in self._source_names().items():
            self.source_combo.addItem(name, source_id)
        if current is not None:
            self.source_combo.setCurrentIndex(self.source_combo.findData(current))
        self.source_combo.blockSignals(False)
        self._show_source()

    def _show_source(self) -> None:
        source_id = self.source_combo.currentData()
        table = self.tables.get(source_id)
        self.columns.clear()
        self.x_combo.clear()
        previous = self.table_view.model()
        self.table_view.setModel(None if table is None else TableModel(table, self))
        if previous is not None:
            previous.deleteLater()  # it would keep the old DataFrame alive
        if table is None:
            return
        units = self._source(source_id).units
        for column in table.columns:
            unit = f" [{units[column]}]" if units.get(column) else ""
            item = QListWidgetItem(f"{column}{unit} — {type_name(table[column])}")
            item.setData(ID, column)
            self.columns.addItem(item)
            self.x_combo.addItem(column, column)


def cache_key(source: DataSource) -> str:
    return json.dumps([source.path, dataclasses.asdict(source.options)])
