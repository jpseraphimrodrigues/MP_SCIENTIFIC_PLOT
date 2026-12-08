"""Data sources: import, relocate, units, removal."""

import dataclasses
import json
import uuid
from pathlib import Path

import pandas as pd
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QFileDialog,
    QInputDialog,
    QListWidgetItem,
    QMessageBox,
)

from ..data import ImportFailure, Table, read_table
from ..models import COLUMN_OPS, DataSource, ImportOptions
from .background import run_cancellable
from .calc_catalog import describe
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
        source_id = self._file_source()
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
        used += [f"cálculo: {t.output}" for t in self.project.transforms if source_id in t.reads()]
        if used:
            QMessageBox.warning(
                self,
                "Remover fonte",
                "Remova antes o que usa a fonte:\n" + "\n".join(used),
            )
            return False
        self.project.sources.remove(self._source(source_id))
        self.raw.pop(source_id, None)
        self.derive()
        self._fill_sources()
        self.mark_changed(commit=True)
        return True

    def choose_removal(self) -> None:
        source_id = self._file_source()
        if source_id is not None:
            self.remove_source(source_id)

    def _store(self, source: DataSource, data: pd.DataFrame) -> None:
        self.raw[source.id] = data
        self._cache[cache_key(source)] = data
        self.derive()

    def relocate_source(self, source_id: str, path: str | Path) -> None:
        source = self._source(source_id)
        try:
            table = run_cancellable(
                self,
                "Lendo o arquivo…",
                lambda cancelled: read_table(path, source.options, cancelled=cancelled),
            )
        except ImportFailure as error:
            QMessageBox.warning(self, "Localizar arquivo", str(error))
            return
        if table is None:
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
        source_id = self._file_source()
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
        unit, accepted = QInputDialog.getText(
            self,
            "Unidade",
            f"Unidade de '{column}':",
            text=self._units().get(source_id, {}).get(column, ""),
        )
        if accepted:
            self.set_unit(source_id, column, unit.strip())

    def set_unit(self, source_id: str, column: str, unit: str) -> None:
        result = next(
            (
                t
                for t in self.project.transforms
                if t.op in COLUMN_OPS and t.table == source_id and t.output == column
            ),
            None,
        )
        source = next((s for s in self.project.sources if s.id == source_id), None)
        if result is not None:
            result.unit = unit
        elif source is not None:
            source.units[column] = unit
        else:
            self.statusBar().showMessage("A unidade vem das fontes da tabela derivada.")
            return
        self.derive()
        x = self.x_combo.currentData()
        self._show_source()
        self.x_combo.setCurrentIndex(self.x_combo.findData(x))
        self.mark_changed(commit=True)

    def _source(self, source_id: str) -> DataSource:
        return next(s for s in self.project.sources if s.id == source_id)

    def _source_names(self) -> dict[str, str]:
        """Files and derived tables: everything a layer can read from."""
        names = {s.id: Path(s.path).name for s in self.project.sources}
        names |= {t.id: t.output for t in self.project.transforms if not t.adds_column}
        return names

    def _file_source(self) -> str | None:
        source_id = self.source_combo.currentData()
        if source_id is not None and source_id not in (s.id for s in self.project.sources):
            QMessageBox.warning(self, "Fonte", "Esta é uma tabela derivada, não um arquivo.")
            return None
        return source_id

    def _fill_sources(self, current: str | None = None) -> None:
        self.source_combo.blockSignals(True)
        self.source_combo.clear()
        for source_id, name in self._source_names().items():
            self.source_combo.addItem(name, source_id)
        if current is not None:
            self.source_combo.setCurrentIndex(self.source_combo.findData(current))
        self.source_combo.blockSignals(False)
        self._show_source()
        self._fill_calculations()

    def _fill_calculations(self) -> None:
        names, row = self._source_names(), self.calc_list.currentRow()
        self.calc_list.clear()
        for spec in self.project.transforms:
            sentence = describe(spec, names)
            item = QListWidgetItem(f"{spec.output}\n{sentence}", self.calc_list)
            item.setData(Qt.ItemDataRole.UserRole, spec.id)
            item.setToolTip(sentence)
        self.calc_list.setCurrentRow(min(max(row, 0), self.calc_list.count() - 1))
        self.calc_box.setVisible(bool(self.project.transforms))

    def _show_source(self) -> None:
        source_id = self.source_combo.currentData()
        table = self.tables.get(source_id)
        self.columns.clear()
        self.x_combo.clear()
        self.split_combo.clear()
        self.split_combo.addItem("(não separar)", "")
        self.source_summary.setText(
            "" if table is None else f"{len(table)} linha(s) · {len(table.columns)} coluna(s)"
        )
        previous = self.table_view.model()
        self.table_view.setModel(None if table is None else TableModel(table, self))
        if previous is not None:
            previous.deleteLater()  # it would keep the old DataFrame alive
        if table is None:
            return
        units = self._units().get(source_id, {})
        for column in table.columns:
            unit = f" [{units[column]}]" if units.get(column) else ""
            item = QListWidgetItem(f"{column}{unit} — {type_name(table[column])}")
            item.setData(ID, column)
            self.columns.addItem(item)
            self.x_combo.addItem(column, column)
            self.split_combo.addItem(column, column)

    def show_row(self, source_id: str, row: int, column: str) -> None:
        """Point the data table at one cell (used when a point of the figure is clicked)."""
        if self.source_combo.currentData() != source_id:
            self.source_combo.setCurrentIndex(self.source_combo.findData(source_id))
        model = self.table_view.model()
        index = model.index(row, list(self.tables[source_id].columns).index(column))
        self.table_view.setCurrentIndex(index)
        self.table_view.scrollTo(index, QAbstractItemView.ScrollHint.PositionAtCenter)


def cache_key(source: DataSource) -> str:
    return json.dumps([source.path, dataclasses.asdict(source.options)])
