"""Window shell: layout, menus, preview refresh and undo. Actions live in the *_actions modules."""

import json
from pathlib import Path

import pandas as pd
from matplotlib.backends.backend_qtagg import NavigationToolbar2QT
from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QAction, QActionGroup, QKeySequence
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMainWindow,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSplitter,
    QTableView,
    QTabWidget,
    QToolBar,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ..commands import History
from ..models import Project, SpecError, decode, to_dict, validate_figure
from ..rendering import Diagnostic
from .canvas import PreviewCanvas
from .drop_zones import DropZones
from .fields import KINDS
from .figure_inspectors import FigureInspector, PanelInspector
from .file_actions import FileActions
from .icons import icon
from .interaction import CanvasInteraction
from .layer_actions import LayerActions
from .layer_inspector import LayerInspector
from .legend_inspector import LegendInspector
from .panel_actions import PanelActions
from .source_actions import SourceActions, cache_key
from .transform_actions import TransformActions
from .widgets import combo, search_combo

ID = Qt.ItemDataRole.UserRole
DATA_SUFFIXES = (".csv", ".tsv", ".txt")
NAVIGATION_TIPS = {
    "Home": "Voltar à vista original",
    "Back": "Vista anterior",
    "Forward": "Próxima vista",
    "Pan": "Mover (botão esquerdo) e ampliar (botão direito)",
    "Zoom": "Ampliar um retângulo",
}


class NavigationBar(NavigationToolbar2QT):
    # view only: saving goes through the application's export, not the Matplotlib button
    toolitems = [
        (name, NAVIGATION_TIPS[name], image, callback)
        for name, _, image, callback in NavigationToolbar2QT.toolitems
        if name in NAVIGATION_TIPS
    ]


class MainWindow(
    SourceActions, TransformActions, LayerActions, PanelActions, FileActions, QMainWindow
):
    def __init__(self):
        super().__init__()
        self.project = Project()
        self.project_path: Path | None = None
        self._on_disk: bytes | None = None  # the project file as last read or written
        self.raw: dict[str, pd.DataFrame] = {}  # as imported
        self.tables: dict[str, pd.DataFrame] = {}  # with the transformations applied
        self._table_units: dict[str, dict[str, str]] = {}
        self._transform_messages: list[str] = []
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
        self.panel_index = 0
        self._style: dict = {}  # copied layer style

        self._build_widgets()
        self._build_menus()
        self.interaction = CanvasInteraction(self)
        self.setAcceptDrops(True)
        self.resize(1280, 720)
        self._reload_all()

    # construction

    def _build_widgets(self) -> None:
        self.source_combo = search_combo()
        self.source_combo.currentIndexChanged.connect(self._show_source)
        self.columns = QListWidget(selectionMode=QAbstractItemView.SelectionMode.ExtendedSelection)
        self.columns.setDragEnabled(True)
        self.x_combo = search_combo()
        self.kind_combo = combo(KINDS)
        self.split_combo = search_combo()
        self.split_combo.setToolTip(
            "Cria uma camada para cada valor desta coluna, já filtrada e com o nome do valor"
        )
        self.add_button = QPushButton("Adicionar &camada(s)")
        self.add_button.clicked.connect(lambda: self.add_layers())
        self.data_panel = _column(
            _label("Fo&nte de dados", self.source_combo),
            self.source_combo,
            _label("Eixo &X", self.x_combo),
            self.x_combo,
            _label("Colunas &Y (uma ou várias)", self.columns),
            self.columns,
            _label("Tipo", self.kind_combo),
            self.kind_combo,
            _label("Sepa&rar por (uma camada por valor)", self.split_combo),
            self.split_combo,
            self.add_button,
        )

        self.preview = PreviewCanvas()
        self.navigation = NavigationBar(self.preview.canvas, self)
        zoom_action = self.navigation.addAction("Criar caixa de zoom")
        zoom_action.setToolTip("Amplie uma região com a lupa e clique aqui para fixá-la na figura")
        zoom_action.triggered.connect(lambda _=False: self.add_zoom_box())
        zones = DropZones(self.columns, self.drop_columns)
        self.graph_area = _column(self.navigation, zones, self.preview)
        self.table_view = QTableView(
            selectionBehavior=QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.center = QSplitter(Qt.Orientation.Horizontal)
        self.center.addWidget(self.graph_area)
        self.center.addWidget(self.table_view)
        self.table_view.hide()

        self.layer_inspector = LayerInspector()
        self.layer_inspector.changed.connect(self._layer_edited)
        self.layer_inspector.statistic_requested.connect(self.choose_statistic)
        self.panel_inspector = PanelInspector()
        self.panel_inspector.changed.connect(self._panel_edited)
        self.figure_inspector = FigureInspector()
        self.figure_inspector.changed.connect(lambda: self.mark_changed())
        self.figure_inspector.grid_changed.connect(self._panels_changed)
        self.figure_inspector.restyled.connect(self._restyled)
        self.layer_inspector.copy_filters_requested.connect(self.choose_filter_targets)
        self.legend_inspector = LegendInspector()
        self.legend_inspector.changed.connect(lambda: self.mark_changed())
        self.legend_inspector.item_changed.connect(self._legend_item_edited)
        self.figure_inspector.changed.connect(self._show_legend)
        self.inspectors = QTabWidget()
        for widget, title in (
            (self.layer_inspector, "Camada"),
            (self.panel_inspector, "Painel"),
            (self.figure_inspector, "Figura"),
            (self.legend_inspector, "Legenda"),
        ):
            self.inspectors.addTab(QScrollArea(widget=widget, widgetResizable=True), title)

        self.panel_list = _ordered_list(self.apply_panel_order)
        self.panel_list.currentRowChanged.connect(self.select_panel)
        _context_actions(
            self.panel_list,
            (
                ("Mover painel antes", lambda: self.move_panel(-1), "Ctrl+Up"),
                ("Mover painel depois", lambda: self.move_panel(1), "Ctrl+Down"),
                ("Copiar para…", self.choose_copy_target, ""),
                ("Remapear colunas…", self.choose_remap, ""),
                ("Replicar por coluna…", self.choose_replication, ""),
                ("Esvaziar painel", self.clear_panel, ""),
            ),
        )
        self.layer_list = _ordered_list(self.apply_list_order)
        self.layer_list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.layer_list.setToolTip("Ctrl+clique ou Shift+clique para editar várias de uma vez")
        self.layer_list.currentRowChanged.connect(self._select_layer)
        self.layer_list.itemSelectionChanged.connect(self._select_layer)
        self.layer_list.itemChanged.connect(self._toggle_layer)
        self.layer_list.itemClicked.connect(lambda _: self.highlight_selection())
        header = QWidget()
        row = QHBoxLayout(header)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(_label("Camada&s", self.layer_list))
        row.addStretch()
        self._layer_buttons = []
        for name, text, slot, shortcut in (
            ("duplicate", "Duplicar camada", self.duplicate_layer, "Ctrl+D"),
            ("remove", "Remover camada", self.remove_layer, "Delete"),
            ("up", "Mover para cima", lambda: self.move_layer(-1), "Ctrl+Up"),
            ("down", "Mover para baixo", lambda: self.move_layer(1), "Ctrl+Down"),
        ):
            button = QToolButton(autoRaise=True, icon=icon(name), iconSize=QSize(16, 16))
            keys = QKeySequence(shortcut).toString(QKeySequence.SequenceFormat.NativeText)
            button.setToolTip(f"{text} ({keys})")
            button.setAccessibleName(text)
            button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            button.clicked.connect(lambda _=False, s=slot: s())
            row.addWidget(button)
            self._layer_buttons.append(button)
            _context_actions(self.layer_list, ((text, slot, shortcut),))
        _context_actions(
            self.layer_list,
            (
                ("Copiar estilo", self.copy_style, "Ctrl+Shift+C"),
                ("Colar estilo", self.paste_style, "Ctrl+Shift+V"),
            ),
        )
        self.remove_button = self._layer_buttons[1]
        self.messages = QPlainTextEdit(readOnly=True)
        self.bottom = QTabWidget()
        lists = QSplitter(Qt.Orientation.Horizontal)
        lists.addWidget(_column(_label("Pa&inéis", self.panel_list), self.panel_list))
        lists.addWidget(_column(header, self.layer_list))
        lists.setSizes([200, 1000])
        self.bottom.addTab(lists, "Camadas")
        self.bottom.addTab(self.messages, "Avisos")

        top = QSplitter(Qt.Orientation.Horizontal)
        for widget in (self.data_panel, self.center, self.inspectors):
            top.addWidget(widget)
        top.setStretchFactor(1, 1)
        top.setSizes([230, 720, 330])
        whole = QSplitter(Qt.Orientation.Vertical)
        whole.addWidget(top)
        whole.addWidget(self.bottom)
        whole.setStretchFactor(0, 1)
        whole.setSizes([580, 140])
        self.setCentralWidget(whole)

    def _build_menus(self) -> None:
        file_menu = self.menuBar().addMenu("&Arquivo")
        edit_menu = self.menuBar().addMenu("&Editar")
        data_menu = self.menuBar().addMenu("&Dados")
        panel_menu = self.menuBar().addMenu("&Painel")
        view_menu = self.menuBar().addMenu("&Visualizar")
        key = QKeySequence.StandardKey
        for menu, text, slot, shortcut in (
            (file_menu, "&Novo projeto", self.new_project, key.New),
            (file_menu, "Abrir &CSV…", self.choose_csv, key.Open),
            (file_menu, "Abrir &projeto…", self.choose_project, "Ctrl+Shift+O"),
            (file_menu, "&Salvar", self.save, key.Save),
            (file_menu, "Salvar &como…", self.save_as, "Ctrl+Shift+S"),
            (file_menu, "&Exportar figura…", self.choose_export, "Ctrl+E"),
            (file_menu, "Exportar script P&ython…", self.choose_script, None),
            (file_menu, "Salvar como &template…", self.choose_save_template, None),
            (file_menu, "Aplicar te&mplate…", self.choose_template, None),
            (file_menu, "Sai&r", self.close, key.Quit),
            (edit_menu, "&Desfazer", self.undo, key.Undo),
            (edit_menu, "&Refazer", self.redo, "Ctrl+Y"),
            (edit_menu, "Propriedades da &camada", lambda: self.show_inspector(0), "Ctrl+1"),
            (edit_menu, "Propriedades do &painel", lambda: self.show_inspector(1), "Ctrl+2"),
            (edit_menu, "Propriedades da &figura", lambda: self.show_inspector(2), "Ctrl+3"),
            (
                edit_menu,
                "Propriedades da &legenda",
                lambda: self.show_inspector(3),
                "Ctrl+4",
            ),
            (data_menu, "Nova &transformação…", self.choose_transform, "Ctrl+T"),
            (data_menu, "Remover trans&formação…", self.choose_transform_removal, None),
            (data_menu, "Definir &unidade da coluna…", self.choose_unit, None),
            (data_menu, "&Localizar arquivo da fonte…", self.choose_relocation, None),
            (data_menu, "&Opções de importação da fonte…", self.choose_options, None),
            (data_menu, "&Remover fonte", self.choose_removal, None),
            (panel_menu, "&Copiar para…", self.choose_copy_target, None),
            (panel_menu, "&Remapear colunas…", self.choose_remap, None),
            (
                panel_menu,
                "Re&plicar por valores de uma coluna…",
                self.choose_replication,
                None,
            ),
            (panel_menu, "Mover &antes", lambda: self.move_panel(-1), None),
            (panel_menu, "Mover &depois", lambda: self.move_panel(1), None),
            (panel_menu, "&Esvaziar", self.clear_panel, None),
        ):
            action = QAction(text, self)
            if shortcut is not None:
                action.setShortcut(QKeySequence(shortcut))
            action.triggered.connect(lambda _=False, s=slot: s())
            menu.addAction(action)
        self._build_view_controls(view_menu)

    def _build_view_controls(self, view_menu) -> None:
        """View mode and collapsible panels: in the menu and as icons at the menu bar corner."""
        corner = QToolBar(self.menuBar(), iconSize=QSize(18, 18))  # parented, or Python drops it
        group = QActionGroup(self)
        self.view_actions: dict[str, QAction] = {}
        for mode, name, text, shortcut in (
            ("graph", "graph", "Gráfico", "F5"),
            ("data", "data", "Dados", "F6"),
            ("split", "split", "Lado a lado", "F7"),
        ):
            action = QAction(icon(name), text, self, checkable=True)
            action.setShortcut(QKeySequence(shortcut))
            action.setToolTip(f"{text} ({shortcut})")
            action.triggered.connect(lambda _=False, m=mode: self.set_view(m))
            group.addAction(action)
            self.view_actions[mode] = action
        self.view_actions["graph"].setChecked(True)
        self.panel_toggles: dict[str, QAction] = {}
        for key, name, text, shortcut in (
            ("data", "panel_left", "Fonte de dados", "F8"),
            ("layers", "panel_bottom", "Camadas e avisos", "F4"),
            ("properties", "panel_right", "Propriedades", "F9"),
        ):
            action = QAction(icon(name), text, self, checkable=True, checked=True)
            action.setShortcut(QKeySequence(shortcut))
            action.setToolTip(f"Mostrar ou recolher: {text} ({shortcut})")
            action.toggled.connect(lambda _: self._apply_layout())
            self.panel_toggles[key] = action
        for actions in (self.view_actions, self.panel_toggles):
            for action in actions.values():
                view_menu.addAction(action)
                corner.addAction(action)
            view_menu.addSeparator()
            corner.addSeparator()
        self.menuBar().setCornerWidget(corner, Qt.Corner.TopRightCorner)

    def set_view(self, mode: str) -> None:
        """Figure only, table only (using the whole window) or both side by side."""
        self.view_actions[mode].setChecked(True)
        self._apply_layout()
        if mode == "split":
            self.center.setSizes([600, 400])
        if mode != "graph" and self.table_view.currentIndex().isValid():
            self.table_view.scrollTo(
                self.table_view.currentIndex(), QAbstractItemView.ScrollHint.PositionAtCenter
            )

    def _apply_layout(self) -> None:
        mode = next(m for m, action in self.view_actions.items() if action.isChecked())
        shown = {key: action.isChecked() for key, action in self.panel_toggles.items()}
        self.graph_area.setVisible(mode != "data")
        self.table_view.setVisible(mode != "graph")
        self.data_panel.setVisible(shown["data"])
        self.inspectors.setVisible(mode != "data" and shown["properties"])
        self.bottom.setVisible(mode != "data" and shown["layers"])

    def show_messages(self) -> None:
        self.panel_toggles["layers"].setChecked(True)
        self.bottom.setCurrentWidget(self.messages)

    def show_inspector(self, index: int) -> None:
        if self.view_actions["data"].isChecked():
            self.set_view("graph")
        self.panel_toggles["properties"].setChecked(True)
        self.inspectors.setCurrentIndex(index)
        self.inspectors.currentWidget().widget().setFocus()
        self.inspectors.currentWidget().widget().focusNextChild()  # first field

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
        self.raw = {
            s.id: self._cache[cache_key(s)]
            for s in self.project.sources
            if cache_key(s) in self._cache
        }
        self.derive()
        self._show_project(self.layer_list.currentRow(), self.source_combo.currentData())
        self.setWindowModified(state != self._saved)
        self.refresh()

    def _show_project(self, row: int, source_id: str | None = None) -> None:
        if source_id not in (s.id for s in self.project.sources):
            source_id = None
        self._fill_sources(source_id)
        self._fill_panels()
        self.figure_inspector.set_figure(self.project.figure)
        self.show_panel_values()
        count = len(self.panel.layers)
        self._fill_layers(min(max(row, 0), count - 1))

    def _panel_edited(self) -> None:
        item = self.panel_list.item(self.panel_index)
        title = f" — {self.panel.title}" if self.panel.title else ""
        item.setText(f"{self.panel_index + 1}{title}")
        self.mark_changed()

    def _restyled(self) -> None:
        self._select_layer(self.layer_list.currentRow())
        self.mark_changed(commit=True)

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
        lines = (
            self._load_messages
            + self._transform_messages
            + [
                f"{'Erro' if d.level == 'error' else 'Aviso'}: {d.message}"
                for d in self._diagnostics
            ]
        )
        self.messages.setPlainText("\n".join(lines))
        self.bottom.setTabText(self.bottom.indexOf(self.messages), f"Avisos ({len(lines)})")
        rows = sum(len(t) for t in self.tables.values())
        self.statusBar().showMessage(f"{rows} linha(s) carregada(s) · {len(lines)} aviso(s)")

    def _units(self) -> dict[str, dict[str, str]]:
        return self._table_units

    def messages_text(self) -> str:
        return self.messages.toPlainText()

    # project

    def _reload_all(self) -> None:
        name = self.project_path.name if self.project_path else "Sem título"
        self.setWindowTitle(f"{name}[*] — Scientific Plot Studio")
        self._cache = {
            cache_key(s): self.raw[s.id] for s in self.project.sources if s.id in self.raw
        }
        self.derive()
        self._commit_timer.stop()
        self._saved = self._snapshot()
        self._history = History(self._saved)
        self.panel_index = 0
        self._show_project(0)
        self.setWindowModified(False)
        self.refresh()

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


def _ordered_list(reordered) -> QListWidget:
    """List that can be reordered by drag and drop."""
    widget = QListWidget(dragDropMode=QAbstractItemView.DragDropMode.InternalMove)
    widget.setContextMenuPolicy(Qt.ContextMenuPolicy.ActionsContextMenu)
    # deferred: rebuilding the list while Qt is still moving its rows is not safe
    widget.model().rowsMoved.connect(lambda *_: QTimer.singleShot(0, reordered))
    return widget


def _context_actions(widget: QListWidget, entries) -> None:
    for text, slot, shortcut in entries:
        action = QAction(text, widget)
        if shortcut:
            action.setShortcut(QKeySequence(shortcut))
            action.setShortcutContext(Qt.ShortcutContext.WidgetShortcut)
        action.triggered.connect(lambda _=False, s=slot: s())
        widget.addAction(action)
