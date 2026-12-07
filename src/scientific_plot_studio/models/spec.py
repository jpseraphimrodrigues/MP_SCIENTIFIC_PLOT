"""Declarative figure model. The UI edits it; the renderer and persistence consume it."""

import dataclasses
import math
import types
import typing
from dataclasses import dataclass, field

from matplotlib.colors import is_color_like

SCHEMA_VERSION = 2  # 2: composition (references, stacks, right axis, filters)

DATA_KINDS = ("line", "step", "scatter", "bar", "area")
REFERENCE_KINDS = ("hline", "vline", "hspan", "vspan")
LAYER_KINDS = DATA_KINDS + REFERENCE_KINDS
AXES = ("left", "right")
HATCH_CHARACTERS = "/\\|-+xo.*"
FILTER_OPERATORS = ("==", "!=", "<", "<=", ">", ">=")
CONDITIONS = ("", "greater", "less")
STEP_POSITIONS = ("pre", "mid", "post")
LINE_STYLES = ("-", "--", "-.", ":", "none")
MARKERS = ("", "o", "s", "^", "v", "D", "x", "+", ".", "*")
LEGEND_LOCATIONS = (
    "best",
    "upper left",
    "upper right",
    "lower left",
    "lower right",
    "center",
    "outside right",
    "outside bottom",
)
MAX_PIXELS = 100_000_000
MAX_LAYERS = 500
MAX_SOURCES = 100


class SpecError(ValueError):
    """Invalid project or figure specification (message is shown to the user)."""


@dataclass
class ImportOptions:
    sep: str = ","
    decimal: str = "."
    thousands: str = ""
    encoding: str = "utf-8-sig"
    header_line: int = 1  # 1-based; 0 = file has no header
    skip_after_header: int = 0
    na_values: list[str] = field(default_factory=lambda: ["", "NA", "N/A", "NaN", "nan", "null"])
    date_format: str = ""  # strptime; empty = only unambiguous ISO 8601


@dataclass
class DataSource:
    id: str
    path: str
    options: ImportOptions = field(default_factory=ImportOptions)
    units: dict[str, str] = field(default_factory=dict)
    sha256: str = ""


@dataclass
class FilterSpec:
    column: str
    op: str
    value: str  # interpreted according to the column type


@dataclass
class LayerSpec:
    id: str
    kind: str
    source: str = ""  # references need no data
    x: str = ""
    y: str = ""
    label: str = ""
    visible: bool = True
    in_legend: bool = True
    color: str = ""  # empty = color cycle
    linewidth: float = 1.5
    linestyle: str = "-"
    marker: str = ""
    markersize: float = 4.0
    alpha: float = 1.0
    baseline: float = 0.0  # area and bar
    bar_width: float = 0.8  # fraction of the smallest X spacing
    axis: str = "left"
    zorder: float | None = None  # draw order only; stacking follows the layer list
    y2: str = ""  # area: second curve; empty = baseline
    condition: str = ""  # area: fill only where Y is greater/less than Y2 or baseline
    interpolate: bool = False  # area: extend a conditional fill to the crossings
    step_where: str = "post"
    stack: str = ""  # bars with the same name on the same axis are stacked
    hatch: str = ""
    edgecolor: str = ""
    fill: bool = True
    value: float | None = None  # references
    value2: float | None = None  # bands
    filters: list[FilterSpec] = field(default_factory=list)


@dataclass
class AxisSpec:
    label: str = ""
    min: float | None = None
    max: float | None = None


@dataclass
class PanelSpec:
    id: str = "p1"
    title: str = ""
    x_axis: AxisSpec = field(default_factory=AxisSpec)
    y_axis: AxisSpec = field(default_factory=AxisSpec)
    grid: bool = True
    legend: bool = True
    legend_location: str = "best"
    legend_columns: int = 1
    y2_axis: AxisSpec = field(default_factory=AxisSpec)
    group_bars: bool = True  # side by side; False = overlaid
    layers: list[LayerSpec] = field(default_factory=list)


@dataclass
class FigureSpec:
    title: str = ""
    width_in: float = 7.1
    height_in: float = 4.0
    dpi: int = 300
    panels: list[PanelSpec] = field(default_factory=lambda: [PanelSpec()])


@dataclass
class Project:
    schema_version: int = SCHEMA_VERSION
    sources: list[DataSource] = field(default_factory=list)
    figure: FigureSpec = field(default_factory=FigureSpec)

    def validate(self) -> None:
        _check(self.schema_version == SCHEMA_VERSION, "schema_version não suportada")
        _check(len(self.sources) <= MAX_SOURCES, "fontes demais")
        _unique([s.id for s in self.sources], "fonte")
        for source in self.sources:
            _validate_source(source)
        validate_figure(self.figure)


def validate_figure(figure: FigureSpec) -> None:
    _range(figure.width_in, 0.5, 100, "largura (pol)")
    _range(figure.height_in, 0.5, 100, "altura (pol)")
    _range(figure.dpi, 50, 2400, "DPI")
    _check(
        figure.width_in * figure.height_in * figure.dpi**2 <= MAX_PIXELS,
        "figura grande demais para esse DPI",
    )
    # Subplots are roadmap stage 3; the list already allows them.
    _check(len(figure.panels) == 1, "esta versão suporta exatamente um painel")
    for panel in figure.panels:
        _check(len(panel.layers) <= MAX_LAYERS, "camadas demais")
        _unique([layer.id for layer in panel.layers], "camada")
        _check(panel.legend_location in LEGEND_LOCATIONS, "posição de legenda inválida")
        _range(panel.legend_columns, 1, 12, "colunas da legenda")
        for axis in (panel.x_axis, panel.y_axis, panel.y2_axis):
            for limit in (axis.min, axis.max):
                _check(limit is None or math.isfinite(limit), "limite de eixo não finito")
            _check(
                axis.min is None or axis.max is None or axis.min != axis.max,
                "limites de eixo iguais",
            )
        for layer in panel.layers:
            _validate_layer(layer)


def _validate_layer(layer: LayerSpec) -> None:
    _check(layer.kind in LAYER_KINDS, f"tipo de camada não suportado: {layer.kind!r}")
    _check(layer.color == "" or is_color_like(layer.color), f"cor inválida: {layer.color!r}")
    _check(layer.linestyle in LINE_STYLES, "traço inválido")
    _check(layer.marker in MARKERS, "marcador inválido")
    _range(layer.linewidth, 0, 50, "espessura")
    _range(layer.markersize, 0, 100, "tamanho do marcador")
    _range(layer.alpha, 0, 1, "opacidade")
    _check(math.isfinite(layer.baseline), "linha de base não finita")
    _check(layer.axis in AXES, "eixo inválido")
    _check(layer.condition in CONDITIONS, "condição de preenchimento inválida")
    _check(layer.step_where in STEP_POSITIONS, "posição de degrau inválida")
    _check(len(layer.hatch) <= 12 and set(layer.hatch) <= set(HATCH_CHARACTERS), "hachura inválida")
    _check(layer.edgecolor == "" or is_color_like(layer.edgecolor), "cor de contorno inválida")
    _check(layer.zorder is None or math.isfinite(layer.zorder), "ordem de desenho inválida")
    _check(len(layer.filters) <= 20, "filtros demais")
    _check(all(f.op in FILTER_OPERATORS for f in layer.filters), "operador de filtro inválido")
    for value in (layer.value, layer.value2):
        _check(value is None or math.isfinite(value), "valor de referência não finito")
    if layer.kind in DATA_KINDS:
        _check(bool(layer.source and layer.x and layer.y), "camada de dados sem fonte, X ou Y")
    else:
        _check(layer.value is not None, "referência sem valor")
        if layer.kind in ("hspan", "vspan"):
            _check(
                layer.value2 is not None and layer.value < layer.value2,
                "faixa exige início menor que o fim",
            )
    _range(layer.bar_width, 0.01, 1, "largura da barra")


def _validate_source(source: DataSource) -> None:
    options = source.options
    _check(bool(source.path), "fonte sem caminho")
    _check(options.sep in (",", ";", "\t"), "delimitador inválido")
    _check(options.decimal in (".", ","), "separador decimal inválido")
    _check(options.thousands in ("", ".", ",", " "), "separador de milhar inválido")
    _check(options.thousands != options.decimal, "milhar e decimal não podem ser iguais")
    _check(options.encoding in ("utf-8", "utf-8-sig", "latin-1", "cp1252"), "codificação inválida")
    _range(options.header_line, 0, 1000, "linha do cabeçalho")
    _range(options.skip_after_header, 0, 1000, "linhas ignoradas")


def _check(condition: bool, message: str) -> None:
    if not condition:
        raise SpecError(message)


def _range(value: float, low: float, high: float, name: str) -> None:
    _check(low <= value <= high, f"{name} fora do intervalo {low}–{high}")  # NaN fails too


def _unique(ids: list[str], what: str) -> None:
    _check(len(ids) == len(set(ids)) and all(ids), f"IDs de {what} vazios ou repetidos")


def to_dict(project: Project) -> dict:
    return dataclasses.asdict(project)


def from_dict(data: object) -> Project:
    """Strictly decode and validate: unknown fields and wrong types are errors."""
    if isinstance(data, dict) and data.get("schema_version") == 1:
        data = {**data, "schema_version": SCHEMA_VERSION}  # v2 only added optional fields
    project = decode(Project, data, "projeto")
    project.validate()
    return project


def decode(hint, value, where: str):
    origin = typing.get_origin(hint)
    if dataclasses.is_dataclass(hint):
        _check(isinstance(value, dict), f"{where}: esperado um objeto")
        hints = typing.get_type_hints(hint)
        unknown = sorted(set(value) - set(hints))
        _check(not unknown, f"{where}: campos desconhecidos {unknown}")
        required = [
            f.name
            for f in dataclasses.fields(hint)
            if f.default is dataclasses.MISSING and f.default_factory is dataclasses.MISSING
        ]
        missing = [name for name in required if name not in value]
        _check(not missing, f"{where}: campos ausentes {missing}")
        return hint(**{k: decode(hints[k], v, f"{where}.{k}") for k, v in value.items()})
    if origin is list:
        _check(isinstance(value, list), f"{where}: esperada uma lista")
        item = typing.get_args(hint)[0]
        return [decode(item, v, f"{where}[{i}]") for i, v in enumerate(value)]
    if origin is dict:
        _check(isinstance(value, dict), f"{where}: esperado um objeto")
        item = typing.get_args(hint)[1]
        return {str(k): decode(item, v, f"{where}.{k}") for k, v in value.items()}
    if origin is types.UnionType:  # only "X | None"
        if value is None:
            return None
        return decode(typing.get_args(hint)[0], value, where)
    if hint is float and type(value) is int:
        return float(value)
    _check(type(value) is hint, f"{where}: tipo inválido")
    return value
