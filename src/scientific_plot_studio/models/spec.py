"""Declarative figure model. The UI edits it; the renderer and persistence consume it."""

import dataclasses
import math
import types
import typing
from dataclasses import dataclass, field

from matplotlib import colormaps
from matplotlib.colors import is_color_like

SCHEMA_VERSION = 6  # 2: composition; 3: grid, statistics; 4: transforms; 5: zoom; 6: range

DATA_KINDS = ("line", "step", "scatter", "bar", "area")
REFERENCE_KINDS = ("hline", "vline", "hspan", "vspan", "rect")
ANNOTATION_KINDS = ("text",)
ZOOM_KINDS = ("zoom",)
LAYER_KINDS = DATA_KINDS + REFERENCE_KINDS + ANNOTATION_KINDS + ZOOM_KINDS
# column operations add a column to the source; table operations create a new table
COLUMN_OPS = (
    "sum",
    "difference",
    "product",
    "ratio",
    "row_min",
    "row_max",
    "row_mean",
    "scale",
    "normalize",
    "cumsum",
    "derivative",
    "integral",
)
TABLE_OPS = ("range", "filter", "group", "resample", "join", "pivot", "unpivot")
# row by row over several columns: they may come from different sources, matched by a key
ROW_OPS = ("sum", "difference", "product", "ratio", "row_min", "row_max", "row_mean")
AGGREGATIONS = ("mean", "sum", "min", "max", "first", "last", "count")
JOINS = ("inner", "left", "outer")
MAX_TRANSFORMS = 200
STAT_OPERATIONS = ("min", "max", "mean", "sum", "std", "rmse", "integral")
INTEGRATION_METHODS = ("left", "right", "trapezoid")
TIME_UNITS = ("h", "min", "s")
COORDINATES = ("axes", "data", "figure")
SCALES = ("linear", "log")
GLOBAL_LEGENDS = ("", "bottom", "right", "top")
MAX_GRID = 8
AXES = ("left", "right")
HATCH_CHARACTERS = "/\\|-+xo.*"
FILTER_OPERATORS = ("==", "!=", "<", "<=", ">", ">=")
CONDITIONS = ("", "greater", "less")
STEP_POSITIONS = ("pre", "mid", "post")
LINE_STYLES = ("-", "--", "-.", ":", "none")
MARKERS = ("", "o", "s", "^", "v", "D", "x", "+", ".", "*", "_")
LEGEND_LOCATIONS = (
    "best",
    "upper left",
    "upper right",
    "lower left",
    "lower right",
    "center",
    "outside right",
    "outside bottom",
    "custom",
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
class StatSpec:
    """A number computed from the layer's source, shown in a text box."""

    op: str
    column: str
    label: str = ""
    decimals: int = 0
    unit: str = ""
    x: str = ""  # integral: time column
    method: str = "trapezoid"
    time_unit: str = "h"  # of a numeric time column; dates are converted
    last_duration: float | None = None  # left/right: interval of the open-ended sample
    ddof: int = 0
    reference: str = ""  # rmse


@dataclass
class TransformSpec:
    """A declared, reversible computation. The source file is never written."""

    id: str
    op: str
    source: str  # input table: a data source or an earlier table transform
    output: str  # new column (column operations) or table name
    columns: list[str] = field(default_factory=list)
    x: str = ""  # derivative, integral, resample: time column
    time_unit: str = "h"  # of a numeric time column; dates are converted
    method: str = "trapezoid"
    factor: float = 1.0
    offset: float = 0.0
    nominal: float | None = None  # normalize: None = by the maximum
    unit: str = ""  # declared unit of the result
    other: str = ""  # join: second table
    key: str = ""  # join and pivot: key column; unpivot: identifier column
    other_key: str = ""
    how: str = "inner"
    by: str = ""  # group: key column; pivot: column holding the new names
    agg: str = "mean"
    width: float | None = None  # resample
    filters: list[FilterSpec] = field(default_factory=list)
    new_table: bool = False  # column operations: a new table instead of a column in the source
    sources: list[str] = field(default_factory=list)  # one per column; empty = all from `source`
    keys: dict[str, str] = field(default_factory=dict)  # table -> column that matches the rows

    @property
    def adds_column(self) -> bool:
        return self.op in COLUMN_OPS and not self.new_table

    @property
    def table(self) -> str:
        """Where the result is."""
        return self.source if self.adds_column else self.id

    def column_tables(self) -> list[str]:
        return self.sources or [self.source] * len(self.columns)

    def reads(self) -> dict[str, list[str]]:
        """Every table it needs and the columns it takes from each."""
        needed: dict[str, list[str]] = {self.source: []}
        pairs = list(zip(self.column_tables(), self.columns, strict=False))
        pairs += [(self.source, name) for name in (self.x, self.by, self.key)]
        pairs += [(self.source, rule.column) for rule in self.filters]
        pairs += list(self.keys.items())
        if self.op == "join":
            pairs.append((self.other, self.other_key))
        for table, name in pairs:
            names = needed.setdefault(table, [])
            if name and name not in names:
                names.append(name)
        return needed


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
    date_values: bool = False  # vertical reference given as a date (Matplotlib date number)
    text: str = ""  # annotation; value/value2 are its position
    coords: str = "axes"
    arrow_x: float | None = None  # data coordinates the arrow points to
    arrow_y: float | None = None
    boxed: bool = True
    monospace: bool = False
    stats: list[StatSpec] = field(default_factory=list)
    base_column: str = ""  # bar: floating segment from this column up to base + Y
    color_column: str = ""  # bar and scatter: colour each item by this value
    colormap: str = "viridis"
    color_min: float | None = None
    color_max: float | None = None
    colorbar: str = ""  # colorbar title; empty = no colorbar
    y_start: float | None = None  # rect and zoom: value and value2 are the X limits
    y_end: float | None = None
    box: list[float] = field(default_factory=lambda: [0.55, 0.55, 0.4, 0.4])  # zoom: x, y, w, h
    connect: bool = True  # zoom: lines from the region to the box


@dataclass
class AxisSpec:
    label: str = ""
    min: float | None = None
    max: float | None = None
    scale: str = "linear"
    invert: bool = False
    tick_step: float | None = None
    decimals: int | None = None
    date_format: str = ""
    rotation: float = 0.0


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
    minor_grid: bool = False
    legend_size: float | None = None
    legend_anchor: list[float] = field(default_factory=list)  # lower-left, axes fraction
    layers: list[LayerSpec] = field(default_factory=list)


@dataclass
class FigureSpec:
    title: str = ""
    width_in: float = 7.1
    height_in: float = 4.0
    dpi: int = 300
    panels: list[PanelSpec] = field(default_factory=lambda: [PanelSpec()])  # row by row
    rows: int = 1
    cols: int = 1
    row_heights: list[float] = field(default_factory=list)  # empty = equal
    col_widths: list[float] = field(default_factory=list)
    share_x: bool = False
    share_y: bool = False
    hide_inner_labels: bool = True  # on shared axes
    global_legend: str = ""  # "", "bottom", "right" or "top"
    global_legend_columns: int = 4
    font_size: float = 10.0


@dataclass
class Project:
    schema_version: int = SCHEMA_VERSION
    sources: list[DataSource] = field(default_factory=list)
    transforms: list[TransformSpec] = field(default_factory=list)
    figure: FigureSpec = field(default_factory=FigureSpec)

    def validate(self) -> None:
        _check(self.schema_version == SCHEMA_VERSION, "schema_version não suportada")
        _check(len(self.sources) <= MAX_SOURCES, "fontes demais")
        _check(len(self.transforms) <= MAX_TRANSFORMS, "transformações demais")
        _unique([item.id for item in [*self.sources, *self.transforms]], "fonte")
        for source in self.sources:
            _validate_source(source)
        for transform in self.transforms:
            validate_transform(transform)
        validate_figure(self.figure)


def validate_figure(figure: FigureSpec) -> None:
    _range(figure.width_in, 0.5, 100, "largura (pol)")
    _range(figure.height_in, 0.5, 100, "altura (pol)")
    _range(figure.dpi, 50, 2400, "DPI")
    _check(
        figure.width_in * figure.height_in * figure.dpi**2 <= MAX_PIXELS,
        "figura grande demais para esse DPI",
    )
    _range(figure.rows, 1, MAX_GRID, "linhas")
    _range(figure.cols, 1, MAX_GRID, "colunas")
    _check(len(figure.panels) == figure.rows * figure.cols, "painéis não correspondem à grade")
    _unique([panel.id for panel in figure.panels], "painel")
    for ratios, count in ((figure.row_heights, figure.rows), (figure.col_widths, figure.cols)):
        _check(not ratios or len(ratios) == count, "proporções não correspondem à grade")
        for ratio in ratios:
            _range(ratio, 0.05, 100, "proporção de painel")
    _check(figure.global_legend in GLOBAL_LEGENDS, "posição de legenda global inválida")
    _range(figure.global_legend_columns, 1, 12, "colunas da legenda global")
    _range(figure.font_size, 4, 40, "tamanho da fonte")
    for panel in figure.panels:
        _validate_panel(panel)


def validate_transform(spec: TransformSpec) -> None:
    op, columns = spec.op, spec.columns
    _check(op in COLUMN_OPS + TABLE_OPS, f"transformação desconhecida: {op!r}")
    _check(bool(spec.source), "transformação sem fonte")
    _check(bool(spec.output.strip()) and len(spec.output) <= 200, "informe o nome do resultado")
    _check(len(columns) <= 200 and all(columns), "colunas inválidas")
    if op in ("difference", "ratio"):
        _check(len(columns) == 2, "escolha exatamente duas colunas")
    elif op in ("sum", "product", "row_min", "row_max", "row_mean"):
        _check(len(columns) >= 2, "escolha ao menos duas colunas")
    elif op in ("scale", "normalize", "cumsum", "derivative", "integral", "pivot"):
        _check(len(columns) == 1, "escolha exatamente uma coluna")
    elif op in ("range", "group", "resample", "unpivot"):
        _check(len(columns) >= 1, "escolha ao menos uma coluna")
    _check(op not in ("derivative", "integral", "resample") or bool(spec.x), "informe o tempo")
    _check(op not in ("join", "pivot", "unpivot") or bool(spec.key), "informe a coluna-chave")
    _check(op != "join" or bool(spec.other and spec.other_key), "informe a segunda fonte e chave")
    _check(op not in ("group", "pivot") or bool(spec.by), "informe a coluna de agrupamento")
    _check(spec.time_unit in TIME_UNITS, "unidade de tempo inválida")
    _check(spec.method in INTEGRATION_METHODS, "método de integração inválido")
    _check(spec.how in JOINS, "tipo de junção inválido")
    _check(spec.agg in AGGREGATIONS, "agregação inválida")
    _check(math.isfinite(spec.factor) and math.isfinite(spec.offset), "escala não finita")
    if spec.nominal is not None:
        _check(math.isfinite(spec.nominal) and spec.nominal != 0, "valor nominal inválido")
    if op == "resample":
        _check(spec.width is not None and 0 < spec.width < math.inf, "informe o intervalo")
    _check(not spec.sources or len(spec.sources) == len(columns), "fontes das colunas inválidas")
    tables = set(spec.column_tables())
    if len(tables) > 1 or tables - {spec.source}:
        _check(op == "range" or (op in ROW_OPS and spec.new_table), "use colunas de uma só fonte")
        _check(all(spec.keys.get(t) for t in tables), "informe a coluna que casa as linhas")
    elif op == "range":
        _check(bool(spec.by or spec.keys.get(spec.source)), "informe para cada o quê")
    _check(op != "filter" or bool(spec.filters), "informe ao menos um filtro")
    _check(len(spec.filters) <= 20, "filtros demais")
    _check(all(f.op in FILTER_OPERATORS for f in spec.filters), "operador de filtro inválido")


def _validate_panel(panel: PanelSpec) -> None:
    _check(len(panel.layers) <= MAX_LAYERS, "camadas demais")
    _unique([layer.id for layer in panel.layers], "camada")
    _check(panel.legend_location in LEGEND_LOCATIONS, "posição de legenda inválida")
    _range(panel.legend_columns, 1, 12, "colunas da legenda")
    if panel.legend_size is not None:
        _range(panel.legend_size, 4, 40, "tamanho da legenda")
    _check(len(panel.legend_anchor) in (0, 2), "âncora da legenda inválida")
    _check(all(math.isfinite(v) for v in panel.legend_anchor), "âncora da legenda inválida")
    for axis in (panel.x_axis, panel.y_axis, panel.y2_axis):
        _validate_axis(axis)
    for layer in panel.layers:
        _validate_layer(layer)


def _validate_axis(axis: AxisSpec) -> None:
    for limit in (axis.min, axis.max):
        _check(limit is None or math.isfinite(limit), "limite de eixo não finito")
    _check(axis.min is None or axis.max is None or axis.min != axis.max, "limites de eixo iguais")
    _check(axis.scale in SCALES, "escala inválida")
    if axis.scale == "log":
        _check(
            all(limit is None or limit > 0 for limit in (axis.min, axis.max)),
            "escala log exige limites positivos",
        )
    if axis.tick_step is not None:
        _check(math.isfinite(axis.tick_step) and axis.tick_step > 0, "passo das marcas inválido")
    if axis.decimals is not None:
        _range(axis.decimals, 0, 10, "casas decimais")
    _check(len(axis.date_format) <= 40, "formato de data longo demais")
    _range(axis.rotation, -90, 90, "rotação")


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
    elif layer.kind in ANNOTATION_KINDS:
        _validate_annotation(layer)
    elif layer.kind in ZOOM_KINDS:
        _validate_region(layer, "zoom")
        _check(
            len(layer.box) == 4 and all(-1 <= v <= 2 for v in layer.box),
            "posição da caixa de zoom inválida",
        )
        _check(all(0.05 <= v <= 1 for v in layer.box[2:]), "tamanho da caixa de zoom inválido")
    else:
        _check(layer.value is not None, "referência sem valor")
        if layer.kind in ("hspan", "vspan"):
            _check(
                layer.value2 is not None and layer.value < layer.value2,
                "faixa exige início menor que o fim",
            )
        if layer.kind == "rect":
            _validate_region(layer, "retângulo")
    _check(layer.colormap in colormaps, "escala de cores desconhecida")
    for value in (layer.color_min, layer.color_max, layer.y_start, layer.y_end):
        _check(value is None or math.isfinite(value), "valor não finito")
    if layer.color_min is not None and layer.color_max is not None:
        _check(layer.color_min < layer.color_max, "limites da escala de cores invertidos")
    _range(layer.bar_width, 0.01, 1, "largura da barra")


def _validate_region(layer: LayerSpec, name: str) -> None:
    _check(
        None not in (layer.value, layer.value2, layer.y_start, layer.y_end)
        and layer.value < layer.value2
        and layer.y_start < layer.y_end,
        f"{name} exige início menor que o fim em X e em Y",
    )


def _validate_annotation(layer: LayerSpec) -> None:
    _check(layer.value is not None and layer.value2 is not None, "anotação sem posição")
    _check(layer.coords in COORDINATES, "tipo de coordenada inválido")
    _check((layer.arrow_x is None) == (layer.arrow_y is None), "seta exige X e Y")
    _check(
        all(v is None or math.isfinite(v) for v in (layer.arrow_x, layer.arrow_y)),
        "ponta da seta não finita",
    )
    _check(len(layer.text) <= 2000 and len(layer.stats) <= 30, "anotação grande demais")
    _check(not layer.stats or bool(layer.source), "estatística sem fonte de dados")
    for stat in layer.stats:
        _check(stat.op in STAT_OPERATIONS, "estatística desconhecida")
        _check(stat.method in INTEGRATION_METHODS, "método de integração inválido")
        _check(stat.time_unit in TIME_UNITS, "unidade de tempo inválida")
        _check(bool(stat.column), "estatística sem coluna")
        _check(stat.op != "integral" or bool(stat.x), "integral sem coluna de tempo")
        _check(stat.op != "rmse" or bool(stat.reference), "RMSE sem coluna de referência")
        _range(stat.decimals, 0, 10, "casas decimais")
        _range(stat.ddof, 0, 10, "ddof")
        _check(
            stat.last_duration is None or 0 < stat.last_duration < math.inf,
            "duração do último intervalo inválida",
        )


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


def set_grid(figure: FigureSpec, rows: int, cols: int) -> None:
    """Change the grid, keeping every panel that has layers."""
    _range(rows, 1, MAX_GRID, "linhas")
    _range(cols, 1, MAX_GRID, "colunas")
    cells = rows * cols
    panels = figure.panels
    if cells < len(panels):
        filled = sum(1 for panel in panels if panel.layers)
        _check(filled <= cells, f"há {filled} painéis com camadas; a grade teria {cells} espaços")
        spare = cells - filled
        kept = []
        for panel in panels:
            if panel.layers:
                kept.append(panel)
            elif spare:
                kept.append(panel)
                spare -= 1
        panels = kept
    used = {panel.id for panel in panels}
    number = 0
    while len(panels) < cells:
        number += 1
        if f"p{number}" not in used:
            panels = [*panels, PanelSpec(id=f"p{number}")]
    figure.panels = panels
    figure.rows, figure.cols = rows, cols
    if len(figure.row_heights) != rows:
        figure.row_heights = []
    if len(figure.col_widths) != cols:
        figure.col_widths = []


def to_dict(project: Project) -> dict:
    return dataclasses.asdict(project)


def from_dict(data: object) -> Project:
    """Strictly decode and validate: unknown fields and wrong types are errors."""
    if isinstance(data, dict) and data.get("schema_version") in range(1, SCHEMA_VERSION):
        data = {**data, "schema_version": SCHEMA_VERSION}  # later versions only added fields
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
