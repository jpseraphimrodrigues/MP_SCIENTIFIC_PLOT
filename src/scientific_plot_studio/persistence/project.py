import copy
import json
import os
from pathlib import Path

from ..models import SCHEMA_VERSION, Project, SpecError, from_dict, to_dict
from .atomic import atomic_path

PROJECT_SUFFIX = ".splot.json"
MAX_PROJECT_BYTES = 5 * 1024 * 1024


def save_project(project: Project, path: str | Path) -> None:
    path = Path(path).resolve()
    project.validate()
    stored = copy.deepcopy(project)
    for source in stored.sources:
        try:
            source.path = Path(os.path.relpath(source.path, path.parent)).as_posix()
        except ValueError:  # Windows: different drive, keep absolute
            pass
    text = json.dumps(to_dict(stored), ensure_ascii=False, indent=2, allow_nan=False)
    with atomic_path(path) as temporary:
        temporary.write_text(text + "\n", encoding="utf-8")


def load_project(path: str | Path) -> Project:
    path = Path(path).resolve()
    try:
        if path.stat().st_size > MAX_PROJECT_BYTES:
            raise SpecError("Arquivo de projeto grande demais.")
        data = json.loads(path.read_text(encoding="utf-8"), parse_constant=_reject_constant)
    except OSError as error:
        raise SpecError(f"Não foi possível ler o projeto: {error.strerror}") from error
    except (ValueError, RecursionError) as error:
        raise SpecError("O arquivo não é um projeto JSON válido.") from error
    version = data.get("schema_version") if isinstance(data, dict) else None
    if isinstance(version, int) and version > SCHEMA_VERSION:
        raise SpecError("Projeto criado por uma versão mais nova do aplicativo; não será alterado.")
    project = from_dict(data)
    for source in project.sources:
        source.path = os.path.normpath(path.parent / source.path)
    return project


def _reject_constant(name: str):
    raise ValueError(f"constante não permitida: {name}")
