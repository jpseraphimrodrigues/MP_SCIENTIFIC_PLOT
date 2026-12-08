"""Reusable figure without data: sources become aliases that must be mapped explicitly."""

import copy
import dataclasses
import json
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from ..models import (
    COLUMN_OPS,
    DATA_KINDS,
    SCHEMA_VERSION,
    FigureSpec,
    LayerSpec,
    Project,
    SpecError,
    TransformSpec,
    decode,
    validate_figure,
    validate_transform,
)
from .atomic import atomic_path
from .project import read_json

TEMPLATE_SUFFIX = ".splot-template.json"


@dataclass
class TemplateAlias:
    alias: str
    columns: list[str]
    units: dict[str, str] = field(default_factory=dict)


@dataclass
class Template:
    schema_version: int
    aliases: list[TemplateAlias]
    figure: FigureSpec
    transforms: list[TransformSpec] = field(default_factory=list)  # column operations only


def layer_columns(layer: LayerSpec) -> list[str]:
    """Every column of its source that the layer reads."""
    names = [layer.x, layer.y, layer.y2, layer.base_column, layer.color_column]
    names += [f.column for f in layer.filters]
    for stat in layer.stats:
        names += [stat.column, stat.x, stat.reference]
    return [name for name in names if name]


def _data_layers(figure: FigureSpec) -> list[LayerSpec]:
    """Layers bound to a source: data series and statistics boxes."""
    return [
        layer
        for panel in figure.panels
        for layer in panel.layers
        if layer.kind in DATA_KINDS or layer.stats
    ]


def make_template(project: Project, aliases: dict[str, str] | None = None) -> Template:
    """aliases: optional source id -> readable name; the default is fonte1, fonte2..."""
    figure = copy.deepcopy(project.figure)
    names: dict[str, str] = {}
    used: dict[str, set[str]] = {}
    derived = {(t.source, t.output): t for t in project.transforms if t.adds_column}
    needed: dict[str, TransformSpec] = {}  # transform id -> copy that goes into the template
    # a new table made of one source plus one column is, for a template, just that column
    single = {
        t.id: t
        for t in project.transforms
        if t.op in COLUMN_OPS and t.new_table and len(set(t.column_tables())) == 1
    }
    table_ids = {t.id for t in project.transforms if not t.adds_column and t.id not in single}

    def source_of(table: str) -> str:
        chain: list[TransformSpec] = []
        while table in single and single[table] not in chain:
            chain.append(single[table])
            table = chain[-1].column_tables()[0]
        for item in chain:
            column = dataclasses.replace(item, source=table, sources=[], new_table=False)
            if derived.setdefault((table, item.output), column).id != item.id:
                raise SpecError(f"Há dois cálculos chamados '{item.output}'; renomeie um deles.")
        return table

    def require(source: str, column: str, seen: frozenset = frozenset()) -> None:
        transform = derived.get((source, column))
        if transform is None or transform.id in seen:
            used[source].add(column)
            return
        needed[transform.id] = copy.deepcopy(transform)
        for name in [*transform.columns, transform.x]:
            if name:
                require(source, name, seen | {transform.id})

    for layer in _data_layers(figure):
        layer.source = source_of(layer.source)
        if layer.source in table_ids:
            raise SpecError(
                "Templates não incluem camadas de tabela derivada (junção, pivot, filtro...)."
            )
        proposed = (aliases or {}).get(layer.source, "").strip()
        if not proposed or proposed in (v for k, v in names.items() if k != layer.source):
            proposed = f"fonte{len(names) + 1}"
        alias = names.setdefault(layer.source, proposed)
        used.setdefault(layer.source, set())
        for column in layer_columns(layer):
            require(layer.source, column)
        layer.source = alias
    for transform in needed.values():
        transform.source = names[transform.source]
    units = {source.id: source.units for source in project.sources}
    declared = [
        TemplateAlias(
            alias,
            sorted(used[source]),
            {c: u for c, u in units.get(source, {}).items() if c in used[source] and u},
        )
        for source, alias in names.items()
    ]
    return Template(SCHEMA_VERSION, declared, figure, list(needed.values()))


def apply_template(
    template: Template, sources: dict[str, str], columns: dict[str, dict[str, str]]
) -> FigureSpec:
    """sources: alias -> source id. columns: alias -> {template column: data column}."""
    for item in template.aliases:
        if not sources.get(item.alias):
            raise SpecError(f"Escolha os dados para '{item.alias}'.")
        missing = [c for c in item.columns if not columns.get(item.alias, {}).get(c)]
        if missing:
            raise SpecError(f"Colunas sem correspondência em '{item.alias}': {missing}")
    figure = copy.deepcopy(template.figure)
    for layer in _data_layers(figure):
        mapping = columns[layer.source]  # names not in it are derived columns and stay
        layer.x, layer.y, layer.y2 = (mapping.get(c, c) for c in (layer.x, layer.y, layer.y2))
        layer.base_column = mapping.get(layer.base_column, layer.base_column)
        layer.color_column = mapping.get(layer.color_column, layer.color_column)
        for rule in layer.filters:
            rule.column = mapping.get(rule.column, rule.column)
        for stat in layer.stats:
            stat.column = mapping.get(stat.column, stat.column)
            stat.x = mapping.get(stat.x, stat.x)
            stat.reference = mapping.get(stat.reference, stat.reference)
        layer.source = sources[layer.source]
    validate_figure(figure)
    return figure


def template_transforms(
    template: Template, sources: dict[str, str], columns: dict[str, dict[str, str]]
) -> list[TransformSpec]:
    """The template's transforms bound to the chosen data, with new ids."""
    result = []
    for transform in copy.deepcopy(template.transforms):
        mapping = columns[transform.source]
        transform.columns = [mapping.get(c, c) for c in transform.columns]
        transform.x = mapping.get(transform.x, transform.x)
        transform.source = sources[transform.source]
        transform.id = uuid.uuid4().hex[:8]
        result.append(transform)
    return result


def save_template(template: Template, path: str | Path) -> None:
    _validate(template)
    text = json.dumps(dataclasses.asdict(template), ensure_ascii=False, indent=2, allow_nan=False)
    with atomic_path(Path(path).resolve()) as temporary:
        temporary.write_text(text + "\n", encoding="utf-8")


def load_template(path: str | Path) -> Template:
    template = decode(Template, read_json(Path(path)), "template")
    if template.schema_version in range(1, SCHEMA_VERSION):
        template.schema_version = SCHEMA_VERSION  # later versions only added fields
    _validate(template)
    return template


def _validate(template: Template) -> None:
    if template.schema_version != SCHEMA_VERSION:
        raise SpecError("Versão de template não suportada.")
    validate_figure(template.figure)
    declared = {item.alias: set(item.columns) for item in template.aliases}
    for transform in template.transforms:
        validate_transform(transform)
        if transform.op not in COLUMN_OPS or transform.source not in declared:
            raise SpecError("Template inconsistente: transformação não suportada.")
    for transform in template.transforms:
        declared[transform.source].add(transform.output)
    for layer in _data_layers(template.figure):
        if layer.source not in declared or not set(layer_columns(layer)) <= declared[layer.source]:
            raise SpecError("Template inconsistente: camada usa coluna não declarada.")
