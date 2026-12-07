import numpy as np
import pandas as pd
import pytest

from scientific_plot_studio.data.statistics import StatisticError, compute
from scientific_plot_studio.models import StatSpec


def table(**columns):
    return pd.DataFrame(columns)


def integral(**changes):
    return StatSpec(**{"op": "integral", "column": "p", "x": "t", "method": "left", **changes})


def test_d04_average_power_with_explicit_last_interval():
    data = table(t=[0.0], p=[100.0])
    value, notes = compute(integral(last_duration=0.5), data)
    assert (value, notes) == (50.0, [])


@pytest.mark.parametrize("method,expected", [("left", 10.0), ("right", 20.0), ("trapezoid", 15.0)])
def test_integration_methods(method, expected):
    value, notes = compute(integral(method=method), table(t=[0.0, 1.0], p=[10.0, 20.0]))
    assert value == expected
    # without a declared duration one sample has no interval: say so
    assert bool(notes) is (method != "trapezoid")


def test_time_units_and_dates_are_converted_to_hours():
    minutes, _ = compute(
        integral(method="trapezoid", time_unit="min"), table(t=[0.0, 30.0], p=[100.0, 100.0])
    )
    dates, _ = compute(
        integral(method="trapezoid"),
        table(t=pd.to_datetime(["2022-01-01 00:00", "2022-01-01 00:30"]), p=[100.0, 100.0]),
    )
    assert minutes == dates == 50.0


@pytest.mark.parametrize(
    "data",
    [
        table(t=[0.0, 0.0], p=[1.0, 1.0]),  # D05: repeated time
        table(t=[1.0, 0.0], p=[1.0, 1.0]),
        table(t=[0.0, 1.0, 2.0], p=[1.0, np.nan, 1.0]),  # never cross a gap
        table(t=[0.0, np.inf], p=[1.0, 1.0]),
    ],
)
def test_integral_refuses_instead_of_guessing(data):
    with pytest.raises(StatisticError):
        compute(integral(method="trapezoid"), data)


def test_simple_statistics_report_ignored_values():
    data = table(v=[1.0, np.nan, 3.0], ref=[1.0, 1.0, 1.0])
    assert compute(StatSpec(op="mean", column="v"), data)[0] == 2.0
    value, notes = compute(StatSpec(op="sum", column="v"), data)
    assert value == 4.0 and "1" in notes[0]
    assert compute(StatSpec(op="std", column="v", ddof=1), data)[0] == pytest.approx(2**0.5)
    assert compute(StatSpec(op="rmse", column="v", reference="ref"), data)[0] == pytest.approx(
        2**0.5
    )


@pytest.mark.parametrize(
    "stat",
    [
        StatSpec(op="mean", column="nope"),
        StatSpec(op="mean", column="s"),
        StatSpec(op="rmse", column="v", reference="nope"),
        StatSpec(op="integral", column="v", x="s"),
    ],
)
def test_bad_columns(stat):
    with pytest.raises(StatisticError):
        compute(stat, table(v=[1.0, 2.0], s=["a", "b"]))
