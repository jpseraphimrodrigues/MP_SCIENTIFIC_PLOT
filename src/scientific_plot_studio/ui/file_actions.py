"""Project, template and export files."""

from pathlib import Path

from PySide6.QtWidgets import QDialog, QFileDialog, QInputDialog, QMessageBox

from ..data import load_tables
from ..models import Project, SpecError
from ..persistence import (
    PROJECT_SUFFIX,
    TEMPLATE_SUFFIX,
    Template,
    apply_template,
    load_project,
    load_template,
    make_template,
    save_project,
    save_template,
    template_transforms,
    write_script,
)
from ..rendering import export_figure
from .background import run_cancellable
from .template_dialog import TemplateDialog


class FileActions:
    def confirm_discard(self) -> bool:
        if not self.isWindowModified():
            return True
        button = QMessageBox.StandardButton
        answer = QMessageBox.warning(
            self,
            "Alterações não salvas",
            "Salvar as alterações do projeto?",
            button.Save | button.Discard | button.Cancel,
            button.Save,
        )
        if answer == button.Save:
            return self.save()
        return answer == button.Discard

    def new_project(self) -> None:
        if not self.confirm_discard():
            return
        self.project, self.project_path = Project(), None
        self.raw, self._load_messages = {}, []
        self._reload_all()

    def choose_project(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Abrir projeto", "", f"Projeto (*{PROJECT_SUFFIX});;Todos (*)"
        )
        if path:
            self.open_project(path)

    def open_project(self, path: str | Path) -> None:
        if not self.confirm_discard():
            return
        try:
            project = load_project(path)
        except SpecError as error:
            QMessageBox.warning(self, "Abrir projeto", str(error))
            return
        loaded = run_cancellable(
            self, "Lendo os dados do projeto…", lambda cancelled: load_tables(project, cancelled)
        )
        if loaded is None:
            return
        self.project, self.project_path = project, Path(path).resolve()
        self._on_disk = _content(self.project_path)
        self.raw, self._load_messages = loaded
        self._reload_all()
        if self._load_messages:
            self.show_messages()

    def save(self) -> bool:
        return self.save_to(self.project_path) if self.project_path else self.save_as()

    def save_as(self) -> bool:
        path = self._ask_target("Salvar projeto", f"Projeto (*{PROJECT_SUFFIX})", "splot.json")
        return bool(path) and self.save_to(path)

    def save_to(self, path: str | Path) -> bool:
        path = Path(path).resolve()
        if str(path) in (s.path for s in self.project.sources):
            QMessageBox.warning(self, "Salvar", "Não é permitido sobrescrever um arquivo de dados.")
            return False
        if path == self.project_path and _content(path) not in (None, self._on_disk):
            if not self.confirm_replace(path):
                return False
        try:
            save_project(self.project, path)
        except (SpecError, OSError) as error:
            QMessageBox.warning(self, "Salvar", f"Não foi possível salvar: {error}")
            return False
        self.project_path, self._on_disk = path, _content(path)
        self.setWindowTitle(f"{path.name}[*] — Scientific Plot Studio")
        self._saved = self._snapshot()
        self.commit()
        return True

    def confirm_replace(self, path: Path) -> bool:
        answer = QMessageBox.question(
            self,
            "Salvar",
            f"{path.name} foi alterado por outro programa (um agente, por exemplo) desde que "
            "foi aberto.\n\nSalvar por cima apaga essas alterações. Salvar mesmo assim?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return answer == QMessageBox.StandardButton.Yes

    def choose_save_template(self) -> None:
        path = self._ask_target(
            "Salvar template", f"Template (*{TEMPLATE_SUFFIX})", "splot-template.json"
        )
        if not path:
            return
        aliases = {}
        for source_id, name in self._source_names().items():
            alias, accepted = QInputDialog.getText(
                self, "Template", f"Nome genérico para os dados de {name} (opcional):"
            )
            if not accepted:
                return
            aliases[source_id] = alias
        self.save_template_to(path, aliases)

    def save_template_to(self, path: str | Path, aliases: dict[str, str] | None = None) -> bool:
        if str(Path(path).resolve()) in (s.path for s in self.project.sources):
            QMessageBox.warning(
                self, "Template", "Não é permitido sobrescrever um arquivo de dados."
            )
            return False
        try:
            save_template(make_template(self.project, aliases), path)
        except (SpecError, OSError) as error:
            QMessageBox.warning(self, "Template", f"Não foi possível salvar: {error}")
            return False
        self.statusBar().showMessage(f"Template salvo: {Path(path).name}")
        return True

    def choose_template(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Aplicar template", "", f"Template (*{TEMPLATE_SUFFIX});;Todos (*)"
        )
        if not path:
            return
        try:
            template = load_template(path)
        except SpecError as error:
            QMessageBox.warning(self, "Template", str(error))
            return
        if template.aliases and not self.tables:
            QMessageBox.warning(self, "Template", "Abra primeiro o CSV que receberá o template.")
            return
        dialog = TemplateDialog(template, self.project.sources, self.tables, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.apply_template(template, *dialog.mapping())

    def apply_template(
        self, template: Template, sources: dict[str, str], columns: dict[str, dict[str, str]]
    ) -> None:
        self.commit()
        try:
            self.project.figure = apply_template(template, sources, columns)
        except SpecError as error:
            QMessageBox.warning(self, "Template", str(error))
            return
        self.add_template_transforms(template, sources, columns)
        self.panel_index = 0
        self._show_project(0, self.source_combo.currentData())
        self.mark_changed(commit=True)
        self.statusBar().showMessage("Template aplicado (Ctrl+Z desfaz).")

    def add_template_transforms(self, template, sources, columns) -> None:
        existing = {(t.source, t.output) for t in self.project.transforms}
        self.project.transforms += [
            t
            for t in template_transforms(template, sources, columns)
            if (t.source, t.output) not in existing
        ]
        self.derive()

    def choose_script(self) -> None:
        path = self._ask_target("Exportar script Python", "Python (*.py)", "py")
        if path:
            self.export_script_to(path)

    def export_script_to(self, path: str | Path) -> bool:
        if str(Path(path).resolve()) in (s.path for s in self.project.sources):
            QMessageBox.warning(self, "Script", "Não é permitido sobrescrever um arquivo de dados.")
            return False
        try:
            notes = write_script(self.project, path)
        except (SpecError, OSError) as error:
            QMessageBox.warning(self, "Script", f"Não foi possível exportar: {error}")
            return False
        if notes:
            self.messages.appendPlainText("\n".join(notes))
            self.show_messages()
        self.statusBar().showMessage(f"Script exportado: {Path(path).name}")
        return True

    def choose_export(self) -> None:
        filters = "PNG (*.png);;SVG (*.svg);;PDF (*.pdf);;TIFF (*.tif);;EPS (*.eps)"
        path = self._ask_target("Exportar figura", filters, "")
        if path:
            self.export_to(path)

    def export_to(self, path: str | Path) -> bool:
        """The caller has already confirmed overwriting (the file dialog does)."""
        self.refresh()
        errors = [d.message for d in self._diagnostics if d.level == "error"]
        if errors:
            answer = QMessageBox.question(
                self,
                "Exportar",
                "Há problemas na figura:\n" + "\n".join(errors) + "\n\nExportar mesmo assim?",
            )
            if answer != QMessageBox.StandardButton.Yes:
                return False
        try:
            notes = export_figure(
                self.project.figure, self.tables, path, units=self._units(), overwrite=True
            )
        except Exception as error:  # disk errors, invalid mathtext, size limits
            QMessageBox.warning(self, "Exportar", f"Não foi possível exportar: {error}")
            return False
        # format limitations only appear at export time
        extra = [d.message for d in notes or [] if d not in self._diagnostics]
        if extra:
            self.messages.appendPlainText("\n".join(f"Aviso: {message}" for message in extra))
            self.show_messages()
        self.statusBar().showMessage(f"Figura exportada: {Path(path).name}")
        return True

    def _ask_target(self, title: str, filters: str, suffix: str) -> str:
        """Save dialog that appends the suffix before asking about overwriting."""
        dialog = QFileDialog(self, title, "", filters)
        dialog.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
        if suffix:
            dialog.setDefaultSuffix(suffix)
        else:  # export: the suffix follows the selected format
            dialog.setDefaultSuffix("png")
            dialog.filterSelected.connect(
                lambda f: dialog.setDefaultSuffix(f.split("*.")[1].rstrip(")"))
            )
        return dialog.selectedFiles()[0] if dialog.exec() == QDialog.DialogCode.Accepted else ""


def _content(path: Path) -> bytes | None:
    try:
        return path.read_bytes()
    except OSError:
        return None
