"""Create and edit project files without the window: what the command line and MCP call.

Every operation reads the project, changes it, draws it to catch mistakes and saves it, so
there is no hidden state between calls. No arbitrary code is accepted: only fields of the
declarative model.
"""

import copy
import dataclasses
import functools
import json
import re
import tempfile
import threading
import uuid
from collections.abc import Callable, Iterable
from pathlib import Path

import pandas as pd
from matplotlib.backends.backend_agg import FigureCanvasAgg
from PySide6.QtCore import QLockFile

from .data import ImportFailure, load_data, read_table, sniff
from .data.importer import parse_date
from .models import (
    ANNOTATION_KINDS,
    COLUMN_OPS,
    DATA_KINDS,
    REFERENCE_KINDS,
    TABLE_OPS,
    ZOOM_KINDS,
    AxisSpec,
    DataSource,
    FigureSpec,
    ImportOptions,
    LayerSpec,
    PanelSpec,
    Project,
    SpecError,
    TransformSpec,
    decode,
    from_dict,
    set_grid,
)
from .models.presets import new_annotation, new_reference
from .persistence import PROJECT_SUFFIX, load_project, save_project
from .persistence.atomic import atomic_path
from .rendering import export_figure, render
from .rendering.renderer import style_context

HISTORY_STEPS = 30
MAX_SAMPLE_ROWS = 20
DATE_FIELDS = ("value", "value2", "arrow_x")
LAYER_KINDS = (*DATA_KINDS, *REFERENCE_KINDS, *ANNOTATION_KINDS, *ZOOM_KINDS)
# Matplotlib's style settings are global: one operation at a time inside a process
_DRAWING = threading.Lock()


class ServiceError(Exception):
    """The request was refused; the message says why and nothing was written."""


def _reported(method: Callable) -> Callable:
    @functools.wraps(method)
    def call(*args, **kwargs):
        try:
            with _DRAWING:
                return method(*args, **kwargs)
        except (SpecError, ImportFailure, ValueError, TypeError, OSError) as error:
            raise ServiceError(str(error)) from error

    return call


class Workspace:
    """Operations limited to the files inside the allowed folders."""

    def __init__(self, roots: Iterable[str | Path]):
        self.roots = [Path(root).resolve() for root in roots]
        if not self.roots:
            raise ServiceError("Informe ao menos uma pasta autorizada.")

    # reading

    @_reported
    def catalog(self) -> dict:
        """Layer kinds, transformations and every option that can be set, with its default."""
        return {
            "layer_kinds": list(LAYER_KINDS),
            "layer_options": _defaults(LayerSpec(id="", kind="line"), "id", "kind"),
            "panel_options": _defaults(PanelSpec(), "id", "layers"),
            "axis_options": _defaults(AxisSpec()),
            "figure_options": _defaults(FigureSpec(), "panels"),
            "transform_operations": list(COLUMN_OPS + TABLE_OPS),
            "transform_options": _defaults(
                TransformSpec(id="", op="", source="", output=""), "id", "op", "source", "output"
            ),
            "import_options": _defaults(ImportOptions()),
        }

    @_reported
    def inspect_csv(self, csv: str, options: dict | None = None, sample_rows: int = 0) -> dict:
        """Columns of a CSV (type, empty count, range). Rows only when sample_rows asks for them."""
        path = self._path(csv)
        chosen, notes = _import_options(path, options)
        table = read_table(path, chosen)
        result = {
            "options": dataclasses.asdict(chosen),
            "rows": len(table.data),
            "rejected_lines": [line for line, _ in table.rejected[:20]],
            "warnings": notes + table.warnings,
            "columns": _columns(table.data),
        }
        if sample_rows > 0:
            head = table.data.head(min(sample_rows, MAX_SAMPLE_ROWS))
            result["sample"] = json.loads(head.to_json(orient="records", date_format="iso"))
        return result

    @_reported
    def describe_project(self, project: str) -> dict:
        """Sources and their columns, transformations, the figure and the current warnings."""
        loaded = self._load(self._project(project))
        tables, errors, warnings = self._check(loaded)
        names = [s.id for s in loaded.sources] + [t.id for t in loaded.transforms]
        figure = _pruned(loaded.figure)
        return {
            "sources": [{"id": s.id, "path": s.path} for s in loaded.sources],
            "tables": {n: _columns(tables[n], ranges=False) for n in names if n in tables},
            "transforms": [_pruned(t) for t in loaded.transforms],
            "figure": figure,
            "warnings": sorted(errors) + warnings,
        }

    @_reported
    def preview(self, project: str) -> bytes:
        """PNG of the figure, about 1000 pixels wide, to check the result."""
        loaded = self._load(self._project(project))
        tables, units, _ = load_data(loaded)
        figure = copy.deepcopy(loaded.figure)
        figure.dpi = max(50, min(150, int(1000 / figure.width_in)))
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "preview.png"
            export_figure(figure, tables, target, units=units)
            return target.read_bytes()

    # writing

    @_reported
    def create_project(self, project: str, title: str = "", overwrite: bool = False) -> dict:
        """New empty project (.splot.json)."""
        path = self._project(project)
        if path.exists() and not overwrite:
            raise ServiceError(f"O projeto já existe: {path.name}. Use overwrite para substituir.")
        new = Project(figure=FigureSpec(title=title))
        with _locked(path):
            self._write(path, new)
        return {"project": str(path), "panel": new.figure.panels[0].id}

    @_reported
    def add_data(
        self, project: str, csv: str, options: dict | None = None, units: dict | None = None
    ) -> dict:
        """Link a CSV to the project; the file is never changed. Returns the source id."""
        data = self._path(csv)
        chosen, notes = _import_options(data, options)
        table = read_table(data, chosen)

        def change(loaded: Project) -> dict:
            source = DataSource(
                id=_source_id(data, loaded),
                path=str(data),
                options=chosen,
                units=decode(dict[str, str], units or {}, "units"),
                sha256=table.sha256,
            )
            loaded.sources.append(source)
            return {
                "source": source.id,
                "rows": len(table.data),
                "rejected_lines": [line for line, _ in table.rejected[:20]],
                "columns": _columns(table.data, ranges=False),
                "import_warnings": notes + table.warnings,
            }

        return self._edit(project, change)

    @_reported
    def add_layer(
        self,
        project: str,
        kind: str,
        panel: str = "p1",
        source: str = "",
        x: str = "",
        y: str = "",
        options: dict | None = None,
    ) -> dict:
        """Add a series, reference, band, text or zoom box to a panel. See catalog for options.

        Dates for value, value2 and arrow_x are written as "AAAA-MM-DD HH:MM".
        """
        if kind not in LAYER_KINDS:
            raise ServiceError(
                f"tipo de camada desconhecido: {kind}. Use: {', '.join(LAYER_KINDS)}"
            )

        def change(loaded: Project) -> dict:
            chosen = source
            if not chosen and kind in (*DATA_KINDS, *ANNOTATION_KINDS):
                if len(loaded.sources) == 1:
                    chosen = loaded.sources[0].id
                elif kind in DATA_KINDS:
                    raise ServiceError("Informe a fonte (source): o projeto não tem só uma.")
            if kind in REFERENCE_KINDS:
                layer = new_reference(kind)
            elif kind in ANNOTATION_KINDS:
                layer = new_annotation(chosen)
            else:
                layer = LayerSpec(id=uuid.uuid4().hex[:8], kind=kind)
            fields = {**dataclasses.asdict(layer), "source": chosen, "x": x, "y": y}
            layer = _layer({**fields, **_with_dates(options or {})})
            _panel(loaded, panel).layers.append(layer)
            return {"layer": layer.id}

        return self._edit(project, change)

    @_reported
    def update_layer(self, project: str, layer: str, options: dict) -> dict:
        """Change fields of one layer (colour, columns, filters, position...)."""

        def change(loaded: Project) -> dict:
            panel, index = _find_layer(loaded, layer)
            merged = {**dataclasses.asdict(panel.layers[index]), **_with_dates(options)}
            panel.layers[index] = _layer({**merged, "id": layer})
            return {"layer": layer}

        return self._edit(project, change)

    @_reported
    def remove_layer(self, project: str, layer: str) -> dict:
        """Remove one layer (undo brings it back)."""

        def change(loaded: Project) -> dict:
            panel, index = _find_layer(loaded, layer)
            del panel.layers[index]
            return {"removed": layer}

        return self._edit(project, change)

    @_reported
    def configure_panel(self, project: str, panel: str, options: dict) -> dict:
        """Title, axes (x_axis, y_axis, y2_axis), grid and legend of one panel."""

        def change(loaded: Project) -> dict:
            target = _panel(loaded, panel)
            if {"id", "layers"} & set(options):
                raise ServiceError("id e layers não são opções de painel.")
            merged = dataclasses.asdict(target)
            for name, value in options.items():
                axis = name.endswith("_axis") and isinstance(value, dict)
                merged[name] = {**merged.get(name, {}), **value} if axis else value
            changed = decode(PanelSpec, {**merged, "layers": []}, "painel")
            changed.layers = target.layers
            loaded.figure.panels[loaded.figure.panels.index(target)] = changed
            return {"panel": panel}

        return self._edit(project, change)

    @_reported
    def configure_figure(self, project: str, options: dict) -> dict:
        """Size, DPI, title, grid of panels (rows, cols), shared axes and global legend."""

        def change(loaded: Project) -> dict:
            if "panels" in options:
                raise ServiceError("Use configure_panel e add_layer para os painéis.")
            rest = {k: v for k, v in options.items() if k not in ("rows", "cols")}
            merged = {**dataclasses.asdict(loaded.figure), **rest, "panels": []}
            changed = decode(FigureSpec, merged, "figura")
            changed.panels = loaded.figure.panels
            if "rows" in options or "cols" in options:
                set_grid(
                    changed,
                    decode(int, options.get("rows", changed.rows), "rows"),
                    decode(int, options.get("cols", changed.cols), "cols"),
                )
            loaded.figure = changed
            return {"panels": [p.id for p in changed.panels]}

        return self._edit(project, change)

    @_reported
    def add_transform(
        self, project: str, op: str, source: str, output: str, options: dict | None = None
    ) -> dict:
        """Declared calculation (sum, ratio, derivative, integral, join, pivot...)."""

        def change(loaded: Project) -> dict:
            fields = {"id": uuid.uuid4().hex[:8], "op": op, "source": source, "output": output}
            spec = decode(TransformSpec, {**(options or {}), **fields}, "transformação")
            loaded.transforms.append(spec)
            table = spec.id if op in TABLE_OPS else source
            return {"transform": spec.id, "table": table}

        return self._edit(project, change)

    @_reported
    def remove_transform(self, project: str, transform: str) -> dict:
        """Remove a calculation; refused while a layer still uses its result."""

        def change(loaded: Project) -> dict:
            kept = [t for t in loaded.transforms if t.id != transform]
            if len(kept) == len(loaded.transforms):
                raise ServiceError(f"transformação não encontrada: {transform}")
            loaded.transforms = kept
            return {"removed": transform}

        return self._edit(project, change)

    @_reported
    def export_figure(self, project: str, output: str, overwrite: bool = False) -> dict:
        """Write PNG, SVG, PDF, TIFF or EPS, chosen by the extension."""
        loaded = self._load(self._project(project))
        target = self._path(output)
        tables, units, messages = load_data(loaded)
        diagnostics = export_figure(loaded.figure, tables, target, units=units, overwrite=overwrite)
        return {"output": str(target), "warnings": messages + [d.message for d in diagnostics]}

    @_reported
    def undo(self, project: str) -> dict:
        """Take back the last change made through these operations."""
        return self._step(project, "past", "future", "Não há o que desfazer.")

    @_reported
    def redo(self, project: str) -> dict:
        """Apply again the last change taken back."""
        return self._step(project, "future", "past", "Não há o que refazer.")

    # internals

    def _path(self, value: str | Path) -> Path:
        path = Path(value)
        if not path.is_absolute():
            path = self.roots[0] / path
        path = path.resolve()  # follows links and "..", so neither escapes the folders
        if not any(path.is_relative_to(root) for root in self.roots):
            raise ServiceError(f"Caminho fora das pastas autorizadas: {value}")
        return path

    def _project(self, value: str) -> Path:
        path = self._path(value)
        if not path.name.endswith(PROJECT_SUFFIX):
            raise ServiceError(f"O nome do projeto deve terminar em {PROJECT_SUFFIX}")
        return path

    def _load(self, path: Path) -> Project:
        loaded = load_project(path)
        for source in loaded.sources:
            self._path(source.path)
        return loaded

    def _check(self, project: Project) -> tuple[dict, set[str], list[str]]:
        """Tables, what is broken and what the user should know."""
        tables, units, messages = load_data(project)
        figure, diagnostics = render(project.figure, tables, units=units)
        FigureCanvasAgg(figure)
        with style_context(project.figure.font_size):
            figure.draw_without_rendering()  # e.g. invalid mathtext only fails here
        broken = ("não aplicada", "não foi possível carregar")
        errors = {m for m in messages if any(word in m for word in broken)}
        errors |= {d.message for d in diagnostics if d.level == "error"}
        warnings = [m for m in messages if m not in errors]
        warnings += [d.message for d in diagnostics if d.level != "error"]
        return tables, errors, warnings

    def _edit(self, project: str, change: Callable[[Project], dict]) -> dict:
        path = self._project(project)
        with _locked(path):
            loaded = self._load(path)
            _, before, _ = self._check(loaded)
            result = change(loaded)
            loaded.validate()
            _, errors, warnings = self._check(loaded)
            if errors - before:  # refuse what this request breaks, not what was broken already
                raise ServiceError("; ".join(sorted(errors - before)))
            self._write(path, loaded)
        return {**result, "warnings": warnings}

    def _write(self, path: Path, project: Project) -> None:
        history = _read_history(path)
        current = path.read_text(encoding="utf-8") if path.exists() else None
        if current is not None and history["past"][-1:] != [current]:
            history = {"past": [current], "future": []}  # edited elsewhere
        save_project(project, path)
        history["past"] = [*history["past"], path.read_text(encoding="utf-8")][-HISTORY_STEPS:]
        history["future"] = []
        _write_history(path, history)

    def _step(self, project: str, take: str, put: str, nothing: str) -> dict:
        path = self._project(project)
        with _locked(path):
            history = _read_history(path)
            if history["past"][-1:] != [path.read_text(encoding="utf-8")]:
                raise ServiceError(
                    "O projeto foi alterado fora destas operações (no programa, por exemplo): "
                    "desfazer apagaria essa alteração."
                )
            if len(history[take]) < (2 if take == "past" else 1):
                raise ServiceError(nothing)
            if take == "past":
                history[put].append(history["past"].pop())
                state = history["past"][-1]
            else:
                state = history["future"].pop()
                history["past"].append(state)
            from_dict(json.loads(state))  # never write an invalid project
            with atomic_path(path) as temporary:
                temporary.write_text(state, encoding="utf-8")
            _write_history(path, history)
        return {"project": str(path)}


def _locked(path: Path):
    """One writer at a time, also between processes."""

    class Lock:
        def __enter__(self):
            self.lock = QLockFile(str(path.with_name(f".{path.name}.lock")))
            if not self.lock.tryLock(30_000):
                raise ServiceError("Outro processo está alterando este projeto; tente de novo.")

        def __exit__(self, *error):
            self.lock.unlock()

    return Lock()


def _history_path(path: Path) -> Path:
    return path.with_name(f".{path.name}.history")


def _read_history(path: Path) -> dict:
    try:
        data = json.loads(_history_path(path).read_text(encoding="utf-8"))
        return decode(dict[str, list[str]], data, "histórico") | {}
    except (OSError, ValueError):
        return {"past": [], "future": []}


def _write_history(path: Path, history: dict) -> None:
    with atomic_path(_history_path(path)) as temporary:
        temporary.write_text(json.dumps(history), encoding="utf-8")


def _import_options(path: Path, options: dict | None) -> tuple[ImportOptions, list[str]]:
    proposed, notes = sniff(path)
    merged = {**dataclasses.asdict(proposed), **(options or {})}
    return decode(ImportOptions, merged, "importação"), notes


def _columns(table: pd.DataFrame, ranges: bool = True) -> list[dict]:
    columns = []
    for name in table.columns:
        series = table[name]
        if pd.api.types.is_datetime64_any_dtype(series):
            kind = "data"
        elif pd.api.types.is_numeric_dtype(series):
            kind = "número"
        else:
            kind = "texto"
        column = {"name": str(name), "type": kind}
        if ranges:
            column["empty"] = int(series.isna().sum())
            if kind != "texto" and series.notna().any():
                column["min"], column["max"] = str(series.min()), str(series.max())
        columns.append(column)
    return columns


def _source_id(path: Path, project: Project) -> str:
    base = re.sub(r"\W+", "_", path.stem).strip("_")[:40] or "dados"
    used = {item.id for item in [*project.sources, *project.transforms]}
    name, number = base, 1
    while name in used:
        number += 1
        name = f"{base}_{number}"
    return name


def _with_dates(options: dict) -> dict:
    result = dict(options)
    for name in DATE_FIELDS:
        if isinstance(result.get(name), str):
            number = parse_date(result[name])
            if number is None:
                raise ServiceError(f"{name}: use um número ou uma data AAAA-MM-DD HH:MM")
            result[name] = number
            result["date_values"] = True
    return result


def _layer(fields: dict) -> LayerSpec:
    return decode(LayerSpec, fields, "camada")


def _panel(project: Project, panel: str) -> PanelSpec:
    for item in project.figure.panels:
        if item.id == panel:
            return item
    names = ", ".join(p.id for p in project.figure.panels)
    raise ServiceError(f"painel não encontrado: {panel}. Existem: {names}")


def _find_layer(project: Project, layer: str) -> tuple[PanelSpec, int]:
    for panel in project.figure.panels:
        for index, item in enumerate(panel.layers):
            if item.id == layer:
                return panel, index
    raise ServiceError(f"camada não encontrada: {layer}")


def _defaults(spec, *skip: str) -> dict:
    return {k: v for k, v in dataclasses.asdict(spec).items() if k not in skip}


def _pruned(spec) -> dict:
    """Only what differs from the default, plus identifiers: short enough for an agent."""
    result = {}
    for item in dataclasses.fields(spec):
        value = getattr(spec, item.name)
        default = item.default
        if item.default_factory is not dataclasses.MISSING:
            default = item.default_factory()
        if item.name not in ("id", "kind", "panels", "layers") and value == default:
            continue
        if dataclasses.is_dataclass(value):
            value = _pruned(value)
        elif isinstance(value, list) and value and dataclasses.is_dataclass(value[0]):
            value = [_pruned(v) for v in value]
        result[item.name] = value
    return result
