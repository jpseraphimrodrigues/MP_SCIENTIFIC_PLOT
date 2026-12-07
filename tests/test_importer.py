import hashlib

import numpy as np
import pandas as pd
import pytest

from scientific_plot_studio.data import ImportFailure, read_table, sniff
from scientific_plot_studio.models import ImportOptions

BR = ImportOptions(sep=";", decimal=",")


def write(tmp_path, text, encoding="utf-8"):
    path = tmp_path / "d.csv"
    path.write_bytes(text.encode(encoding))
    return path


def test_d01_semicolon_decimal_comma_bom_and_original_untouched(tmp_path):
    path = write(tmp_path, "hora;v\n0;1,05\n1;-0,5\n", "utf-8-sig")
    before = path.read_bytes()
    options, warnings = sniff(path)
    table = read_table(path, options)
    assert (options.sep, options.decimal, warnings) == (";", ",", [])
    assert list(table.data.columns) == ["hora", "v"]
    assert table.data["v"].tolist() == [1.05, -0.5]
    assert path.read_bytes() == before
    assert table.sha256 == hashlib.sha256(before).hexdigest()


def test_d02_duplicate_headers_nulls_and_bad_lines_are_reported(tmp_path):
    path = write(tmp_path, "a;a;a#2\n1;NA;3\n1;2\n4;5;6\n")
    table = read_table(path, BR)
    assert list(table.data.columns) == ["a", "a#2", "a#2#2"]
    assert table.data["a"].tolist() == [1, 4]
    assert np.isnan(table.data["a#2"][0])
    assert [line for line, _ in table.rejected] == [3]


def test_text_in_numeric_column_is_never_coerced_to_missing(tmp_path):
    table = read_table(write(tmp_path, "v\n1\n2\n3\nerro\n"), BR)
    assert table.data["v"].tolist() == ["1", "2", "3", "erro"]
    assert any("'v'" in w and "erro" in w for w in table.warnings)


def test_dot_is_not_silently_read_as_thousands(tmp_path):
    options = ImportOptions(sep=";", decimal=",", thousands=".")
    table = read_table(write(tmp_path, "a;b\n1.234,5;1.5\n2;2\n"), options)
    assert table.data["a"].tolist() == [1234.5, 2.0]
    assert table.data["b"].tolist() == ["1.5", "2"]


def test_iso_dates_are_parsed_and_ambiguous_dates_are_not(tmp_path):
    path = write(tmp_path, "iso;br\n2022-01-25 13:00;25/01/2022\n")
    table = read_table(path, BR)
    assert table.data["iso"][0] == pd.Timestamp("2022-01-25 13:00")
    assert table.data["br"][0] == "25/01/2022"
    informed = read_table(path, ImportOptions(sep=";", date_format="%d/%m/%Y"))
    assert informed.data["br"][0] == pd.Timestamp("2022-01-25")


def test_header_line_and_units_row(tmp_path):
    path = write(tmp_path, "relatório\nh;v\n-;pu\n0;1\n")
    table = read_table(path, ImportOptions(sep=";", header_line=2, skip_after_header=1))
    assert table.data.to_dict("list") == {"h": [0], "v": [1]}


def test_preview_limit_is_flagged(tmp_path):
    table = read_table(write(tmp_path, "v\n1\n2\n3\n"), BR, max_rows=2)
    assert (len(table.data), table.truncated) == (2, True)


@pytest.mark.parametrize(
    "content,encoding",
    [("", "utf-8"), ("a;b\n", "utf-8"), ('a;b\n"1;2\n3;4\n', "utf-8"), ("é\n1\n", "latin-1")],
)
def test_unreadable_files_raise_a_message(tmp_path, content, encoding):
    with pytest.raises(ImportFailure):
        read_table(write(tmp_path, content, encoding), BR)


def test_sniff_warns_about_mixed_decimal_marks(tmp_path):
    _, warnings = sniff(write(tmp_path, "a;b\n1,5;2.5\n"))
    assert warnings


def test_invalid_date_format_is_a_message_not_a_crash(tmp_path):
    path = write(tmp_path, "d\nontem\n")
    with pytest.raises(ImportFailure, match="data"):
        read_table(path, ImportOptions(date_format="%Q"))


def test_sniff_survives_a_giant_field(tmp_path):
    _, warnings = sniff(write(tmp_path, "a;b\n" + "x" * 200_000 + ";1\n"))
    assert warnings


def test_huge_integers_stay_numeric_or_text_never_missing(tmp_path):
    table = read_table(write(tmp_path, "v\n99999999999999999999999\n1\n"), BR)
    assert table.data["v"].notna().all()
    assert float(table.data["v"][0]) == pytest.approx(1e23)


def test_a_quoted_cell_with_two_numbers_stays_text(tmp_path):
    path = tmp_path / "a.csv"
    path.write_bytes(b'a;b\n"1\n2";1\n3;2\n')  # same bytes on every system
    table = read_table(path, ImportOptions(sep=";"))
    assert table.data["a"].tolist() == ["1\n2", "3"]
    assert table.data["b"].tolist() == [1, 2]
