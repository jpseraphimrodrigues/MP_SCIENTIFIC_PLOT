"""Read delimited text without ever dropping or reinterpreting data silently."""

import csv
import hashlib
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from itertools import islice
from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.dates import date2num

from ..models import ImportOptions

MAX_FILE_BYTES = 500 * 1024 * 1024
CHECK_EVERY = 5000  # rows between two looks at the cancel button
ISO_DATE = r"\d{4}-\d{2}-\d{2}(?:[ T]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?)?"


class ImportFailure(Exception):
    """The file cannot be imported (message is shown to the user)."""


class ImportCancelled(Exception):
    """The user gave up while the file was being read."""


@dataclass
class Table:
    data: pd.DataFrame
    rejected: list[tuple[int, str]] = field(default_factory=list)  # (file line, reason)
    warnings: list[str] = field(default_factory=list)
    sha256: str = ""  # empty for truncated previews
    truncated: bool = False


def read_table(
    path: str | Path,
    options: ImportOptions,
    max_rows: int | None = None,
    cancelled: Callable[[], bool] = lambda: False,
) -> Table:
    path = Path(path)
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            raise ImportFailure("Arquivo maior que 500 MB não é suportado.")
        with path.open("r", encoding=options.encoding, newline="") as stream:
            table = _parse(stream, options, max_rows, cancelled)
        if not table.truncated:
            with path.open("rb") as stream:
                table.sha256 = hashlib.file_digest(stream, "sha256").hexdigest()
    except OSError as error:
        raise ImportFailure(f"Não foi possível ler o arquivo: {error.strerror}") from error
    except UnicodeError as error:
        raise ImportFailure(
            "Codificação incorreta para este arquivo. Tente Latin-1 ou Windows-1252."
        ) from error
    return table


def _stop_if(cancelled: Callable[[], bool]) -> None:
    if cancelled():
        raise ImportCancelled


def _parse(stream, options: ImportOptions, max_rows: int | None, cancelled) -> Table:
    # strict: an unclosed quote must fail instead of swallowing the rest of the file
    reader = csv.reader(stream, delimiter=options.sep, strict=True)
    names: list[str] | None = None
    rows: list[list[str]] = []
    rejected: list[tuple[int, str]] = []
    to_skip = options.skip_after_header
    blank = 0
    truncated = False
    try:
        for record in reader:
            if names is None and options.header_line:
                if reader.line_num >= options.header_line:
                    names = record
                continue
            if to_skip:
                to_skip -= 1
                continue
            if not record:
                blank += 1
                continue
            if names is None:
                names = [""] * len(record)
            if len(record) != len(names):
                reason = f"{len(record)} campos, esperados {len(names)}"
                rejected.append((reader.line_num, reason))
                continue
            if max_rows is not None and len(rows) >= max_rows:
                truncated = True
                break
            rows.append(record)
            if len(rows) % CHECK_EVERY == 0:
                _stop_if(cancelled)
    except csv.Error as error:
        raise ImportFailure(f"CSV malformado perto da linha {reader.line_num}: {error}") from error
    if not names or not rows:
        raise ImportFailure("Nenhuma linha de dados encontrada com essas opções.")
    if any("\x00" in name for name in names):
        raise ImportFailure("O arquivo não é texto na codificação escolhida (UTF-16?).")

    warnings = [f"{blank} linha(s) em branco ignorada(s)."] if blank else []
    columns = {}
    for name, values in zip(_unique_names(names), zip(*rows, strict=True), strict=True):
        _stop_if(cancelled)
        stripped = pd.Series([value.strip() for value in values], dtype=object)
        columns[name] = _convert(name, stripped, options, warnings)
    return Table(pd.DataFrame(columns), rejected, warnings, truncated=truncated)


def _unique_names(names: list[str]) -> list[str]:
    """Column ids: the original header; repeats get #2, #3... in order of appearance."""
    result: list[str] = []
    used: set[str] = set()
    for position, original in enumerate(names, start=1):
        base = original.strip() or f"coluna_{position}"
        name, count = base, 1
        while name in used:
            count += 1
            name = f"{base}#{count}"
        used.add(name)
        result.append(name)
    return result


def _number_pattern(options: ImportOptions) -> str:
    decimal = re.escape(options.decimal)
    integer = r"\d+"
    if options.thousands:
        integer = rf"(?:\d{{1,3}}(?:{re.escape(options.thousands)}\d{{3}})+|\d+)"
    mantissa = rf"(?:{integer}(?:{decimal}\d*)?|{decimal}\d+)"
    return rf"[+-]?(?:{mantissa}(?:[eE][+-]?\d+)?|[iI]nf(?:inity)?)"


def _all_match(joined: str, cells: int, pattern: str) -> bool:
    """One regex pass over the whole column: far faster than one call per cell."""
    if joined.count("\n") != cells:  # a cell with a line break is not a number
        return False
    return re.fullmatch(rf"(?>(?:{pattern})\n)*+", joined) is not None


def _convert(name: str, text: pd.Series, options: ImportOptions, warnings: list[str]) -> pd.Series:
    missing = text.isin(options.na_values) | (text == "")
    present = text[~missing]
    if present.empty:
        return pd.Series(np.nan, index=text.index)

    pattern = _number_pattern(options)
    joined = "\n".join(present) + "\n"
    if _all_match(joined, len(present), pattern):
        if re.search(r"(?m)^[+-]?0\d", joined):
            warnings.append(
                f"Coluna '{name}': há zero à esquerda; os valores foram lidos como número."
            )
        cleaned = present
        if options.thousands:
            cleaned = cleaned.str.replace(options.thousands, "", regex=False)
        if options.decimal != ".":
            cleaned = cleaned.str.replace(options.decimal, ".", regex=False)
        values = pd.to_numeric(cleaned).reindex(text.index)
        if values.dtype.kind == "f" and np.isinf(values).any():
            warnings.append(f"Coluna '{name}': contém valores infinitos.")
        return values

    dates = _parse_dates(present, options.date_format)
    if dates is not None:
        return dates.reindex(text.index)

    numeric = present.str.fullmatch(pattern)
    if numeric.mean() > 0.5:
        bad = present[~numeric]
        warnings.append(
            f"Coluna '{name}': {len(bad)} valor(es) não numérico(s) (ex.: '{bad.iloc[0]}'); "
            "mantida como texto."
        )
    return text.mask(missing)


def _parse_dates(present: pd.Series, date_format: str) -> pd.Series | None:
    if date_format:
        try:
            parsed = pd.to_datetime(present, format=date_format, errors="coerce")
        except ValueError as error:
            raise ImportFailure(f"Formato de data inválido '{date_format}': {error}") from error
    elif present.str.fullmatch(ISO_DATE).all():
        parsed = pd.to_datetime(present, format="ISO8601", errors="coerce")
    else:
        return None
    return None if parsed.isna().any() else parsed


def sniff(path: str | Path) -> tuple[ImportOptions, list[str]]:
    """Propose delimiter, encoding and decimal mark. The user confirms in the import dialog."""
    warnings: list[str] = []
    try:
        with Path(path).open("rb") as stream:
            raw = b"".join(islice(iter(lambda: stream.readline(65536), b""), 200))
    except OSError as error:
        raise ImportFailure(f"Não foi possível ler o arquivo: {error.strerror}") from error
    options = ImportOptions()
    try:
        text = raw.decode(options.encoding)
    except UnicodeDecodeError:
        options.encoding = "cp1252"
        text = raw.decode("cp1252", errors="replace")
        warnings.append("O arquivo não é UTF-8; proposta: Windows-1252. Confira os acentos.")

    lines = text.splitlines()
    candidates = {}
    for sep in (";", "\t", ","):
        try:
            rows = [row for row in csv.reader(lines, delimiter=sep) if row]
        except csv.Error:
            continue
        if rows and len(rows[0]) > 1:
            share = sum(len(row) == len(rows[0]) for row in rows) / len(rows)
            if share > 0.5:  # bad lines are reported by read_table, not a reason to give up
                candidates[sep] = (share, rows)
    if not candidates:
        warnings.append("Delimitador não identificado; confira a prévia.")
        return options, warnings
    # most consistent wins; ties keep the order ';', tab, ','
    options.sep = max(candidates, key=lambda sep: candidates[sep][0])
    if ";" in candidates and "\t" in candidates:
        warnings.append("Delimitador ambíguo (';' ou tabulação); confira a prévia.")

    if options.sep != ",":
        cells = [cell.strip() for row in candidates[options.sep][1][1:] for cell in row]
        comma = any(re.fullmatch(r"[+-]?\d+,\d+", cell) for cell in cells)
        dot = any(re.fullmatch(r"[+-]?\d+\.\d+", cell) for cell in cells)
        if comma:
            options.decimal = ","
        if comma and dot:
            warnings.append("Há números com vírgula e com ponto; confira o separador decimal.")
    return options, warnings


def parse_date(text: str) -> float | None:
    """Matplotlib date number of an ISO date, or None."""
    if not re.fullmatch(ISO_DATE, text.strip()):
        return None
    try:
        return float(date2num(pd.Timestamp(text.strip())))
    except ValueError:
        return None
