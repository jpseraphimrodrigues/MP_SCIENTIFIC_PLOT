import copy
import json
import os
import shutil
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
    _backup_older_version(path)
    with atomic_path(path) as temporary:
        temporary.write_text(text + "\n", encoding="utf-8")


def read_json(path: Path) -> object:
    """Bounded, strict JSON read shared by projects and templates."""
    try:
        if path.stat().st_size > MAX_PROJECT_BYTES:
            raise SpecError("Arquivo de projeto grande demais.")
        return json.loads(path.read_text(encoding="utf-8"), parse_constant=_reject_constant)
    except OSError as error:
        raise SpecError(f"Não foi possível ler o arquivo: {error.strerror}") from error
    except (ValueError, RecursionError) as error:
        raise SpecError("O arquivo não é um JSON válido.") from error


def load_project(path: str | Path) -> Project:
    path = Path(path).resolve()
    data = read_json(path)
    version = data.get("schema_version") if isinstance(data, dict) else None
    if isinstance(version, int) and version > SCHEMA_VERSION:
        raise SpecError("Projeto criado por uma versão mais nova do aplicativo; não será alterado.")
    project = from_dict(data)
    for source in project.sources:
        source.path = os.path.normpath(path.parent / source.path)
    return project


def _backup_older_version(path: Path) -> None:
    """Keep the original once before a save migrates it to the current schema."""
    if not path.exists():
        return
    try:
        data = read_json(path)
    except SpecError:
        return
    version = data.get("schema_version") if isinstance(data, dict) else None
    if isinstance(version, int) and version < SCHEMA_VERSION:
        backup = path.with_name(f"{path.name}.v{version}.bak")
        if not backup.exists():
            shutil.copy2(path, backup)


def _reject_constant(name: str):
    raise ValueError(f"constante não permitida: {name}")
