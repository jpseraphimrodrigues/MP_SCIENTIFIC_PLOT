"""Evaluate the declared transformations on copies of the tables. No expressions, no eval."""

from collections.abc import Mapping, Sequence
from dataclasses import replace

import numpy as np
import pandas as pd

from ..models import TransformSpec
from .filters import filter_mask
from .statistics import HOURS_PER, elapsed_hours, numbers

MAX_ROWS = 5_000_000
ROW_FUNCTIONS = {
    "sum": np.sum,
    "product": np.prod,
    "row_min": np.min,
    "row_max": np.max,
    "row_mean": np.mean,
}

Tables = dict[str, pd.DataFrame]
Units = dict[str, dict[str, str]]


class TransformError(ValueError):
    """The transformation cannot be applied (message is shown to the user)."""


def evaluate(
    transforms: Sequence[TransformSpec],
    tables: Mapping[str, pd.DataFrame],
    units: Mapping[str, Mapping[str, str]],
) -> tuple[Tables, Units, list[str]]:
    """Return new dictionaries with derived columns and tables, plus what the user should know.

    Order does not matter: each transform runs once its inputs exist. The ones that never get
    their inputs (missing column, cycle) are reported and left out.
    """
    tables = dict(tables)
    units = {key: dict(value) for key, value in units.items()}
    messages: list[str] = []
    pending = list(transforms)
    while pending:
        ready = [spec for spec in pending if _ready(spec, tables, pending)]
        if not ready:
            break
        spec = ready[0]
        pending.remove(spec)
        try:
            notes = _apply(spec, tables, units)
        except (ValueError, TypeError, MemoryError) as error:
            messages.append(f"Transformação '{spec.output}' não aplicada: {error}")
            continue
        messages += [f"Transformação '{spec.output}': {note}" for note in notes]
    messages += [
        f"Transformação '{spec.output}' não aplicada: entrada ausente ou ciclo de dependências."
        for spec in pending
    ]
    return tables, units, messages


def _ready(spec: TransformSpec, tables: Tables, pending: list[TransformSpec]) -> bool:
    for table_id, needed in spec.reads().items():
        if table_id not in tables:
            return False
        awaited = {
            other.output
            for other in pending
            if other is not spec and other.adds_column and other.source == table_id
        }
        # a new table takes every column along, so it waits for all derived ones
        if awaited and not spec.adds_column:
            return False
        if any(c in awaited and c not in tables[table_id].columns for c in needed):
            return False
    return True


def _apply(spec: TransformSpec, tables: Tables, units: Units) -> list[str]:
    if spec.op in ("range", "join", "filter", "group", "resample", "pivot", "unpivot"):
        build = _range if spec.op == "range" else _table
        result, new_units, notes = build(spec, tables, units)
    elif len(set(spec.column_tables())) > 1:
        result, new_units, notes = _combined(spec, tables, units)
    else:
        source = spec.column_tables()[0]
        table, declared = tables[source], units.get(source, {})
        if spec.output in table.columns:
            raise TransformError(f"a coluna '{spec.output}' já existe")
        values, unit, notes = _column(spec, table, declared)
        result = table.assign(**{spec.output: values})
        new_units = dict(declared)
        if spec.unit or unit:
            new_units[spec.output] = spec.unit or unit
    if spec.adds_column:
        tables[spec.source] = result
        units[spec.source] = new_units
    else:
        tables[spec.id] = result.reset_index(drop=True)
        units[spec.id] = {c: u for c, u in new_units.items() if u and c in result.columns}
    return notes


def _keyed(tables: Tables, table_id: str, key: str, column: str) -> pd.DataFrame:
    table = tables[table_id]
    for name in (key, column):
        if name not in table.columns:
            raise TransformError(f"coluna '{name}' não existe")
    return table


def _same_kind(keys: list[pd.Series]) -> None:
    kinds = sorted({_kind(key) for key in keys})
    if len(kinds) > 1:
        raise TransformError(f"chaves de tipos diferentes ({' e '.join(kinds)})")


def _free_name(name: str, taken) -> str:
    free, count = name, 1
    while free in taken:
        count += 1
        free = f"{name} ({count})"
    return free


def _combined(spec: TransformSpec, tables: Tables, units: Units):
    """Columns of several tables, aligned by their keys, then computed row by row."""
    pairs = list(zip(spec.column_tables(), spec.columns, strict=True))
    keys = {}
    for table_id, column in pairs:
        key = spec.keys[table_id]
        values = _keyed(tables, table_id, key, column)[key]
        if values.isna().any():
            raise TransformError(f"há chaves ausentes em '{key}'")
        if values.duplicated().any():
            raise TransformError(f"há chaves repetidas em '{key}'; filtre ou resuma antes")
        keys[table_id] = values
    _same_kind(list(keys.values()))
    order = pd.unique(pd.concat(keys.values(), ignore_index=True))  # of appearance
    name = spec.keys[pairs[0][0]]
    result = pd.DataFrame({name: order})
    declared, used = {}, []
    if unit := units.get(pairs[0][0], {}).get(name, ""):
        declared[name] = unit
    for table_id, column in pairs:
        series = pd.Series(tables[table_id][column].to_numpy(), index=keys[table_id])
        label = _free_name(column, result.columns)
        result[label] = series.reindex(order).to_numpy()
        used.append(label)
        if unit := units.get(table_id, {}).get(column, ""):
            declared[label] = unit
    if spec.output in result.columns:
        raise TransformError(f"a coluna '{spec.output}' já existe")
    values, unit, notes = _column(replace(spec, columns=used), result, declared)
    result[spec.output] = values
    if spec.unit or unit:
        declared[spec.output] = spec.unit or unit
    common = pd.Series(order)
    for key in keys.values():
        common = common[common.isin(key)]
    apart = len(order) - len(common)
    if apart:
        notes.append(f"{apart} chave(s) não existem em todas as fontes e ficam sem resultado")
    return result, declared, notes


def _range(spec: TransformSpec, tables: Tables, units: Units):
    """For each key, the smallest and the largest value of all chosen columns and rows."""
    parts, keys, declared = [], [], set()
    absent = unkeyed = 0
    name = ""
    for table_id, column in zip(spec.column_tables(), spec.columns, strict=True):
        key = spec.keys.get(table_id) or spec.by
        table = _keyed(tables, table_id, key, column)
        if column == key:
            raise TransformError("a coluna das chaves não pode entrar na faixa")
        name = name or key
        values = pd.Series(numbers(table, column))
        absent += int(values.isna().sum())
        unkeyed += int(table[key].isna().sum())
        keys.append(table[key])
        parts.append(pd.DataFrame({"key": table[key].to_numpy(), "value": values.to_numpy()}))
        declared.add(units.get(table_id, {}).get(column, ""))
    declared.discard("")
    if len(declared) > 1:
        raise TransformError(f"unidades incompatíveis ({', '.join(sorted(declared))})")
    if name in ("menor", "maior"):
        raise TransformError(f"renomeie a coluna '{name}' no CSV: a faixa usa esse nome")
    _same_kind(keys)
    if sum(map(len, parts)) > MAX_ROWS:
        raise TransformError("há valores demais para a faixa")
    long = pd.concat(parts, ignore_index=True)
    grouped = long.groupby("key", sort=False)["value"]
    result = pd.DataFrame({"menor": grouped.min(), "maior": grouped.max()})
    result.index.name = name
    notes = []
    if absent:
        notes.append(f"{absent} valor(es) ausente(s) fora da faixa")
    if unkeyed:
        notes.append(f"{unkeyed} linha(s) sem chave ficaram fora")
    unit = next(iter(declared), "")
    return result.reset_index(), {"menor": unit, "maior": unit}, notes


def _column(spec: TransformSpec, table: pd.DataFrame, declared) -> tuple[np.ndarray, str, list]:
    values = [numbers(table, name) for name in spec.columns]
    unit = [declared.get(name, "") for name in spec.columns]
    first = values[0]
    notes: list[str] = []
    missing = ~np.logical_and.reduce([np.isfinite(v) for v in values])
    if missing.any():
        notes.append(f"{missing.sum()} linha(s) com valor ausente ficaram sem resultado")

    if spec.op in ("sum", "difference", "row_min", "row_max", "row_mean"):
        if len({u for u in unit if u}) > 1:
            raise TransformError(f"unidades incompatíveis ({', '.join(sorted(set(unit)))})")
        common = next((u for u in unit if u), "")
        if spec.op == "difference":
            result = first - values[1]
        else:
            result = ROW_FUNCTIONS[spec.op](np.stack(values), axis=0)
        return np.where(missing, np.nan, result), common, notes
    if spec.op == "product":
        result = np.prod(np.stack(values), axis=0)
        return np.where(missing, np.nan, result), "·".join(u for u in unit if u), notes
    if spec.op == "ratio":
        zero = values[1] == 0
        if zero.any():
            notes.append(f"{zero.sum()} divisão(ões) por zero ficaram sem resultado")
        result = np.divide(first, values[1], out=np.full(len(first), np.nan), where=~zero)
        same = unit[0] == unit[1]
        label = "" if same else f"{unit[0] or '1'}/{unit[1] or '1'}"
        return np.where(missing, np.nan, result), label, notes
    if spec.op == "scale":
        return first * spec.factor + spec.offset, unit[0], notes
    if spec.op == "normalize":
        nominal = spec.nominal
        if nominal is None:
            present = first[np.isfinite(first)]
            if not present.size or present.max() <= 0:
                raise TransformError("não há máximo positivo; informe um valor nominal")
            nominal = float(present.max())
            notes.append(f"normalizado pelo máximo {nominal:g}")
        return first / nominal, "", notes
    if spec.op == "cumsum":
        if missing.any():
            notes.append("a acumulação para na primeira lacuna")
        return np.cumsum(first), unit[0], notes  # NaN propagates on purpose
    return _calculus(spec, table, first, unit[0], notes)


def _calculus(spec, table, y, unit: str, notes: list) -> tuple[np.ndarray, str, list]:
    time, hours = elapsed_hours(table, spec.x, spec.time_unit)
    steps = np.diff(hours)
    if (steps <= 0).any():
        raise TransformError("o tempo precisa ser estritamente crescente (Δt > 0)")
    if not np.isfinite(hours).all():
        notes.append("há instantes ausentes; os resultados vizinhos ficam sem valor")
    result = np.full(len(y), np.nan)
    if spec.op == "derivative":
        change = np.diff(y)
        result[1:] = np.divide(change, steps / HOURS_PER[spec.time_unit])
        result[~np.isfinite(result)] = np.nan
        return result, f"{unit or '1'}/{spec.time_unit}", notes
    if spec.method == "trapezoid":
        areas = (y[1:] + y[:-1]) / 2 * steps
    else:
        areas = (y[:-1] if spec.method == "left" else y[1:]) * steps
    if len(result):
        result[0] = 0.0
        result[1:] = np.cumsum(areas)
    if not np.isfinite(areas).all():
        notes.append("a integral acumulada para na primeira lacuna")
    return result, f"{unit}·h" if unit else "", notes


def _table(spec: TransformSpec, tables: Tables, units: Units):
    table = tables[spec.source]
    declared = dict(units.get(spec.source, {}))
    if spec.op == "filter":
        mask = filter_mask(table, spec.filters)
        return table[mask], declared, [f"{mask.sum()} de {len(table)} linhas"]
    if spec.op == "join":
        return _join(spec, tables, units)
    if spec.op == "pivot":
        return _pivot(spec, table, declared)
    for name in [*spec.columns, spec.by, spec.key, spec.x]:
        if name and name not in table.columns:
            raise TransformError(f"coluna '{name}' não existe")
    if spec.op == "unpivot":
        if len({declared.get(c, "") for c in spec.columns} - {""}) > 1:
            raise TransformError("as colunas têm unidades diferentes")
        if spec.key in ("variável", "valor"):
            raise TransformError(f"renomeie a coluna '{spec.key}' no CSV")
        if len(table) * len(spec.columns) > MAX_ROWS:
            raise TransformError("o resultado teria linhas demais")
        result = table.melt(spec.key, spec.columns, "variável", "valor")
        unit = next((declared[c] for c in spec.columns if declared.get(c)), "")
        return result, {spec.key: declared.get(spec.key, ""), "valor": unit}, []
    if spec.op == "group":
        if spec.by in spec.columns:
            raise TransformError("a coluna de agrupamento não pode ser agregada")
        return _aggregate(spec, table, table[spec.by], declared, spec.by)
    return _resample(spec, table, declared)


def _aggregate(spec, table, keys: pd.Series, declared, key_name: str):
    notes = []
    for name in spec.columns:
        if spec.agg not in ("first", "last", "count"):
            numbers(table, name)
    absent = int(table[spec.columns].isna().sum().sum())
    if absent:
        notes.append(f"{absent} valor(es) ausente(s) fora da agregação")
    if keys.isna().any():
        notes.append(f"{keys.isna().sum()} linha(s) sem chave ficaram fora")
    grouped = table[spec.columns].groupby(keys, sort=False)
    if spec.agg == "sum":
        result = grouped.sum(min_count=1)  # an empty group is missing, not zero
    else:
        result = grouped.agg(spec.agg)
    result.index.name = key_name
    if spec.agg == "count":
        declared = {key_name: declared.get(key_name, "")}
    return result.reset_index(), declared, notes


def _resample(spec, table, declared):
    time = table[spec.x]
    if spec.x in spec.columns:
        raise TransformError("a coluna de tempo não pode ser agregada")
    if time.isna().all():
        raise TransformError("a coluna de tempo está vazia")
    if pd.api.types.is_datetime64_any_dtype(time):
        start = time.min().floor("D")
        offsets = (time - start).dt.total_seconds() / 3600
        width = spec.width * HOURS_PER[spec.time_unit]
    else:
        numbers(table, spec.x)
        start, offsets, width = 0.0, time.astype(float), spec.width
    bins = np.floor(offsets / width + 1e-9)
    low, high = bins.min(), bins.max()
    if high - low + 1 > MAX_ROWS:
        raise TransformError("o intervalo é pequeno demais para esse período")
    result, declared, notes = _aggregate(spec, table, bins.rename("_bin"), declared, "_bin")
    full = pd.DataFrame({"_bin": np.arange(low, high + 1)})
    result = full.merge(result, how="left", on="_bin")
    edges = result.pop("_bin") * width
    if pd.api.types.is_datetime64_any_dtype(time):
        edges = start + pd.to_timedelta(edges, unit="h")
    result.insert(0, spec.x, edges)
    notes.append("cada linha é rotulada pelo início do intervalo")
    return result, declared, notes


def _join(spec, tables: Tables, units: Units):
    left, right = tables[spec.source], tables[spec.other]
    for table, key in ((left, spec.key), (right, spec.other_key)):
        if key not in table.columns:
            raise TransformError(f"coluna-chave '{key}' não existe")
        if table[key].isna().any():
            raise TransformError(f"há chaves ausentes em '{key}'")
        if table[key].duplicated().any():
            raise TransformError(f"há chaves repetidas em '{key}'; agrupe antes de juntar")
    kinds = [_kind(left[spec.key]), _kind(right[spec.other_key])]
    if kinds[0] != kinds[1]:
        raise TransformError(f"chaves de tipos diferentes ({kinds[0]} e {kinds[1]})")

    # the right key becomes the left key; other repeated names get a visible suffix
    names = {spec.other_key: spec.key}
    for column in right.columns:
        if column == spec.other_key:
            continue
        name, count = column, 1
        while name in left.columns or name in names.values():
            count += 1
            name = f"{column} ({count})"
        names[column] = name
    result = left.merge(right.rename(columns=names), how=spec.how, on=spec.key)

    common = int(left[spec.key].isin(right[spec.other_key]).sum())
    notes = [
        f"{common} chave(s) em comum; {len(left) - common} linha(s) da primeira e "
        f"{len(right) - common} linha(s) da segunda sem correspondência"
        + (" (descartadas)" if spec.how == "inner" else "")
    ]
    if spec.how == "outer":
        notes.append("resultado ordenado pela chave")
    new_units = dict(units.get(spec.source, {}))
    for column, unit in units.get(spec.other, {}).items():
        if column != spec.other_key and column in names:
            new_units[names[column]] = unit
    return result, new_units, notes


def _kind(column: pd.Series) -> str:
    if pd.api.types.is_datetime64_any_dtype(column):
        return "data"
    return "número" if pd.api.types.is_numeric_dtype(column) else "texto"


def _pivot(spec, table: pd.DataFrame, declared):
    value = spec.columns[0]
    for name in (spec.key, spec.by, value):
        if name not in table.columns:
            raise TransformError(f"coluna '{name}' não existe")
    if len({spec.key, spec.by, value}) < 3:
        raise TransformError("chave, nomes e valores precisam ser colunas diferentes")
    if table[spec.key].isna().any() or table[spec.by].isna().any():
        raise TransformError("há chaves ou nomes ausentes")
    if table.duplicated([spec.key, spec.by]).any():
        raise TransformError("há células repetidas; agrupe antes (nada é agregado sozinho)")
    names = pd.unique(table[spec.by])
    if len(names) > 500:
        raise TransformError("seriam criadas colunas demais")
    keys = pd.unique(table[spec.key])
    wide = table.pivot(index=spec.key, columns=spec.by, values=value)
    wide = wide.reindex(index=keys, columns=names)  # order of appearance, not sorted
    wide.columns = [str(name) for name in names]
    if spec.key in wide.columns or wide.columns.duplicated().any():
        raise TransformError("os nomes das novas colunas se repetem")
    wide.index.name = spec.key
    unit = declared.get(value, "")
    new_units = {str(name): unit for name in names}
    if declared.get(spec.key):
        new_units[spec.key] = declared[spec.key]
    return wide.reset_index(), new_units, []
