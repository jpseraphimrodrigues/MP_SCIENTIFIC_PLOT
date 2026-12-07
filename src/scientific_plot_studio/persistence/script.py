"""Write a Python file that reproduces the figure. Nothing in it is executed here."""

import os
from pathlib import Path
from pprint import pformat

from ..models import Project, to_dict
from .atomic import atomic_path

HEADER = '''"""Figura gerada pelo Scientific Plot Studio.

Requer o pacote scientific-plot-studio (com Matplotlib, pandas e NumPy). Na pasta do programa:

    uv run python CAMINHO/DESTE_SCRIPT.py figura.png

Os arquivos de dados são procurados em relação à pasta deste script (campo "path" em SPEC).
O script não sobrescreve arquivos. Para ajustar a figura por código, use build() no lugar de run().
"""

import sys
from pathlib import Path

from scientific_plot_studio.script import build, run
'''

FOOTER = """
if __name__ == "__main__":
    sys.exit(run(SPEC, Path(__file__).parent, sys.argv[1:]))
"""


def write_script(project: Project, path: str | Path) -> list[str]:
    """Return what the user still has to do (data files to copy next to the script)."""
    path = Path(path).resolve()
    project.validate()
    spec = to_dict(project)
    notes: list[str] = []
    used: set[str] = set()
    for source, stored in zip(project.sources, spec["sources"], strict=True):
        data = Path(source.path).resolve()
        if data.is_relative_to(path.parent):
            stored["path"] = Path(os.path.relpath(data, path.parent)).as_posix()
        else:  # never write folders of this computer into a file meant to be shared
            name = data.name if data.name not in used else f"{source.id}_{data.name}"
            stored["path"] = name
            notes.append(f"Copie {data.name} para a pasta do script com o nome {name}.")
        used.add(stored["path"])
    # pformat of plain dicts, lists, strings and numbers: every value is an escaped literal
    body = pformat(spec, width=96, sort_dicts=False)
    with atomic_path(path) as temporary:
        temporary.write_text(f"{HEADER}\nSPEC = {body}\n{FOOTER}", encoding="utf-8")
    return notes
