"""What an exported script calls: the same renderer as the application, without the interface."""

import copy
import os
import sys
from pathlib import Path

from matplotlib.figure import Figure

from .data import load_data
from .models import Project, SpecError, from_dict
from .rendering import export_figure, render


def build(spec: dict, folder: str | Path) -> tuple[Figure, list[str]]:
    """The Matplotlib figure, for further changes in code, and the messages."""
    project = _project(spec, folder)
    tables, units, messages = load_data(project)
    figure, diagnostics = render(project.figure, tables, units=units)
    return figure, messages + [d.message for d in diagnostics]


def run(spec: dict, folder: str | Path, arguments: list[str]) -> int:
    if len(arguments) != 1:
        print("uso: python este_script.py SAIDA.png (ou .svg .pdf .tif .eps)", file=sys.stderr)
        return 2
    try:
        project = _project(spec, folder)
        tables, units, messages = load_data(project)
        diagnostics = export_figure(project.figure, tables, arguments[0], units=units)
    except (SpecError, OSError, ValueError) as error:
        print(f"Erro: {error}", file=sys.stderr)
        return 1
    for message in messages + [d.message for d in diagnostics]:
        print(message, file=sys.stderr)
    return 1 if any(d.level == "error" for d in diagnostics) else 0


def _project(spec: dict, folder: str | Path) -> Project:
    project = from_dict(copy.deepcopy(spec))
    for source in project.sources:
        source.path = os.path.normpath(Path(folder) / source.path)
    return project
