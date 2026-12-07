from pathlib import Path

import pandas as pd
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..models import DataSource
from ..persistence import Template


class TemplateDialog(QDialog):
    """Map every template column explicitly. Only identical names are suggested."""

    def __init__(
        self,
        template: Template,
        sources: list[DataSource],
        tables: dict[str, pd.DataFrame],
        parent=None,
    ):
        super().__init__(parent)
        self.template = template
        self._sources = {s.id: s for s in sources if s.id in tables}
        self._tables = tables
        self.source_combos: dict[str, QComboBox] = {}
        self.column_combos: dict[str, dict[str, QComboBox]] = {}
        self.setWindowTitle("Aplicar template")
        self.resize(520, 480)

        content = QWidget()
        form = QFormLayout(content)
        for item in template.aliases:
            source_box = QComboBox()
            for source in self._sources.values():
                source_box.addItem(Path(source.path).name, source.id)
            self.source_combos[item.alias] = source_box
            form.addRow(f"Dados para {item.alias}", source_box)
            self.column_combos[item.alias] = {}
            for column in item.columns:
                box = QComboBox()
                self.column_combos[item.alias][column] = box
                unit = item.units.get(column)
                form.addRow(f"    {column}" + (f" [{unit}]" if unit else ""), box)
                box.currentIndexChanged.connect(lambda _: self._check())
            source_box.currentIndexChanged.connect(lambda _, a=item.alias: self._fill(a))

        self.warnings = QLabel(wordWrap=True)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self.ok_button = buttons.button(QDialogButtonBox.StandardButton.Ok)
        self.ok_button.setText("Aplicar")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addWidget(QScrollArea(widget=content, widgetResizable=True))
        layout.addWidget(self.warnings)
        layout.addWidget(buttons)
        for item in template.aliases:
            self._fill(item.alias)

    def _fill(self, alias: str) -> None:
        table = self._tables.get(self.source_combos[alias].currentData())
        columns = [] if table is None else list(table.columns)
        for column, box in self.column_combos[alias].items():
            box.blockSignals(True)
            box.clear()
            box.addItem("— escolher —", "")
            for name in columns:
                box.addItem(name, name)
            box.setCurrentIndex(max(box.findData(column), 0))
            box.blockSignals(False)
        self._check()

    def mapping(self) -> tuple[dict[str, str], dict[str, dict[str, str]]]:
        sources = {alias: box.currentData() or "" for alias, box in self.source_combos.items()}
        columns = {
            alias: {column: box.currentData() for column, box in boxes.items()}
            for alias, boxes in self.column_combos.items()
        }
        return sources, columns

    def _check(self) -> None:
        sources, columns = self.mapping()
        complete = all(sources.values()) and all(
            all(mapping.values()) for mapping in columns.values()
        )
        self.ok_button.setEnabled(complete)
        notes = []
        for item in self.template.aliases:
            source = self._sources.get(sources.get(item.alias, ""))
            for column, unit in item.units.items():
                chosen = columns.get(item.alias, {}).get(column)
                found = source.units.get(chosen, "") if source and chosen else ""
                if found and found != unit:
                    notes.append(f"Unidade diferente em {chosen}: {found} (template: {unit}).")
        self.warnings.setText("\n".join(notes))
