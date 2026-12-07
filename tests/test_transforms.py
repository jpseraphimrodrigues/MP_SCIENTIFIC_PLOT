import numpy as np
import pandas as pd
import pytest

from scientific_plot_studio.data.transforms import evaluate
from scientific_plot_studio.models import (
    FilterSpec,
    Project,
    SpecError,
    TransformSpec,
    from_dict,
    to_dict,
)

NAN = np.nan


def run(spec, units=None, **tables):
    tables = {name: pd.DataFrame(data) for name, data in tables.items()}
    return evaluate([spec], tables, units or {})


def column(spec, units=None, **tables):
    tables_out, units_out, messages = run(spec, units, **tables)
    values = tables_out["s"][spec.output].to_numpy(dtype=float)
    return values, units_out.get("s", {}).get(spec.output, ""), messages


def op(name, columns=(), **fields):
    return TransformSpec(id="t", op=name, source="s", columns=list(columns), output="r", **fields)


DATA = {"a": [1.0, 2.0, NAN], "b": [4.0, 0.0, 6.0]}


@pytest.mark.parametrize(
    "name, expected",
    [
        ("sum", [5, 2, NAN]),
        ("difference", [-3, 2, NAN]),
        ("product", [4, 0, NAN]),
        ("row_min", [1, 0, NAN]),
        ("row_max", [4, 2, NAN]),
        ("row_mean", [2.5, 1, NAN]),
    ],
)
def test_row_operations_keep_missing_values_missing(name, expected):
    values, _, messages = column(op(name, ["a", "b"]), s=DATA)
    np.testing.assert_allclose(values, expected)
    assert any("ausente" in m for m in messages)


def test_division_by_zero_is_missing_and_reported():
    values, unit, messages = column(op("ratio", ["a", "b"]), {"s": {"a": "kW", "b": "V"}}, s=DATA)
    np.testing.assert_allclose(values, [0.25, NAN, NAN])
    assert unit == "kW/V"
    assert any("zero" in m for m in messages)


def test_incompatible_units_block_a_sum():
    tables, _, messages = run(op("sum", ["a", "b"]), {"s": {"a": "kW", "b": "W"}}, s=DATA)
    assert "r" not in tables["s"]
    assert any("unidades" in m for m in messages)


def test_the_original_table_is_not_changed():
    original = pd.DataFrame(DATA)
    evaluate([op("sum", ["a", "b"])], {"s": original}, {})
    assert list(original.columns) == ["a", "b"]


def test_an_existing_column_is_never_overwritten():
    spec = TransformSpec(id="t", op="sum", source="s", columns=["a", "b"], output="a")
    tables, _, messages = run(spec, s=DATA)
    assert tables["s"]["a"].iloc[0] == 1
    assert any("já existe" in m for m in messages)


def test_scale_offset_declares_the_new_unit():
    spec = op("scale", ["a"], factor=1000.0, offset=1.0, unit="W")
    values, unit, _ = column(spec, {"s": {"a": "kW"}}, s=DATA)
    np.testing.assert_allclose(values, [1001, 2001, NAN])
    assert unit == "W"


def test_normalize_by_maximum_or_declared_nominal():
    np.testing.assert_allclose(column(op("normalize", ["a"]), s=DATA)[0], [0.5, 1, NAN])
    np.testing.assert_allclose(
        column(op("normalize", ["a"], nominal=4.0), s=DATA)[0], [0.25, 0.5, NAN]
    )


def test_accumulation_stops_at_a_gap():
    values, _, messages = column(op("cumsum", ["a"]), s={"a": [1.0, NAN, 3.0]})
    np.testing.assert_allclose(values, [1, NAN, NAN])
    assert any("lacuna" in m for m in messages)


def test_derivative_uses_the_chosen_time_unit():
    spec = op("derivative", ["p"], x="t", time_unit="h")
    values, unit, _ = column(
        spec, {"s": {"p": "kW"}}, s={"t": [0.0, 0.5, 2.0], "p": [0.0, 5.0, 2.0]}
    )
    np.testing.assert_allclose(values, [NAN, 10, -2])
    assert unit == "kW/h"


def test_derivative_of_dates():
    times = pd.to_datetime(["2022-01-25 00:00", "2022-01-25 00:30"])
    spec = op("derivative", ["p"], x="t", time_unit="min")
    values, _, _ = column(spec, s={"t": times, "p": [0.0, 60.0]})
    np.testing.assert_allclose(values, [NAN, 2])


@pytest.mark.parametrize("times", [[0.0, 1.0, 1.0], [0.0, 2.0, 1.0]])
def test_derivative_refuses_a_non_increasing_time(times):
    tables, _, messages = run(op("derivative", ["p"], x="t"), s={"t": times, "p": [1.0, 2.0, 3.0]})
    assert "r" not in tables["s"]
    assert any("crescente" in m for m in messages)


def test_derivative_leaves_gaps_without_infinity():
    values, _, _ = column(
        op("derivative", ["p"], x="t"), s={"t": [0.0, 1.0, 2.0, 3.0], "p": [1.0, NAN, 3.0, 4.0]}
    )
    np.testing.assert_allclose(values, [NAN, NAN, NAN, 1])


@pytest.mark.parametrize(
    "method, expected",
    [("left", [0, 50, 150]), ("right", [0, 100, 250]), ("trapezoid", [0, 75, 200])],
)
def test_cumulative_integral(method, expected):
    spec = op("integral", ["p"], x="t", method=method)
    values, unit, _ = column(
        spec, {"s": {"p": "kW"}}, s={"t": [0.0, 0.5, 1.0], "p": [100.0, 200.0, 300.0]}
    )
    np.testing.assert_allclose(values, expected)
    assert unit == "kW·h"


def table_op(name, **fields):
    return TransformSpec(id="t", op=name, source="s", output="nova", **fields)


def test_join_reports_what_did_not_match():
    spec = table_op("join", other="o", key="h", other_key="hora", how="inner")
    tables, units, messages = run(
        spec,
        {"o": {"v": "V"}},
        s={"h": [0, 1, 2], "a": [1, 2, 3]},
        o={"hora": [1, 2, 3], "v": [10, 20, 30]},
    )
    result = tables["t"]
    assert result["h"].tolist() == [1, 2]
    assert result["v"].tolist() == [10, 20]
    assert units["t"]["v"] == "V"
    assert any("1 linha(s) da primeira" in m and "1 linha(s) da segunda" in m for m in messages)


def test_outer_join_keeps_unmatched_rows_as_missing():
    spec = table_op("join", other="o", key="h", other_key="h", how="outer")
    tables, _, _ = run(spec, s={"h": [0, 1], "a": [1, 2]}, o={"h": [1, 2], "a": [5, 6]})
    result = tables["t"]
    assert result["h"].tolist() == [0, 1, 2]
    assert result["a (2)"].isna().tolist() == [True, False, False]


@pytest.mark.parametrize(
    "right, problem",
    [
        ({"h": [1, 1], "v": [1, 2]}, "repetidas"),
        ({"h": [1.0, NAN], "v": [1, 2]}, "ausentes"),
        ({"h": ["1", "2"], "v": [1, 2]}, "tipos"),
    ],
)
def test_join_blocks_ambiguous_keys(right, problem):
    spec = table_op("join", other="o", key="h", other_key="h")
    tables, _, messages = run(spec, s={"h": [1, 2], "a": [1, 2]}, o=right)
    assert "t" not in tables
    assert any(problem in m for m in messages)


LONG = {"hora": [1, 0, 1, 0], "barra": ["b", "b", "a", "a"], "v": [4.0, 3.0, 2.0, 1.0]}


def test_pivot_keeps_the_order_of_appearance():
    spec = table_op("pivot", key="hora", by="barra", columns=["v"])
    tables, units, _ = run(spec, {"s": {"v": "pu"}}, s=LONG)
    result = tables["t"]
    assert list(result.columns) == ["hora", "b", "a"]
    assert result["hora"].tolist() == [1, 0]
    assert result["a"].tolist() == [2, 1]
    assert units["t"] == {"b": "pu", "a": "pu"}


def test_pivot_never_aggregates_repeated_cells():
    spec = table_op("pivot", key="hora", by="barra", columns=["v"])
    data = {"hora": [0, 0], "barra": ["a", "a"], "v": [1.0, 2.0]}
    tables, _, messages = run(spec, s=data)
    assert "t" not in tables
    assert any("repetidas" in m for m in messages)


def test_unpivot():
    spec = table_op("unpivot", key="h", columns=["a", "b"])
    tables, _, _ = run(spec, s={"h": [0, 1], "a": [1, 2], "b": [3, 4]})
    result = tables["t"]
    assert result["variável"].tolist() == ["a", "a", "b", "b"]
    assert result["valor"].tolist() == [1, 2, 3, 4]


def test_group_does_not_turn_an_empty_group_into_zero():
    spec = table_op("group", by="g", columns=["v"], agg="sum")
    tables, _, messages = run(spec, s={"g": ["x", "y", "x"], "v": [1.0, NAN, 2.0]})
    result = tables["t"]
    assert result["g"].tolist() == ["x", "y"]
    np.testing.assert_allclose(result["v"], [3, NAN])
    assert any("ausente" in m for m in messages)


def test_resample_shows_empty_intervals_as_missing():
    spec = table_op("resample", x="t", columns=["v"], agg="mean", width=1.0)
    tables, _, _ = run(spec, s={"t": [0.0, 0.5, 2.0], "v": [1.0, 3.0, 5.0]})
    result = tables["t"]
    assert result["t"].tolist() == [0, 1, 2]
    np.testing.assert_allclose(result["v"], [2, NAN, 5])


def test_resample_dates():
    times = pd.to_datetime(["2022-01-25 00:00", "2022-01-25 00:30", "2022-01-25 01:15"])
    spec = table_op("resample", x="t", columns=["v"], agg="sum", width=1.0, time_unit="h")
    tables, _, _ = run(spec, s={"t": times, "v": [1.0, 2.0, 4.0]})
    assert tables["t"]["t"].tolist() == [times[0], times[0] + pd.Timedelta("1h")]
    assert tables["t"]["v"].tolist() == [3, 4]


def test_filter_creates_a_new_table():
    spec = table_op("filter", filters=[FilterSpec("a", ">", "1")])
    tables, _, messages = run(spec, s={"a": [1, 2, 3]})
    assert tables["t"]["a"].tolist() == [2, 3]
    assert len(tables["s"]) == 3
    assert any("2 de 3" in m for m in messages)


def test_dependencies_are_resolved_in_any_order():
    first = TransformSpec(id="t1", op="sum", source="s", columns=["a", "a"], output="dobro")
    second = TransformSpec(id="t2", op="sum", source="s", columns=["dobro", "a"], output="triplo")
    tables, _, messages = evaluate([second, first], {"s": pd.DataFrame({"a": [1]})}, {})
    assert tables["s"]["triplo"].tolist() == [3]
    assert not messages


def test_a_cycle_is_reported():
    one = TransformSpec(id="t1", op="scale", source="s", columns=["b"], output="a")
    two = TransformSpec(id="t2", op="scale", source="s", columns=["a"], output="b")
    tables, _, messages = evaluate([one, two], {"s": pd.DataFrame({"x": [1]})}, {})
    assert list(tables["s"].columns) == ["x"]
    assert len(messages) == 2 and all("ciclo" in m for m in messages)


def project_with(**fields):
    from scientific_plot_studio.models import DataSource

    return Project(sources=[DataSource(id="s", path="a.csv")], transforms=[TransformSpec(**fields)])


def test_transforms_round_trip_in_the_project():
    project = project_with(id="t", op="sum", source="s", columns=["a", "b"], output="r")
    assert from_dict(to_dict(project)) == project


@pytest.mark.parametrize(
    "fields",
    [
        {"id": "t", "op": "eval", "source": "s", "output": "r"},
        {"id": "s", "op": "sum", "source": "s", "columns": ["a", "b"], "output": "r"},
        {"id": "t", "op": "sum", "source": "s", "columns": ["a"], "output": "r"},
        {"id": "t", "op": "sum", "source": "s", "columns": ["a", "b"], "output": ""},
        {"id": "t", "op": "derivative", "source": "s", "columns": ["a"], "output": "r"},
        {"id": "t", "op": "resample", "source": "s", "columns": ["a"], "output": "r", "x": "a"},
        {"id": "t", "op": "join", "source": "s", "output": "r"},
    ],
)
def test_invalid_transforms_are_rejected(fields):
    with pytest.raises(SpecError):
        project_with(**fields).validate()


def test_older_projects_gain_an_empty_transform_list():
    data = {"schema_version": 3, "sources": [], "figure": to_dict(Project())["figure"]}
    assert from_dict(data).transforms == []
