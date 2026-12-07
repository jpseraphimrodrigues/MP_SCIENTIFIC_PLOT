from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QSpinBox,
    QTableView,
    QVBoxLayout,
)

from ..data import ImportFailure, Table, read_table, sniff
from ..models import ImportOptions
from .table_model import TableModel, type_name
from .widgets import combo

PREVIEW_ROWS = 200


class ImportDialog(QDialog):
    def __init__(self, path: str | Path, parent=None, options: ImportOptions | None = None):
        super().__init__(parent)
        self.path = Path(path)
        self.table: Table | None = None
        self.setWindowTitle(f"Importar {self.path.name}")
        self.resize(900, 600)
        if options is None:
            proposal, self._sniff_warnings = sniff(self.path)
        else:  # changing the options of a source already in the project
            proposal, self._sniff_warnings = options, []

        self.sep = combo({";": "ponto e vírgula", ",": "vírgula", "\t": "tabulação"})
        self.decimal = combo({".": "ponto", ",": "vírgula"})
        self.thousands = combo({"": "nenhum", ".": "ponto", ",": "vírgula", " ": "espaço"})
        self.encoding = combo(
            {
                "utf-8-sig": "UTF-8 (com ou sem BOM)",
                "latin-1": "Latin-1",
                "cp1252": "Windows-1252",
            }
        )
        self.header_line = QSpinBox(maximum=1000, value=proposal.header_line)
        self.header_line.setSpecialValueText("sem cabeçalho")
        self.skip = QSpinBox(maximum=1000)
        self.na_values = QLineEdit("|".join(v for v in proposal.na_values if v))
        self.date_format = QLineEdit()
        self.date_format.setPlaceholderText("automático só para ISO; ex.: %d/%m/%Y %H:%M")

        form = QFormLayout()
        for label, widget in (
            ("&Delimitador", self.sep),
            ("De&cimal", self.decimal),
            ("&Milhar", self.thousands),
            ("Codi&ficação", self.encoding),
            ("&Linha do cabeçalho", self.header_line),
            ("Linhas a i&gnorar após o cabeçalho", self.skip),
            ("&Valores ausentes (separe com |)", self.na_values),
            ("F&ormato de data", self.date_format),
        ):
            form.addRow(label, widget)
        self.sep.setCurrentIndex(self.sep.findData(proposal.sep))
        self.decimal.setCurrentIndex(self.decimal.findData(proposal.decimal))
        self.encoding.setCurrentIndex(self.encoding.findData(proposal.encoding))
        self.thousands.setCurrentIndex(self.thousands.findData(proposal.thousands))
        self.skip.setValue(proposal.skip_after_header)
        self.date_format.setText(proposal.date_format)

        self.info = QPlainTextEdit(readOnly=True)
        self.preview = QTableView()
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self.ok_button = buttons.button(QDialogButtonBox.StandardButton.Ok)
        self.ok_button.setText("Importar")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        top = QHBoxLayout()
        top.addLayout(form)
        top.addWidget(self.info)
        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(self.preview, 1)
        layout.addWidget(buttons)

        for box in (self.sep, self.decimal, self.thousands, self.encoding):
            box.currentIndexChanged.connect(self.update_preview)
        for spin in (self.header_line, self.skip):
            spin.valueChanged.connect(self.update_preview)
        for edit in (self.na_values, self.date_format):
            edit.editingFinished.connect(self.update_preview)
        self.update_preview()

    def options(self) -> ImportOptions:
        return ImportOptions(
            sep=self.sep.currentData(),
            decimal=self.decimal.currentData(),
            thousands=self.thousands.currentData(),
            encoding=self.encoding.currentData(),
            header_line=self.header_line.value(),
            skip_after_header=self.skip.value(),
            na_values=["", *(v for v in self.na_values.text().split("|") if v)],
            date_format=self.date_format.text().strip(),
        )

    def update_preview(self) -> None:
        options = self.options()
        try:
            if options.thousands == options.decimal:
                raise ImportFailure("Milhar e decimal não podem ser o mesmo caractere.")
            table = read_table(self.path, options, max_rows=PREVIEW_ROWS)
        except (ImportFailure, ValueError) as error:
            self.preview.setModel(None)
            self.info.setPlainText(str(error))
            self.ok_button.setEnabled(False)
            return
        self.preview.setModel(TableModel(table.data, self))
        lines = list(self._sniff_warnings) + table.warnings
        lines += [f"Rejeitada: linha {line} ({reason})" for line, reason in table.rejected[:50]]
        if table.truncated:
            lines.append(f"Prévia: primeiras {PREVIEW_ROWS} linhas; a importação lê tudo.")
        lines.append("Colunas:")
        lines += [
            f"  {name}: {type_name(table.data[name])}, {table.data[name].isna().sum()} ausente(s)"
            for name in table.data.columns
        ]
        self.info.setPlainText("\n".join(lines))
        self.ok_button.setEnabled(True)

    def accept(self) -> None:
        # shortcut: full read runs on the GUI thread, move to a cancellable worker in stage 5
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            table = read_table(self.path, self.options())
        except (ImportFailure, ValueError) as error:
            QApplication.restoreOverrideCursor()
            QMessageBox.warning(self, "Importação", str(error))
            return
        QApplication.restoreOverrideCursor()
        if table.rejected and not self._confirm_rejected(table):
            return
        self.table = table
        super().accept()

    def _confirm_rejected(self, table: Table) -> bool:
        listed = "\n".join(f"linha {line}: {reason}" for line, reason in table.rejected[:20])
        answer = QMessageBox.question(
            self,
            "Linhas rejeitadas",
            f"{len(table.rejected)} linha(s) não serão importadas:\n{listed}\n\nContinuar?",
        )
        return answer == QMessageBox.StandardButton.Yes
