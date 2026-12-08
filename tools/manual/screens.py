"""Synthetic example data, annotated screenshots and example figures used by the manual.

Everything comes from the real program: the window is driven as a user would and photographed.
"""

import math
import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_SCALE_FACTOR", "2")  # sharp text when the picture is printed

from PySide6.QtCore import QPoint, QRect, Qt  # noqa: E402
from PySide6.QtGui import QColor, QFont, QPainter, QPen  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from scientific_plot_studio.data import load_data, read_table, sniff  # noqa: E402
from scientific_plot_studio.models import (  # noqa: E402
    DataSource,
    FigureSpec,
    FilterSpec,
    ImportOptions,
    LayerSpec,
    PanelSpec,
    Project,
    StatSpec,
)
from scientific_plot_studio.rendering import export_figure  # noqa: E402
from scientific_plot_studio.ui import theme  # noqa: E402

MARK = "#d9480f"
HOURS = range(24)


# example data (synthetic)


def _sun(hour: int) -> float:
    return max(0.0, math.sin((hour - 6) / 12 * math.pi))


def _number(value: float) -> str:
    return f"{value:.4f}".replace(".", ",")


def _write(path: Path, header: list[str], rows: list[list[str]]) -> None:
    text = "\n".join(";".join(row) for row in [header, *rows])
    path.write_text(text + "\n", encoding="utf-8-sig")


def example_data(folder: Path) -> dict[str, Path]:
    folder.mkdir(parents=True, exist_ok=True)
    paths = {name: folder / f"{name}.csv" for name in ("tensoes", "barras", "energia")}

    def voltage(bus: int, hour: int) -> float:
        evening = math.exp(-(((hour - 20) / 2.2) ** 2))
        return 0.985 + 0.004 * bus + (0.030 + 0.008 * bus) * _sun(hour) - 0.030 * evening

    _write(
        paths["tensoes"],
        ["hora", "PV1", "PV2", "PV3"],
        [[str(h), *(_number(voltage(b, h)) for b in (1, 2, 3))] for h in HOURS],
    )
    _write(
        paths["barras"],
        ["hora", "pv", "v_max", "v_min"],
        [
            [str(h), f"PV{b}", _number(voltage(b, h) + 0.004), _number(voltage(b, h) - 0.006)]
            for h in HOURS
            for b in (1, 2, 3, 4)
        ],
    )
    rows = []
    for h in HOURS:
        generation = 480 * _sun(h)
        load = 190 + 110 * math.exp(-(((h - 19) / 3) ** 2)) + 40 * math.exp(-(((h - 8) / 2) ** 2))
        rows.append([str(h), _number(generation), _number(load)])
    _write(paths["energia"], ["hora", "geracao_kw", "carga_kw"], rows)
    return paths


# screenshots


def callouts(picture, window, targets) -> None:
    """Numbered frames over widgets (or rectangles in window coordinates)."""
    painter = QPainter(picture)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    for number, target in enumerate(targets, start=1):
        if not isinstance(target, QRect):
            target = QRect(target.mapTo(window, QPoint(0, 0)), target.size())
        frame = target.adjusted(1, 1, -2, -2)
        painter.setPen(QPen(QColor(MARK), 2))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(frame, 4, 4)
        badge = QRect(0, 0, 22, 22)
        badge.moveCenter(
            QPoint(
                min(max(frame.right() - 4, 12), window.width() - 12),
                min(max(frame.top() + 4, 12), window.height() - 12),
            )
        )
        painter.setPen(QPen(QColor("white"), 1.5))
        painter.setBrush(QColor(MARK))
        painter.drawEllipse(badge)
        font = QFont("Noto Sans")
        font.setPixelSize(13)
        font.setBold(True)
        painter.setFont(font)
        painter.drawText(badge, Qt.AlignmentFlag.AlignCenter, str(number))
    painter.end()


class Studio:
    """The real window, driven by the same widgets the user clicks."""

    def __init__(self, shots: Path):
        self.app = QApplication.instance() or QApplication([])
        theme.apply(self.app, "light")
        from scientific_plot_studio.ui.main_window import MainWindow

        self.window = MainWindow()
        self.window.confirm_discard = lambda: True
        self.window.resize(1100, 800)  # tall enough to show the whole data panel
        self.window.show()
        self.shots = shots
        shots.mkdir(parents=True, exist_ok=True)
        self.settle()

    def settle(self) -> None:
        for _ in range(4):
            self.app.processEvents()
        self.window.refresh()
        for _ in range(4):
            self.app.processEvents()

    def shot(self, name: str, marks=(), widget=None, crop: QRect | None = None) -> None:
        if widget is None:
            self.settle()
            widget = self.window
        else:
            widget.show()
            for _ in range(4):
                self.app.processEvents()
        picture = widget.grab()
        if marks:
            callouts(picture, widget, marks)
        if crop is not None:
            ratio = picture.devicePixelRatio()
            picture = picture.copy(
                QRect(
                    int(crop.x() * ratio),
                    int(crop.y() * ratio),
                    int(crop.width() * ratio),
                    int(crop.height() * ratio),
                )
            )
        picture.save(str(self.shots / f"{name}.png"))

    def rect(self, widget) -> QRect:
        return QRect(widget.mapTo(self.window, QPoint(0, 0)), widget.size())

    def add_csv(self, path: Path) -> None:
        options, _ = sniff(path)
        self.window.add_source(path, options, read_table(path, options))

    def add(self, x: str, *columns: str, kind: str = "line") -> None:
        window = self.window
        window.x_combo.setCurrentIndex(window.x_combo.findData(x))
        for row in range(window.columns.count()):
            item = window.columns.item(row)
            item.setSelected(item.data(Qt.ItemDataRole.UserRole) in columns)
        window.kind_combo.setCurrentIndex(window.kind_combo.findData(kind))
        window.add_button.click()


def window_shots(data: dict[str, Path], shots: Path) -> None:
    from scientific_plot_studio.ui.calc_dialog import CalcDialog
    from scientific_plot_studio.ui.import_dialog import ImportDialog
    from scientific_plot_studio.ui.stat_dialog import StatDialog

    studio = Studio(shots)
    window = studio.window
    studio.shot("vazio")

    dialog = ImportDialog(data["tensoes"], window)
    dialog.resize(900, 560)
    studio.shot("importar", (dialog.sep, dialog.info, dialog.preview, dialog.ok_button), dialog)
    dialog.close()

    studio.add_csv(data["tensoes"])
    studio.settle()
    window.x_combo.setCurrentIndex(window.x_combo.findData("hora"))
    for row in (1, 2, 3):
        window.columns.item(row).setSelected(True)
    studio.shot(
        "escolher",
        (window.source_combo, window.x_combo, window.columns, window.kind_combo, window.add_button),
    )

    window.add_button.click()
    studio.shot("linhas")

    window.kind_combo.setCurrentIndex(window.kind_combo.findData("hline"))
    window.add_button.click()
    inspector = window.layer_inspector
    inspector.value.setText("1,05")
    inspector.label.setText("Limite 1,05 pu")
    window.show_inspector(0)
    studio.shot("referencia", (inspector.label, inspector.value, window.layer_list))

    window.show_inspector(1)
    panel = window.panel_inspector
    panel.title.setText("Tensão nas barras (dados fictícios)")
    panel.axis.setCurrentIndex(panel.axis.findData("y_axis"))
    panel.label.setText("Tensão (pu)")
    panel.minimum.setText("0,94")
    panel.maximum.setText("1,08")
    panel.decimals.setValue(2)
    panel.axis.setCurrentIndex(panel.axis.findData("x_axis"))
    panel.label.setText("Hora")
    panel.axis.setCurrentIndex(panel.axis.findData("y_axis"))
    studio.shot("painel", (window.inspectors.tabBar(), panel.axis, panel.label, panel.minimum))

    studio.shot(
        "janela",
        (
            window.main_toolbar,
            window.docks["data"],
            window.preview,
            window.docks["properties"],
            window.docks["layers"],
            window.statusBar(),
        ),
    )

    window.layer_list.setCurrentRow(0)
    window.show_inspector(0)
    studio.shot("camada", crop=studio.rect(window.docks["properties"]))

    window.show_inspector(3)
    studio.shot("legenda", crop=studio.rect(window.docks["properties"]))
    window.show_inspector(2)
    studio.shot("figura", crop=studio.rect(window.docks["properties"]))

    window.set_view("split")
    studio.shot("lado_a_lado")
    window.set_view("graph")

    window.layer_list.setCurrentRow(1)
    window.highlight_selection()
    studio.shot("destaque", (window.layer_list,))
    window.preview.highlight()

    stat = StatDialog(read_table(data["energia"], sniff(data["energia"])[0]).data, window)
    stat.op.setCurrentIndex(stat.op.findData("integral"))
    stat.column.setCurrentIndex(stat.column.findData("geracao_kw"))
    stat.x.setCurrentIndex(stat.x.findData("hora"))
    stat.label.setText("Energia")
    stat.unit.setText("kWh")
    stat.resize(480, 400)
    studio.shot("estatistica", widget=stat)
    stat.close()

    # one layer per value, filters
    window.new_project()
    studio.add_csv(data["barras"])
    studio.settle()
    window.split_combo.setCurrentIndex(window.split_combo.findData("pv"))
    studio.add("hora", "v_max")
    window.layer_list.setCurrentRow(0)
    window.show_inspector(0)
    window.layer_inspector.headers["Filtros"].click()
    window.layer_inspector.headers["Aparência"].click()
    studio.shot("separar", (window.split_combo, window.layer_list, window.layer_inspector))
    window.layer_inspector.headers["Filtros"].click()
    window.layer_inspector.headers["Aparência"].click()

    # calculate: the three steps
    window.new_project()
    studio.add_csv(data["barras"])
    studio.settle()
    source = window.source_combo.currentData()
    studio.shot("botao_calcular", (window.calc_button,))
    calc = CalcDialog(window.tables, window._units(), window._source_names(), window, source)
    calc.resize(780, 560)
    studio.shot("calcular1", widget=calc)
    calc.go_to(1)
    calc.questions.check("v_max", source)
    calc.questions.check("v_min", source)
    studio.shot("calcular2", widget=calc)
    calc.go_to(2)
    studio.shot("calcular3", (calc.before, calc.after, calc.name, calc.draw_button), widget=calc)
    spec = calc.spec()
    calc.close()
    window.save_calc(spec, draw=True)
    studio.settle()
    bar = window.data_panel.verticalScrollBar()
    bar.setValue(bar.maximum())
    studio.shot("envelope", (window.calc_box,))
    bar.setValue(0)
    window.close()


# example figures, straight from the renderer


def figures(data: dict[str, Path], folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    options = ImportOptions(sep=";", decimal=",", encoding="utf-8-sig")
    sources = [DataSource(id=name, path=str(path), options=options) for name, path in data.items()]
    tables, units, _ = load_data(Project(sources=sources))

    def layer(kind: str, source: str = "", x: str = "", y: str = "", **more) -> LayerSpec:
        more.setdefault("id", f"{kind}{len(layer_ids)}")
        layer_ids.append(more["id"])
        return LayerSpec(kind=kind, source=source, x=x, y=y, **more)

    layer_ids: list[str] = []

    def energy(kind: str, y: str, **more) -> LayerSpec:
        return layer(kind, "energia", "hora", y, **more)

    def draw(name: str, panels, width=3.2, height=2.2, **more) -> None:
        for number, panel in enumerate(panels, start=1):
            panel.id = f"p{number}"
        figure = FigureSpec(
            width_in=width, height_in=height, panels=panels, font_size=8.0, dpi=250, **more
        )
        export_figure(figure, tables, folder / f"{name}.png", units=units, overwrite=True)

    gen = {"label": "Geração", "color": "#e69f00"}
    load = {"label": "Carga", "color": "#0072b2"}
    both = lambda kind: [energy(kind, "geracao_kw", **gen), energy(kind, "carga_kw", **load)]  # noqa: E731

    draw("t_linha", [PanelSpec(title="Linha", layers=both("line"))])
    draw("t_degraus", [PanelSpec(title="Degraus", layers=both("step"))])
    draw(
        "t_dispersao",
        [
            PanelSpec(
                title="Dispersão",
                layers=[
                    energy("scatter", "geracao_kw", marker="o", **gen),
                    energy("scatter", "carga_kw", marker="s", **load),
                ],
            )
        ],
    )
    draw("t_barras", [PanelSpec(title="Barras lado a lado", layers=both("bar"))])
    draw(
        "t_empilhadas",
        [
            PanelSpec(
                title="Barras empilhadas",
                layers=[
                    energy("bar", "carga_kw", stack="a", **load),
                    energy("bar", "geracao_kw", stack="a", **gen),
                ],
            )
        ],
    )
    draw(
        "t_area",
        [
            PanelSpec(
                title="Área entre curvas",
                legend_location="upper left",
                layers=[
                    energy(
                        "area",
                        "geracao_kw",
                        y2="carga_kw",
                        label="Entre geração e carga",
                        color="#009e73",
                        alpha=0.35,
                    ),
                    *both("line"),
                ],
            )
        ],
    )
    draw(
        "t_hachura",
        [
            PanelSpec(
                title="Hachura só acima do limite",
                layers=[
                    energy(
                        "area",
                        "geracao_kw",
                        baseline=300.0,
                        condition="greater",
                        interpolate=True,
                        hatch="////",
                        color="#d55e00",
                        alpha=0.4,
                        label="Excedente",
                    ),
                    energy("line", "geracao_kw", **gen),
                    layer("hline", value=300.0, label="Limite", color="#c0392b", linestyle="--"),
                ],
            )
        ],
    )
    draw(
        "t_referencias",
        [
            PanelSpec(
                title="Referências, faixas e retângulo",
                layers=[
                    energy("line", "carga_kw", **load),
                    layer(
                        "hline", value=250.0, label="Referência", color="#c0392b", linestyle="--"
                    ),
                    layer("vline", value=12.0, label="Meio-dia", color="#555555", linestyle=":"),
                    layer(
                        "vspan", value=18.0, value2=21.0, label="Ponta", color="#d55e00", alpha=0.2
                    ),
                    layer(
                        "rect",
                        value=5.0,
                        value2=10.0,
                        y_start=170.0,
                        y_end=260.0,
                        color="#2c3e50",
                        fill=False,
                    ),
                ],
            )
        ],
    )
    draw(
        "t_estatisticas",
        [
            PanelSpec(
                title="Anotação com estatísticas",
                legend=False,
                layers=[
                    energy("line", "geracao_kw", **gen),
                    layer(
                        "text",
                        "energia",
                        value=0.03,
                        value2=0.95,
                        monospace=True,
                        color="#000000",
                        stats=[
                            StatSpec(
                                op="max", column="geracao_kw", label="Pico", unit="kW", decimals=0
                            ),
                            StatSpec(
                                op="integral",
                                column="geracao_kw",
                                x="hora",
                                label="Energia",
                                unit="kWh",
                                decimals=0,
                            ),
                        ],
                    ),
                ],
            )
        ],
    )
    draw(
        "t_zoom",
        [
            PanelSpec(
                title="Caixa de zoom",
                legend=False,
                layers=[
                    *both("line"),
                    layer(
                        "zoom",
                        value=17.0,
                        value2=21.0,
                        y_start=150.0,
                        y_end=320.0,
                        color="#555555",
                        box=[0.12, 0.56, 0.36, 0.36],
                    ),
                ],
            )
        ],
    )
    draw(
        "t_eixo_direito",
        [
            PanelSpec(
                title="Dois eixos Y",
                legend_location="upper left",
                layers=[
                    energy("line", "geracao_kw", **gen),
                    layer(
                        "line",
                        "tensoes",
                        "hora",
                        "PV3",
                        axis="right",
                        label="Tensão PV3",
                        color="#cc79a7",
                        linestyle="--",
                    ),
                ],
            )
        ],
    )
    panels = []
    for number, bus in enumerate(("PV1", "PV2", "PV3", "PV4"), start=1):
        rules = [FilterSpec("pv", "==", bus)]
        panels.append(
            PanelSpec(
                title=f"pv {bus}",
                layers=[
                    layer(
                        "area",
                        "barras",
                        "hora",
                        "v_max",
                        y2="v_min",
                        filters=rules,
                        label="Faixa",
                        color="#0072b2",
                        alpha=0.35,
                    ),
                    layer("hline", value=1.05, label="1,05 pu", color="#c0392b", linestyle="--"),
                ],
                legend=number == 1,
            )
        )
    draw("paineis", panels, width=6.4, height=3.8, rows=2, cols=2, share_x=True, share_y=True)
