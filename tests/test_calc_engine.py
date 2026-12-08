"""Calculations that create a new table, read several sources, and the min-max range."""

import numpy as np
import pandas as pd
import pytest

from scientific_plot_studio.data.transforms import evaluate
from scientific_plot_studio.models import (
    Project,
    SpecError,
    TransformSpec,
    from_dict,
    to_dict,
    validate_transform,
)

NAN = np.nan


def spec(op, columns, source="a", output="r", **fields):
    return TransformSpec(id="t", op=op, source=source, columns=columns, output=output, **fields)


def run(transforms, units=None, **tables):
    frames = {name: pd.DataFrame(data) for name, data in tables.items()}
    transforms = transforms if isinstance(transforms, list) else [transforms]
    for item in transforms:
        validate_transform(item)
    return evaluate(transforms, frames, units or {})


def two(op="difference", columns=("p", "q"), **fields):
    return spec(op, list(columns), sources=["a", "b"], keys={"a": "h", "b": "hora"},
                new_table=True, **fields)  # fmt: skip


A = {"h": [2, 0, 1], "p": [30.0, 10.0, 20.0]}
B = {"hora": [0, 1, 3], "q": [1.0, 2.0, 4.0]}


def test_a_column_operation_can_create_a_new_table():
    tables, units, _ = run(
        spec("difference", ["p", "q"], new_table=True),
        {"a": {"p": "kW", "q": "kW"}},
        a={"h": [0, 1], "p": [5.0, 7.0], "q": [1.0, 2.0]},
    )
    assert list(tables["a"].columns) == ["h", "p", "q"]  # the source is left alone
    assert list(tables["t"].columns) == ["h", "p", "q", "r"]
    assert list(tables["t"]["r"]) == [4.0, 5.0] and units["t"]["r"] == "kW"


def test_rows_of_two_sources_are_matched_by_key_never_by_position():
    tables, _, messages = run(two(), a=A, b=B)
    result = tables["t"]
    assert list(result.columns) == ["h", "p", "q", "r"]
    assert list(result["h"]) == [2, 0, 1, 3]  # order of appearance, not sorted
    np.testing.assert_allclose(result["r"], [NAN, 9, 18, NAN])
    assert any("chave(s) não existem em todas as fontes" in m for m in messages)


def test_the_same_column_name_in_two_sources_is_kept_apart():
    item = two(columns=("p", "p"))
    tables, _, _ = run(item, a={"h": [0], "p": [10.0]}, b={"hora": [0], "p": [3.0]})
    assert list(tables["t"].columns) == ["h", "p", "p (2)", "r"]
    assert tables["t"]["r"][0] == 7.0


@pytest.mark.parametrize(
    "b, units, problem",
    [
        ({"hora": [0, 0], "q": [1.0, 2.0]}, {}, "repetidas"),
        ({"hora": ["x"], "q": [1.0]}, {}, "tipos diferentes"),
        ({"hora": [0], "q": [1.0]}, {"a": {"p": "kW"}, "b": {"q": "V"}}, "unidades"),
    ],
)
def test_ambiguous_matches_are_refused(b, units, problem):
    tables, _, messages = run(two(), units, a=A, b=b)
    assert "t" not in tables and problem in messages[0]


@pytest.mark.parametrize("name", ["h", "p"])
def test_the_result_never_overwrites_a_column(name):
    tables, _, messages = run(two(output=name), a=A, b=B)
    assert "t" not in tables and "já existe" in messages[0]


LONG = {"h": [0, 0, 0, 1, 1, 1], "low": [0.97, 0.96, 0.95, 0.9, 0.99, NAN],
        "high": [0.98, 1.05, 0.99, 1.0, 1.01, 1.02]}  # fmt: skip


def test_range_over_repeated_keys_and_several_columns():
    tables, units, messages = run(
        spec("range", ["low", "high"], by="h"), {"a": {"low": "pu", "high": "pu"}}, a=LONG
    )
    result = tables["t"]
    assert list(result.columns) == ["h", "menor", "maior"]
    np.testing.assert_allclose(result["menor"], [0.95, 0.9])
    np.testing.assert_allclose(result["maior"], [1.05, 1.02])
    assert units["t"] == {"menor": "pu", "maior": "pu"}
    assert any("ausente" in m for m in messages)


def test_range_gives_what_the_three_transforms_used_to_give():
    steps = [
        TransformSpec(id="x", op="group", source="a", columns=["high"], by="h", agg="max",
                      output="x"),
        TransformSpec(id="n", op="group", source="a", columns=["low"], by="h", agg="min",
                      output="n"),
        TransformSpec(id="j", op="join", source="x", other="n", key="h", other_key="h",
                      output="j"),
    ]  # fmt: skip
    old = run(steps, a=LONG)[0]["j"]
    new = run(spec("range", ["low", "high"], by="h"), a=LONG)[0]["t"]
    np.testing.assert_allclose(new["menor"], old["low"])
    np.testing.assert_allclose(new["maior"], old["high"])


def test_range_pools_several_sources_even_with_repeated_keys():
    item = spec("range", ["p", "q"], sources=["a", "b"], keys={"a": "h", "b": "hora"})
    tables, _, _ = run(item, a={"h": [0, 0, 1], "p": [5.0, 9.0, NAN]},
                       b={"hora": [0, 2], "q": [1.0, 3.0]})  # fmt: skip
    result = tables["t"]
    assert list(result["h"]) == [0, 1, 2]
    np.testing.assert_allclose(result["menor"], [1, NAN, 3])  # nothing present stays empty
    np.testing.assert_allclose(result["maior"], [9, NAN, 3])


def test_a_key_named_like_a_result_of_the_range_is_refused():
    item = spec("range", ["p"], by="menor")
    tables, _, messages = run(item, a={"menor": [0], "p": [1.0]})
    assert "t" not in tables and "menor" in messages[0]


def test_a_calculation_can_read_another_new_table():
    first = TransformSpec(id="u", op="scale", source="a", columns=["p"], factor=2.0,
                          output="dobro", new_table=True)  # fmt: skip
    second = spec("difference", ["dobro", "p"], source="u", new_table=True)
    tables, _, messages = run([second, first], a={"p": [3.0]})
    assert tables["t"]["r"][0] == 3.0 and not messages


def test_what_a_calculation_reads():
    assert two().reads() == {"a": ["p", "h"], "b": ["q", "hora"]}
    legacy = spec("sum", ["p", "q"])
    assert legacy.adds_column and legacy.table == "a"
    assert not two().adds_column and two().table == "t"


@pytest.mark.parametrize(
    "item",
    [
        spec("sum", ["p", "q"], sources=["a"], new_table=True),
        spec("sum", ["p", "q"], sources=["a", "b"], keys={"a": "h"}, new_table=True),
        spec("sum", ["p", "q"], sources=["a", "b"], keys={"a": "h", "b": "h"}),
        spec("scale", ["p"], sources=["b"], new_table=True),
        spec("range", ["p"]),
    ],
)
def test_incomplete_calculations_are_rejected(item):
    with pytest.raises(SpecError):
        validate_transform(item)


def test_saved_projects_keep_the_new_fields_and_old_ones_still_open():
    project = Project(transforms=[two()])
    again = from_dict(to_dict(project)).transforms[0]
    assert (again.sources, again.keys, again.new_table) == (
        ["a", "b"],
        {"a": "h", "b": "hora"},
        True,
    )
    old = to_dict(Project(transforms=[spec("sum", ["p", "q"])]))
    for name in ("new_table", "sources", "keys"):
        del old["transforms"][0][name]
    old["schema_version"] = 5
    loaded = from_dict(old)
    assert loaded.schema_version == 6 and loaded.transforms[0].adds_column
