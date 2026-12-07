from pathlib import Path

import pandas as pd

from ..models import Project
from .importer import ImportFailure, read_table


def load_tables(project: Project) -> tuple[dict[str, pd.DataFrame], list[str]]:
    """Load every source; a broken one is reported and left out so it can be relocated."""
    tables: dict[str, pd.DataFrame] = {}
    messages: list[str] = []
    for source in project.sources:
        name = Path(source.path).name
        try:
            table = read_table(source.path, source.options)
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
