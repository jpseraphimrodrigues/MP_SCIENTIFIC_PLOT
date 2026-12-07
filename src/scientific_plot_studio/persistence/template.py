"""Reusable figure without data: sources become aliases that must be mapped explicitly."""

import copy
import dataclasses
import json
from dataclasses import dataclass, field
from pathlib import Path

from ..models import (
    DATA_KINDS,
    SCHEMA_VERSION,
    FigureSpec,
    LayerSpec,
    Project,
    SpecError,
    decode,
    validate_figure,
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


def _columns(layer: LayerSpec) -> list[str]:
    return [c for c in (layer.x, layer.y, layer.y2) if c] + [f.column for f in layer.filters]


def _data_layers(figure: FigureSpec) -> list[LayerSpec]:
    return [layer for panel in figure.panels for layer in panel.layers if layer.kind in DATA_KINDS]


def make_template(project: Project) -> Template:
    figure = copy.deepcopy(project.figure)
    names: dict[str, str] = {}
    used: dict[str, set[str]] = {}
    for layer in _data_layers(figure):
        alias = names.setdefault(layer.source, f"fonte{len(names) + 1}")
        used.setdefault(layer.source, set()).update(_columns(layer))
        layer.source = alias
    units = {source.id: source.units for source in project.sources}
    aliases = [
        TemplateAlias(
            alias,
            sorted(used[source]),
            {c: u for c, u in units.get(source, {}).items() if c in used[source] and u},
        )
        for source, alias in names.items()
    ]
    return Template(SCHEMA_VERSION, aliases, figure)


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
        mapping = columns[layer.source]
        layer.x, layer.y = mapping[layer.x], mapping[layer.y]
        layer.y2 = mapping[layer.y2] if layer.y2 else ""
        for rule in layer.filters:
            rule.column = mapping[rule.column]
        layer.source = sources[layer.source]
    validate_figure(figure)
    return figure


def save_template(template: Template, path: str | Path) -> None:
    _validate(template)
    text = json.dumps(dataclasses.asdict(template), ensure_ascii=False, indent=2, allow_nan=False)
    with atomic_path(Path(path).resolve()) as temporary:
        temporary.write_text(text + "\n", encoding="utf-8")


def load_template(path: str | Path) -> Template:
    template = decode(Template, read_json(Path(path)), "template")
    _validate(template)
    return template


def _validate(template: Template) -> None:
    if template.schema_version != SCHEMA_VERSION:
        raise SpecError("Versão de template não suportada.")
    validate_figure(template.figure)
    declared = {item.alias: set(item.columns) for item in template.aliases}
    for layer in _data_layers(template.figure):
        if layer.source not in declared or not set(_columns(layer)) <= declared[layer.source]:
            raise SpecError("Template inconsistente: camada usa coluna não declarada.")
