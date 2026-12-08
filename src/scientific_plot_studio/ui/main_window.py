"""Window shell: layout, menus, preview refresh and undo. Actions live in the *_actions modules."""

import json
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

import pandas as pd
from matplotlib.backends.backend_qtagg import NavigationToolbar2QT
from PySide6.QtCore import QSettings, QSize, Qt, QTimer
from PySide6.QtGui import QAction, QActionGroup, QKeySequence
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QDockWidget,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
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
from . import theme
from .canvas import PreviewCanvas
from .drop_zones import DropZones
from .explorer import ColumnList
from .fields import KINDS
from .figure_inspectors import FigureInspector, PanelInspector
from .file_actions import FileActions
from .icons import retint, set_icon
from .interaction import CanvasInteraction
from .layer_actions import LayerActions
from .layer_inspector import LayerInspector
from .legend_inspector import LegendInspector
from .panel_actions import PanelActions
from .source_actions import SourceActions, cache_key
from .transform_actions import TransformActions
from .widgets import combo, search_combo

ID = Qt.ItemDataRole.UserRole
LAYOUT_VERSION = 2
BOTTOM_HEIGHT = 145  # layers and warnings, without the dock title  # of the saved dock arrangement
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
        self._restore_layout()

    # construction

    def _build_widgets(self) -> None:
        self.source_combo = search_combo()
        self.source_combo.currentIndexChanged.connect(self._show_source)
        self.columns = ColumnList(selectionMode=QAbstractItemView.SelectionMode.ExtendedSelection)
        self.columns.setDragEnabled(True)
        self.column_search = QLineEdit(placeholderText="Procurar coluna", clearButtonEnabled=True)
        self.column_search.textChanged.connect(lambda _: self.filter_columns())
        self.source_summary = QLabel(objectName="hint")
        for text, slot in (
            ("Usar como eixo X", lambda: self.drop_columns("x", self.chosen_columns())),
            (
                "Adicionar ao eixo Y esquerdo",
                lambda: self.drop_columns("left", self.chosen_columns()),
            ),
            (
                "Adicionar ao eixo Y direito",
                lambda: self.drop_columns("right", self.chosen_columns()),
            ),
            ("Definir unidade…", self.choose_unit),
        ):
            action = QAction(text, self.columns)
            action.triggered.connect(lambda _=False, s=slot: s())
            self.columns.addAction(action)
        self.x_combo = search_combo()
        self.kind_combo = combo(KINDS)
        self.split_combo = search_combo()
        self.split_combo.setToolTip(
            "Cria uma camada para cada valor desta coluna, já filtrada e com o nome do valor"
        )
        self.add_button = QPushButton("Adicionar &camada(s)")
        self.add_button.clicked.connect(lambda: self.add_layers())
        explorer = _column(
            _label("Fo&nte de dados", self.source_combo),
            self.source_combo,
            self.source_summary,
            _label("Eixo &X", self.x_combo),
            self.x_combo,
            _label("Colunas &Y (uma ou várias)", self.columns),
            self.column_search,
            self.columns,
            _label("Tipo", self.kind_combo),
            self.kind_combo,
            _label("Sepa&rar por (uma camada por valor)", self.split_combo),
            self.split_combo,
            self.add_button,
        )
        self._build_calculations(explorer)
        # scrolls on short screens instead of forcing the window to be tall
        self.data_panel = QScrollArea(widget=explorer, widgetResizable=True)
        self.data_panel.setFrameShape(QFrame.Shape.NoFrame)
        self.data_panel.setMinimumWidth(explorer.minimumSizeHint().width())

        self.preview = PreviewCanvas()
        self.preview.open_button.clicked.connect(lambda: self.choose_csv())
        self.navigation = NavigationBar(self.preview.canvas, self)
        self.navigation.hide()
        self.drop_zones = DropZones(self.columns, self.drop_columns)
        self.drop_zones.hide()
        self.columns.zones = self.drop_zones
        self.graph_area = _column(self.drop_zones, self.preview)
        self.graph_area.layout().setContentsMargins(0, 0, 0, 0)
        self.graph_area.layout().setSpacing(0)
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
            button = QToolButton(autoRaise=True, iconSize=QSize(16, 16))
            set_icon(button, name)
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
        for listing in (self.columns, self.panel_list, self.layer_list):
            listing.setMinimumHeight(48)  # small screens: the lists give up room first
        self.columns.setMinimumHeight(110)  # the data panel scrolls; keep the columns readable
        self.messages = QPlainTextEdit(readOnly=True)
        self.bottom = QTabWidget()
        lists = QSplitter(Qt.Orientation.Horizontal)
        for top, listing in (
            (_label("Pa&inéis", self.panel_list), self.panel_list),
            (header, self.layer_list),
        ):
            column = _column(top, listing)
            column.layout().setContentsMargins(4, 0, 4, 2)  # a short area: rows matter
            column.layout().setSpacing(0)
            lists.addWidget(column)
        lists.setSizes([200, 1000])
        self.bottom.addTab(lists, "Camadas")
        self.bottom.addTab(self.messages, "Avisos")

        self.docks: dict[str, QDockWidget] = {}
        for key, title, body in (
            ("data", "Dados", self.data_panel),
            ("properties", "Propriedades", self.inspectors),
            ("layers", "Camadas e avisos", self.bottom),
        ):
            dock = QDockWidget(title, self, objectName=f"dock_{key}")
            # closed with the toolbar buttons, which stay in step with what is on screen
            dock.setFeatures(
                QDockWidget.DockWidgetFeature.DockWidgetMovable
                | QDockWidget.DockWidgetFeature.DockWidgetFloatable
            )
            dock.setWidget(body)
            self.docks[key] = dock
        self.center.setHandleWidth(1)
        lists.setHandleWidth(1)
        self.setCentralWidget(self.center)
        self._place_docks()
        self._build_status_bar()

    def _build_calculations(self, explorer: QWidget) -> None:
        """Button right below the source; the list of what was calculated at the end."""
        self.calc_button = QPushButton("+ Calcular…")
        self.calc_button.setToolTip("Envelope, somas, diferenças, energia… (Ctrl+T)")
        self.calc_button.clicked.connect(lambda _=False: self.choose_transform())
        layout = explorer.layout()
        layout.insertWidget(layout.indexOf(self.source_summary) + 1, self.calc_button)
        self.calc_list = QListWidget(minimumHeight=48, maximumHeight=130)
        self.calc_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.calc_list.itemActivated.connect(
            lambda item: self.edit_calc(item.data(Qt.ItemDataRole.UserRole))
        )
        _context_actions(
            self.calc_list,
            (("Remover cálculo", lambda: self._with_calc(self.remove_transform), "Delete"),),
        )
        buttons = QHBoxLayout()
        buttons.setContentsMargins(0, 0, 0, 0)
        buttons.addWidget(_label("Cálculos do projeto", self.calc_list))
        buttons.addStretch()
        self.calc_edit_button, self.calc_remove_button = (
            QToolButton(autoRaise=True, iconSize=QSize(16, 16)) for _ in range(2)
        )
        for button, name, text, action in (
            (self.calc_edit_button, "edit", "Editar cálculo (Enter)", "edit_calc"),
            (self.calc_remove_button, "remove", "Remover cálculo (Delete)", "remove_transform"),
        ):
            set_icon(button, name)
            button.setToolTip(text)
            button.setAccessibleName(text)
            button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            button.clicked.connect(lambda _=False, a=action: self._with_calc(getattr(self, a)))
            buttons.addWidget(button)
        self.calc_box = QWidget()
        box = QVBoxLayout(self.calc_box)
        box.setContentsMargins(0, 0, 0, 0)
        box.addLayout(buttons)
        box.addWidget(self.calc_list)
        layout.addWidget(self.calc_box)
        self.calc_box.hide()

    def _with_calc(self, action) -> None:
        if item := self.calc_list.currentItem():
            action(item.data(Qt.ItemDataRole.UserRole))

    def _place_docks(self) -> None:
        area = Qt.DockWidgetArea
        for key, where in (
            ("data", area.LeftDockWidgetArea),
            ("properties", area.RightDockWidgetArea),
            ("layers", area.BottomDockWidgetArea),
        ):
            self.docks[key].setFloating(False)
            self.addDockWidget(where, self.docks[key])
        self.resizeDocks(
            [self.docks["data"], self.docks["properties"]], [230, 320], Qt.Orientation.Horizontal
        )
        bottom = self.docks["layers"]
        title = bottom.sizeHint().height() - bottom.widget().sizeHint().height()  # varies by font
        self.resizeDocks([bottom], [BOTTOM_HEIGHT + title], Qt.Orientation.Vertical)

    def restore_default_layout(self) -> None:
        self._focus_return = None
        self.focus_action.setChecked(False)
        for action in self.panel_toggles.values():
            action.setChecked(True)
        self._place_docks()
        self.set_view("graph")

    def toggle_focus(self, focused: bool) -> None:
        """Only the figure; leaving brings back the panels that were open."""
        if focused:
            self._focus_return = {k: a.isChecked() for k, a in self.panel_toggles.items()}
            for action in self.panel_toggles.values():
                action.setChecked(False)
        elif self._focus_return:
            for key, shown in self._focus_return.items():
                self.panel_toggles[key].setChecked(shown)

    def _save_layout(self) -> None:
        if not QApplication.organizationName():  # tests leave no trace in the user's settings
            return
        settings = QSettings()
        settings.setValue("geometry", self.saveGeometry())
        settings.setValue("docks", self.saveState(LAYOUT_VERSION))
        shown = self._focus_return if self.focus_action.isChecked() else None
        for key, action in self.panel_toggles.items():
            settings.setValue(f"panel/{key}", shown[key] if shown else action.isChecked())

    def _restore_layout(self) -> None:
        if not QApplication.organizationName():
            return
        settings = QSettings()
        if geometry := settings.value("geometry"):
            self.restoreGeometry(geometry)
        if state := settings.value("docks"):
            self.restoreState(state, LAYOUT_VERSION)
        for key, action in self.panel_toggles.items():
            action.setChecked(settings.value(f"panel/{key}", True, type=bool))
        self._apply_layout()

    def _build_menus(self) -> None:
        file_menu = self.menuBar().addMenu("&Arquivo")
        edit_menu = self.menuBar().addMenu("&Editar")
        data_menu = self.menuBar().addMenu("&Dados")
        graph_menu = self.menuBar().addMenu("&Gráfico")
        view_menu = self.menuBar().addMenu("&Visualizar")
        help_menu = self.menuBar().addMenu("A&juda")
        panel_menu = QMenu("&Painel", self)
        key = QKeySequence.StandardKey
        self.menu_actions: dict[str, QAction] = {}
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
            (data_menu, "&Calcular…", self.choose_transform, "Ctrl+T"),
            (data_menu, "Remover cálcul&o…", self.choose_transform_removal, None),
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
            self.menu_actions[text.replace("&", "").rstrip("…")] = action
        for text, slot in (
            ("Adicionar &camada(s)", self.add_layers),
            ("Criar caixa de &zoom", self.add_zoom_box),
            (None, None),
            ("&Duplicar camada", self.duplicate_layer),
            ("&Remover camada", self.remove_layer),
            ("Mover camada para c&ima", lambda: self.move_layer(-1)),
            ("Mover camada para &baixo", lambda: self.move_layer(1)),
            ("Cop&iar estilo", self.copy_style),
            ("Co&lar estilo", self.paste_style),
            (None, None),
        ):
            if text is None:
                graph_menu.addSeparator()
                continue
            # no shortcuts here: they belong to the layer list, and twice would be ambiguous
            graph_menu.addAction(text).triggered.connect(lambda _=False, s=slot: s())
        graph_menu.addMenu(panel_menu)
        help_menu.addAction("&Atalhos de teclado").triggered.connect(
            lambda _=False: self.show_help()
        )
        help_menu.addAction("&Sobre").triggered.connect(lambda _=False: self.show_about())
        self._build_toolbar()
        self._build_view_controls(view_menu)

    def _build_toolbar(self) -> None:
        """Frequent actions, grouped; everything here is also in the menus."""
        bar = QToolBar("Ferramentas", iconSize=QSize(18, 18), movable=False)
        bar.setContextMenuPolicy(Qt.ContextMenuPolicy.PreventContextMenu)
        self.addToolBar(bar)
        self.main_toolbar = bar

        def add(action: QAction, name: str, tip: str = "") -> None:
            set_icon(action, name)
            keys = action.shortcut().toString(QKeySequence.SequenceFormat.NativeText)
            tip = tip or action.text().replace("&", "").rstrip("…")
            action.setToolTip(f"{tip} ({keys})" if keys else tip)
            bar.addAction(action)

        for names in (
            (("Abrir CSV", "open"), ("Abrir projeto", "project"), ("Salvar", "save")),
            (("Desfazer", "undo"), ("Refazer", "redo")),
        ):
            for text, name in names:
                add(self.menu_actions[text], name)
            bar.addSeparator()
        # the very actions of the Matplotlib bar, so pan and zoom stay checkable and in sync
        for callback, name, tip in (
            ("home", "home", NAVIGATION_TIPS["Home"]),
            ("back", "back", NAVIGATION_TIPS["Back"]),
            ("forward", "forward", NAVIGATION_TIPS["Forward"]),
            ("pan", "pan", NAVIGATION_TIPS["Pan"]),
            ("zoom", "zoom", NAVIGATION_TIPS["Zoom"]),
        ):
            action = self.navigation._actions[callback]
            action.setText(tip)
            add(action, name, tip)
        zoom_box = QAction("Criar caixa de zoom", self)
        zoom_box.triggered.connect(lambda _=False: self.add_zoom_box())
        add(zoom_box, "zoom_box", "Criar caixa de zoom a partir da região ampliada com a lupa")
        bar.addSeparator()
        add(self.menu_actions["Exportar figura"], "export")
        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        bar.addWidget(spacer)

    def _build_view_controls(self, view_menu) -> None:
        """View mode and collapsible panels: in the menu and at the end of the toolbar."""
        group = QActionGroup(self)
        self.view_actions: dict[str, QAction] = {}
        for mode, name, text, shortcut in (
            ("graph", "graph", "Gráfico", "F5"),
            ("data", "data", "Dados", "F6"),
            ("split", "split", "Lado a lado", "F7"),
        ):
            action = QAction(text, self, checkable=True)
            set_icon(action, name)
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
            action = QAction(text, self, checkable=True, checked=True)
            set_icon(action, name)
            action.setShortcut(QKeySequence(shortcut))
            action.setToolTip(f"Mostrar ou recolher: {text} ({shortcut})")
            action.toggled.connect(lambda _: self._apply_layout())
            self.panel_toggles[key] = action
        for actions in (self.view_actions, self.panel_toggles):
            for action in actions.values():
                view_menu.addAction(action)
                self.main_toolbar.addAction(action)
            view_menu.addSeparator()
            self.main_toolbar.addSeparator()

        navigate = view_menu.addMenu("&Navegar na figura")  # for those without a mouse
        for callback in ("home", "back", "forward", "pan", "zoom"):
            navigate.addAction(self.navigation._actions[callback])

        self._focus_return: dict[str, bool] | None = None
        self.focus_action = view_menu.addAction("Modo de &foco")
        self.focus_action.setCheckable(True)
        self.focus_action.setShortcut(QKeySequence("Ctrl+Shift+F"))
        self.focus_action.toggled.connect(self.toggle_focus)
        view_menu.addAction("&Restaurar layout padrão").triggered.connect(
            lambda _=False: self.restore_default_layout()
        )
        view_menu.addSeparator()
        theme_menu = view_menu.addMenu("&Tema")
        themes = QActionGroup(self)
        self.theme_actions: dict[str, QAction] = {}
        for mode, text in theme.MODES.items():
            action = QAction(text, self, checkable=True)
            action.triggered.connect(lambda _=False, m=mode: self.set_theme(m))
            themes.addAction(action)
            theme_menu.addAction(action)
            self.theme_actions[mode] = action
        self.theme_actions[_saved_theme()].setChecked(True)

    def set_theme(self, mode: str) -> None:
        """Colours of the interface only; the figure keeps its own."""
        theme.apply(QApplication.instance(), mode)
        self.theme_actions[mode].setChecked(True)
        retint(self)
        self.layer_inspector.draw_samples()
        self.columns.viewport().update()
        if QApplication.organizationName():  # tests leave no trace in the user's settings
            QSettings().setValue("theme", mode)

    def _build_status_bar(self) -> None:
        self.status_position = QLabel()
        self.status_rows = QLabel()
        self.status_zoom = QLabel()
        for label in (self.status_position, self.status_rows, self.status_zoom):
            self.statusBar().addPermanentWidget(label)
        self.navigation.set_message = self.status_position.setText  # coordinates under the mouse

    def chosen_columns(self) -> list[str]:
        return [item.data(ID) for item in self.columns.selectedItems()]

    def show_help(self) -> None:
        lines = [
            f"{a.text().replace('&', '').rstrip('…')}: "
            f"{a.shortcut().toString(QKeySequence.SequenceFormat.NativeText)}"
            for a in [
                *self.menu_actions.values(),
                *self.view_actions.values(),
                *self.panel_toggles.values(),
                self.focus_action,
            ]
            if not a.shortcut().isEmpty()
        ]
        QMessageBox.information(self, "Atalhos de teclado", "\n".join(lines))

    def show_about(self) -> None:
        try:
            number = version("scientific-plot-studio")
        except PackageNotFoundError:
            number = "?"
        QMessageBox.about(
            self,
            "Sobre",
            f"Scientific Plot Studio {number}\nFiguras científicas a partir de CSV, sem programar.",
        )

    def filter_columns(self) -> None:
        wanted = self.column_search.text().strip().casefold()
        for row in range(self.columns.count()):
            item = self.columns.item(row)
            item.setHidden(wanted not in item.text().casefold())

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
        for key, widget, visible in (
            ("data", self.data_panel, shown["data"]),
            ("properties", self.inspectors, mode != "data" and shown["properties"]),
            ("layers", self.bottom, mode != "data" and shown["layers"]),
        ):
            widget.setVisible(visible)
            self.docks[key].setVisible(visible)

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
        self.status_rows.setText(f"{rows} linha(s) · {len(lines)} aviso(s)")
        invitation = self._invitation()
        self.preview.show_empty(invitation)
        self.status_zoom.setText("" if invitation else f"Prévia {self.preview.scale():.0%}")

    def _invitation(self) -> str:
        """What to do while there is nothing to see; empty once there is a figure."""
        figure = self.project.figure
        if figure.title or len(figure.panels) > 1 or figure.panels[0].layers:
            return ""
        if not self.project.sources:
            return "Nenhum dado carregado.\nAbra um CSV ou arraste o arquivo para a janela."
        return "Escolha o eixo X e as colunas Y\ne clique em Adicionar camada(s)."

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
            self._save_layout()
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


def _saved_theme() -> str:
    saved = QSettings().value("theme", "system") if QApplication.organizationName() else "system"
    return saved if saved in theme.MODES else "system"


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
