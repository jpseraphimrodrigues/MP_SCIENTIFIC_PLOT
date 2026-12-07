from collections.abc import Callable
from pathlib import Path

import pandas as pd

from ..models import Project
from .importer import ImportFailure, read_table
from .transforms import evaluate


def load_data(
    project: Project,
) -> tuple[dict[str, pd.DataFrame], dict[str, dict[str, str]], list[str]]:
    """Sources plus declared transformations: the tables and units the renderer consumes."""
    raw, messages = load_tables(project)
    units = {source.id: source.units for source in project.sources}
    tables, units, notes = evaluate(project.transforms, raw, units)
    return tables, units, messages + notes


def load_tables(
    project: Project, cancelled: Callable[[], bool] = lambda: False
) -> tuple[dict[str, pd.DataFrame], list[str]]:
    """Load every source; a broken one is reported and left out so it can be relocated."""
    tables: dict[str, pd.DataFrame] = {}
    messages: list[str] = []
    for source in project.sources:
        name = Path(source.path).name
        try:
            table = read_table(source.path, source.options, cancelled=cancelled)
        except ImportFailure as error:
            messages.append(f"{name}: não foi possível carregar. {error}")
            continue
        tables[source.id] = table.data
        if source.sha256 and table.sha256 != source.sha256:
            messages.append(f"{name}: o arquivo mudou desde que o projeto foi salvo.")
        if table.rejected:
            lines = ", ".join(str(line) for line, _ in table.rejected[:10])
            messages.append(f"{name}: {len(table.rejected)} linha(s) rejeitada(s) ({lines}).")
    return tables, messages
