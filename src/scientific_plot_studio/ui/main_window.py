import copy
import dataclasses
import json
import uuid
from pathlib import Path

import pandas as pd
from matplotlib.backends.backend_qtagg import NavigationToolbar2QT
from matplotlib.colors import TABLEAU_COLORS
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSplitter,
    QTableView,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ..commands import History
from ..data import ImportFailure, Table, load_tables, read_table
from ..models import (
    REFERENCE_KINDS,
    DataSource,
    ImportOptions,
    LayerSpec,
    Project,
    SpecError,
    decode,
    to_dict,
    validate_figure,
)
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
)
from ..rendering import Diagnostic, export_figure
from .canvas import PreviewCanvas
from .import_dialog import ImportDialog
from .inspector import KINDS, LayerInspector, PanelInspector
from .table_model import TableModel, type_name
from .template_dialog import TemplateDialog
from .widgets import combo, search_combo

ID = Qt.ItemDataRole.UserRole
DATA_SUFFIXES = (".csv", ".tsv", ".txt")


class NavigationBar(NavigationToolbar2QT):
    # view only: saving goes through the application's export, not the Matplotlib button
    toolitems = [
        t
        for t in NavigationToolbar2QT.toolitems
        if t[0] in ("Home", "Back", "Forward", "Pan", "Zoom")
    ]


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.project = Project()
        self.project_path: Path | None = None
        self.tables: dict[str, pd.DataFrame] = {}
        self._load_messages: list[str] = []
        self._diagnostics: list[Diagnostic] = []
        self._timer = QTimer(self, singleShot=True, interval=150)
        self._timer.timeout.connect(self.refresh)
        # a burst of typing becomes a single undo step
        self._commit_timer = QTimer(self, singleShot=True, interval=600)
        self._commit_timer.timeout.connect(self.commit)
        self._cache: dict[str, pd.DataFrame] = {}  # data by (path, options), for undo/redo
        self._history = History("")
        self._saved = ""

        self._build_widgets()
        self._build_menus()
        self.setAcceptDrops(True)
        self.resize(1280, 720)
        self._reload_all()

    # construction

    def _build_widgets(self) -> None:
        self.source_combo = search_combo()
        self.source_combo.currentIndexChanged.connect(self._show_source)
        self.columns = QListWidget(selectionMode=QAbstractItemView.SelectionMode.ExtendedSelection)
        self.x_combo = search_combo()
        self.kind_combo = combo(KINDS)
        self.add_button = QPushButton("&Adicionar camada(s)")
        self.add_button.clicked.connect(self.add_layers)
        data_panel = _column(
            _label("Fo&nte de dados", self.source_combo),
            self.source_combo,
            _label("Eixo &X", self.x_combo),
            self.x_combo,
            _label("Colunas &Y (uma ou várias)", self.columns),
            self.columns,
            _label("Tipo", self.kind_combo),
            self.kind_combo,
            self.add_button,
        )

        self.preview = PreviewCanvas()
        self.navigation = NavigationBar(self.preview.canvas, self)
        center = _column(self.navigation, self.preview)

        self.layer_inspector = LayerInspector()
        self.layer_inspector.changed.connect(self._layer_edited)
        self.panel_inspector = PanelInspector()
        self.panel_inspector.changed.connect(lambda: self.mark_changed())
        self.inspectors = QTabWidget()
        for widget, title in (
            (self.layer_inspector, "Camada"),
            (self.panel_inspector, "Eixos e figura"),
        ):
            self.inspectors.addTab(QScrollArea(widget=widget, widgetResizable=True), title)

        self.layer_list = QListWidget()
        self.layer_list.currentRowChanged.connect(self._select_layer)
        self.layer_list.itemChanged.connect(self._toggle_layer)
        self.layer_list.setContextMenuPolicy(Qt.ContextMenuPolicy.ActionsContextMenu)
        buttons = QWidget()
        row = QHBoxLayout(buttons)
        row.setContentsMargins(0, 0, 0, 0)
        self._layer_buttons = []
        for text, slot, shortcut in (
            ("D&uplicar", self.duplicate_layer, "Ctrl+D"),
            ("&Remover camada", self.remove_layer, "Delete"),
            ("Mover para ci&ma", lambda: self.move_layer(-1), "Ctrl+Up"),
            ("Mover para bai&xo", lambda: self.move_layer(1), "Ctrl+Down"),
        ):
            button = QPushButton(text)
            button.clicked.connect(lambda _=False, s=slot: s())
            row.addWidget(button)
            self._layer_buttons.append(button)
            action = QAction(text, self.layer_list)
            action.setShortcut(QKeySequence(shortcut))
            action.setShortcutContext(Qt.ShortcutContext.WidgetShortcut)
            action.triggered.connect(lambda _=False, s=slot: s())
            self.layer_list.addAction(action)
        self.remove_button = self._layer_buttons[1]
        self.table_view = QTableView()
        self.messages = QPlainTextEdit(readOnly=True)
        self.bottom = QTabWidget()
        self.bottom.addTab(_column(self.layer_list, buttons), "Camadas")
        self.bottom.addTab(self.table_view, "Tabela")
        self.bottom.addTab(self.messages, "Avisos")

        top = QSplitter(Qt.Orientation.Horizontal)
        for widget in (data_panel, center, self.inspectors):
            top.addWidget(widget)
        top.setStretchFactor(1, 1)
        top.setSizes([230, 720, 330])
        whole = QSplitter(Qt.Orientation.Vertical)
        whole.addWidget(top)
        whole.addWidget(self.bottom)
        whole.setStretchFactor(0, 1)
        whole.setSizes([520, 200])
        self.setCentralWidget(whole)

    def _build_menus(self) -> None:
        toolbar = self.addToolBar("Principal")
        file_menu = self.menuBar().addMenu("&Arquivo")
        edit_menu = self.menuBar().addMenu("&Editar")
        data_menu = self.menuBar().addMenu("&Dados")
        key = QKeySequence.StandardKey
        for menu, text, slot, shortcut, in_toolbar in (
            (file_menu, "&Novo projeto", self.new_project, key.New, False),
            (file_menu, "Abrir &CSV…", self.choose_csv, key.Open, True),
            (file_menu, "Abrir &projeto…", self.choose_project, "Ctrl+Shift+O", True),
            (file_menu, "&Salvar", self.save, key.Save, True),
            (file_menu, "Salvar &como…", self.save_as, "Ctrl+Shift+S", False),
            (file_menu, "&Exportar figura…", self.choose_export, "Ctrl+E", True),
            (file_menu, "Salvar como &template…", self.choose_save_template, None, False),
            (file_menu, "Aplicar te&mplate…", self.choose_template, None, False),
            (file_menu, "Sai&r", self.close, key.Quit, False),
            (edit_menu, "&Desfazer", self.undo, key.Undo, True),
            (edit_menu, "&Refazer", self.redo, "Ctrl+Y", True),
            (data_menu, "Definir &unidade da coluna…", self.choose_unit, None, False),
            (data_menu, "&Localizar arquivo da fonte…", self.choose_relocation, None, False),
            (data_menu, "&Opções de importação da fonte…", self.choose_options, None, False),
            (data_menu, "&Remover fonte", self.choose_removal, None, False),
        ):
            action = QAction(text, self)
            if shortcut is not None:
                action.setShortcut(QKeySequence(shortcut))
            action.triggered.connect(lambda _=False, s=slot: s())
            menu.addAction(action)
            if in_toolbar:
                toolbar.addAction(action)

    # data sources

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
        layers = self.project.figure.panels[0].layers
        used = [self._layer_text(layer) for layer in layers if layer.source == source_id]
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
        self._cache[_cache_key(source)] = data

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

    # layers

    def add_layers(self) -> None:
        kind = self.kind_combo.currentData()
        if kind in REFERENCE_KINDS:
            self._append([_new_reference(kind)])
            return
        source_id = self.source_combo.currentData()
        x = self.x_combo.currentData()
        chosen = [item.data(ID) for item in self.columns.selectedItems()]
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
        panel = self.project.figure.panels[0]
        palette = list(TABLEAU_COLORS.values())
        layers = [
            LayerSpec(
                id=uuid.uuid4().hex[:8],
                kind=kind,
                source=source_id,
                x=x,
                y=column,
                label=column,
                color=palette[(len(panel.layers) + i) % len(palette)],
                marker="o" if kind == "scatter" else "",
                alpha=0.3 if kind == "area" else 1.0,
            )
            for i, column in enumerate(sorted(chosen, key=list(table.columns).index))
        ]
        if not panel.x_axis.label:
            panel.x_axis.label = x
            self.panel_inspector.set_figure(self.project.figure)
        self._append(layers)

    def _append(self, new: list[LayerSpec]) -> None:
        layers = self.project.figure.panels[0].layers
        layers.extend(new)
        self._fill_layers(len(layers) - 1)
        self.mark_changed(commit=True)

    def remove_layer(self) -> None:
        row = self.layer_list.currentRow()
        if row < 0:
            return
        del self.project.figure.panels[0].layers[row]
        self._fill_layers(min(row, len(self.project.figure.panels[0].layers) - 1))
        self.mark_changed(commit=True)

    def duplicate_layer(self) -> None:
        row = self.layer_list.currentRow()
        if row < 0:
            return
        layers = self.project.figure.panels[0].layers
        clone = copy.deepcopy(layers[row])
        clone.id = uuid.uuid4().hex[:8]
        layers.insert(row + 1, clone)
        self._fill_layers(row + 1)
        self.mark_changed(commit=True)

    def move_layer(self, step: int) -> None:
        """The list order is the legend order and the stacking order."""
        row = self.layer_list.currentRow()
        layers = self.project.figure.panels[0].layers
        if row < 0 or not 0 <= row + step < len(layers):
            return
        layers[row], layers[row + step] = layers[row + step], layers[row]
        self._fill_layers(row + step)
        self.mark_changed(commit=True)

    def _layer_text(self, layer: LayerSpec) -> str:
        name = layer.label or layer.y or f"{layer.value:g}"
        return f"{KINDS[layer.kind]}: {name}"

    def _fill_layers(self, current: int) -> None:
        self.layer_list.blockSignals(True)
        self.layer_list.clear()
        for layer in self.project.figure.panels[0].layers:
            item = QListWidgetItem(self._layer_text(layer))
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if layer.visible else Qt.CheckState.Unchecked)
            self.layer_list.addItem(item)
        self.layer_list.setCurrentRow(current)
        self.layer_list.blockSignals(False)
        self._select_layer(current)

    def _select_layer(self, row: int) -> None:
        layers = self.project.figure.panels[0].layers
        layer = layers[row] if 0 <= row < len(layers) else None
        self.layer_inspector.set_layer(layer, self.tables, self._source_names())
        for button in self._layer_buttons:
            button.setEnabled(layer is not None)

    def _toggle_layer(self, item: QListWidgetItem) -> None:
        layer = self.project.figure.panels[0].layers[self.layer_list.row(item)]
        visible = item.checkState() == Qt.CheckState.Checked
        if visible != layer.visible:
            layer.visible = visible
            self.mark_changed(commit=True)

    def _layer_edited(self) -> None:
        row = self.layer_list.currentRow()
        layer = self.project.figure.panels[0].layers[row]
        self.layer_list.blockSignals(True)
        self.layer_list.item(row).setText(self._layer_text(layer))
        self.layer_list.blockSignals(False)
        self.mark_changed()

    # preview

    def mark_changed(self, commit: bool = False) -> None:
        self.setWindowModified(True)
        self._timer.start()
        if commit:  # discrete actions are one undo step each
            self.commit()
        else:
            self._commit_timer.start()

    def commit(self) -> None:
        self._commit_timer.stop()
        self._history.push(self._snapshot())
        self.setWindowModified(self._history.current != self._saved)

    def _snapshot(self) -> str:
        return json.dumps(to_dict(self.project), sort_keys=True)

    def undo(self) -> None:
        if self._commit_timer.isActive():
            self.commit()
        self._restore(self._history.undo())

    def redo(self) -> None:
        if self._commit_timer.isActive():
            self.commit()
        self._restore(self._history.redo())

    def _restore(self, state: str | None) -> None:
        if state is None:
            return
        # not validated: history may hold a half-edited value that refresh() reports
        self.project = decode(Project, json.loads(state), "histórico")
        self.tables = {
            s.id: self._cache[_cache_key(s)]
            for s in self.project.sources
            if _cache_key(s) in self._cache
        }
        self._show_project(self.layer_list.currentRow(), self.source_combo.currentData())
        self.setWindowModified(state != self._saved)
        self.refresh()

    def _show_project(self, row: int, source_id: str | None = None) -> None:
        self.panel_inspector.set_figure(self.project.figure)
        if source_id not in (s.id for s in self.project.sources):
            source_id = None
        self._fill_sources(source_id)
        count = len(self.project.figure.panels[0].layers)
        self._fill_layers(min(max(row, 0), count - 1))

    def refresh(self) -> None:
        self._timer.stop()
        try:
            validate_figure(self.project.figure)
        except SpecError as error:
            self._diagnostics = [Diagnostic("error", str(error))]
        else:
            self._diagnostics = self.preview.show_figure(
                self.project.figure, self.tables, self._units()
            )
            self.navigation.update()  # old zoom history refers to the previous axes
        lines = self._load_messages + [
            f"{'Erro' if d.level == 'error' else 'Aviso'}: {d.message}" for d in self._diagnostics
        ]
        self.messages.setPlainText("\n".join(lines))
        self.bottom.setTabText(2, f"Avisos ({len(lines)})")
        rows = sum(len(t) for t in self.tables.values())
        self.statusBar().showMessage(f"{rows} linha(s) carregada(s) · {len(lines)} aviso(s)")

    def _units(self) -> dict[str, dict[str, str]]:
        return {s.id: s.units for s in self.project.sources}

    def messages_text(self) -> str:
        return self.messages.toPlainText()

    # project and export

    def _reload_all(self) -> None:
        name = self.project_path.name if self.project_path else "Sem título"
        self.setWindowTitle(f"{name}[*] — Scientific Plot Studio")
        self._cache = {
            _cache_key(s): self.tables[s.id] for s in self.project.sources if s.id in self.tables
        }
        self._commit_timer.stop()
        self._saved = self._snapshot()
        self._history = History(self._saved)
        self._show_project(0)
        self.setWindowModified(False)
        self.refresh()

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
        self.tables, self._load_messages = {}, []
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
        self.project, self.project_path = project, Path(path).resolve()
        self.tables, self._load_messages = load_tables(project)
        self._reload_all()
        if self._load_messages:
            self.bottom.setCurrentIndex(2)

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
        try:
            save_project(self.project, path)
        except (SpecError, OSError) as error:
            QMessageBox.warning(self, "Salvar", f"Não foi possível salvar: {error}")
            return False
        self.project_path = path
        self.setWindowTitle(f"{path.name}[*] — Scientific Plot Studio")
        self._saved = self._snapshot()
        self.commit()
        return True

    # templates

    def choose_save_template(self) -> None:
        path = self._ask_target(
            "Salvar template", f"Template (*{TEMPLATE_SUFFIX})", "splot-template.json"
        )
        if path:
            self.save_template_to(path)

    def save_template_to(self, path: str | Path) -> bool:
        if str(Path(path).resolve()) in (s.path for s in self.project.sources):
            QMessageBox.warning(
                self, "Template", "Não é permitido sobrescrever um arquivo de dados."
            )
            return False
        try:
            save_template(make_template(self.project), path)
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
        self._show_project(0, self.source_combo.currentData())
        self.mark_changed(commit=True)
        self.statusBar().showMessage("Template aplicado (Ctrl+Z desfaz).")

    def choose_export(self) -> None:
        path = self._ask_target("Exportar figura", "PNG (*.png);;SVG (*.svg);;PDF (*.pdf)", "")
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
            export_figure(
                self.project.figure, self.tables, path, units=self._units(), overwrite=True
            )
        except Exception as error:  # disk errors, invalid mathtext, size limits
            QMessageBox.warning(self, "Exportar", f"Não foi possível exportar: {error}")
            return False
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

    # window events

    def closeEvent(self, event) -> None:
        if self.confirm_discard():
            event.accept()
        else:
            event.ignore()

    def dragEnterEvent(self, event) -> None:
        if any(url.isLocalFile() for url in event.mimeData().urls()):
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:
        for url in event.mimeData().urls():
            path = url.toLocalFile()
            if path.lower().endswith(".json"):
                self.open_project(path)
            elif path.lower().endswith(DATA_SUFFIXES):
                self.open_csv(path)


def _cache_key(source: DataSource) -> str:
    return json.dumps([source.path, dataclasses.asdict(source.options)])


def _new_reference(kind: str) -> LayerSpec:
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


def _column(*widgets: QWidget) -> QWidget:
    container = QWidget()
    layout = QVBoxLayout(container)
    layout.setContentsMargins(4, 4, 4, 4)
    for widget in widgets:
        layout.addWidget(widget)
    return container


def _label(text: str, buddy: QWidget) -> QLabel:
    label = QLabel(text)
    label.setBuddy(buddy)
    return label
