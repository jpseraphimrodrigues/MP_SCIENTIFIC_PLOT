"""Gera os CSVs e projetos de exemplo R01–R04 e R08.

Dados SINTÉTICOS, não extraídos das imagens de referência. Uso:
    uv run python tests/fixtures/gerar_exemplos.py
"""

import math
from pathlib import Path

from scientific_plot_studio.data import read_table
from scientific_plot_studio.models import (
    AxisSpec,
    DataSource,
    FigureSpec,
    ImportOptions,
    LayerSpec,
    PanelSpec,
    Project,
)
from scientific_plot_studio.persistence import save_project

HERE = Path(__file__).resolve().parent
HOURS = range(24)
BR = ImportOptions(sep=";", decimal=",", encoding="utf-8-sig")


def sun(hour: int) -> float:
    return max(0.0, math.sin((hour - 6) / 12 * math.pi))


def write_csv(name: str, columns: dict[str, list[float]]) -> None:
    lines = [";".join(["hora", *columns])]
    for hour in HOURS:
        values = [f"{column[hour]:.4f}".replace(".", ",") for column in columns.values()]
        lines.append(";".join([str(hour), *values]))
    (HERE / name).write_text("\n".join(lines) + "\n", encoding="utf-8-sig")


def line(y: str, color: str, **changes) -> LayerSpec:
    changes.setdefault("label", y)
    changes.setdefault("id", f"linha-{y}")
    return LayerSpec(
        **{"kind": "line", "source": "s1", "x": "hora", "y": y, "color": color, **changes}
    )


def reference(value: float, label: str, color: str, style: str = "--") -> LayerSpec:
    return LayerSpec(
        id=f"ref-{value}", kind="hline", value=value, label=label, color=color, linestyle=style
    )


VOLTAGE_LIMITS = [
    reference(1.05, "Limite superior (1,05 pu)", "#c0392b"),
    reference(0.93, "Limite inferior (0,93 pu)", "#d68910"),
    reference(0.90, "Limite crítico (0,90 pu)", "#7b241c", ":"),
]


def project(name: str, title: str, layers: list[LayerSpec], **panel) -> None:
    csv = HERE / f"{name}.csv"
    source = DataSource(id="s1", path=str(csv), options=BR, sha256=read_table(csv, BR).sha256)
    spec = FigureSpec(
        title=f"{title} (dados sintéticos)",
        width_in=10,
        height_in=5,
        panels=[PanelSpec(layers=layers, **panel)],
    )
    save_project(Project(sources=[source], figure=spec), HERE / f"{name}.splot.json")


def r01() -> None:
    colors = ["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd", "#8c564b"]
    write_csv(
        "r01_sintetico.csv",
        {
            f"PV{k + 1}": [1.014 - 0.007 * k + (0.020 + 0.003 * k) * sun(h) for h in HOURS]
            for k in range(6)
        },
    )
    layers = [line(f"PV{k + 1}", colors[k], marker="o") for k in range(6)]
    project(
        "r01_sintetico",
        "R01 — tensões por barramento",
        layers + VOLTAGE_LIMITS,
        x_axis=AxisSpec(label="Hora do dia"),
        y_axis=AxisSpec(label="Tensão [pu]"),
        legend_location="center",
        legend_columns=2,
    )


def r02() -> None:
    write_csv(
        "r02_sintetico.csv",
        {
            "Vmax": [1.0495 + 0.001 * sun(h) for h in HOURS],
            "Vmin": [0.932 + 0.045 * sun(h) - 0.004 * (h in (20, 21)) for h in HOURS],
        },
    )
    area = LayerSpec(
        id="envelope",
        kind="area",
        source="s1",
        x="hora",
        y="Vmax",
        y2="Vmin",
        color="#85929e",
        hatch="//",
        alpha=0.25,
        in_legend=False,
    )
    project(
        "r02_sintetico",
        "R02 — envelope de tensão",
        [area, line("Vmax", "#21618c", marker="o"), line("Vmin", "#117864", marker="s")]
        + VOLTAGE_LIMITS,
        x_axis=AxisSpec(label="Hora do dia"),
        y_axis=AxisSpec(label="Tensão [pu]"),
        legend_location="lower left",
        legend_columns=2,
    )


def r03() -> None:
    irradiance = [950 * sun(h) * (0.8 if h == 11 else 1) for h in HOURS]
    write_csv(
        "r03_sintetico.csv",
        {"irradiancia": irradiance, "pv_pu": [v / max(irradiance) for v in irradiance]},
    )
    area = LayerSpec(
        id="area",
        kind="area",
        source="s1",
        x="hora",
        y="irradiancia",
        color="#d4ac0d",
        alpha=0.15,
        linewidth=0,
        in_legend=False,
    )
    project(
        "r03_sintetico",
        "R03 — irradiância e geração",
        [
            area,
            line("irradiancia", "#d4ac0d", marker="o", label="Irradiância [W/m²]"),
            line(
                "pv_pu",
                "#a04000",
                marker="s",
                linestyle="--",
                axis="right",
                label="Curva de PV [pu]",
            ),
        ],
        x_axis=AxisSpec(label="Hora do dia"),
        y_axis=AxisSpec(label="Irradiância [W/m²]", min=0, max=1000),
        y2_axis=AxisSpec(label="Geração PV [pu]", min=0, max=1.05),
        legend_location="upper left",
    )


def balance(hour: int, peak: float) -> dict[str, float]:
    available = peak * sun(hour)
    injected = min(available, 0.65 * peak)
    surplus = available - injected
    cut = 0.4 * surplus if hour in (13, 14) else 0.0
    discharge = 0.25 * peak * math.exp(-(hour - 18) / 5) if hour >= 17 else 0.0
    return {
        "disponivel": available,
        "injetada": injected,
        "descarga": discharge,
        "carga": surplus - cut,
        "corte": cut,
        "liquida": injected + discharge,
    }


def r04() -> None:
    rows = [balance(h, 1800) for h in HOURS]
    write_csv("r04_sintetico.csv", {key: [row[key] for row in rows] for key in rows[0]})
    bars = [
        LayerSpec(
            id=column,
            kind="bar",
            source="s1",
            x="hora",
            y=column,
            label=label,
            color=color,
            stack="balanco",
        )
        for column, label, color in (
            ("injetada", "FV injetada", "#2e8b57"),
            ("descarga", "Descarga da BESS", "#a9dfbf"),
            ("carga", "FV armazenada", "#1f77b4"),
            ("corte", "FV cortada", "#d62728"),
        )
    ]
    project(
        "r04_sintetico",
        "R04 — balanço PV–BESS (painel principal)",
        [
            line("disponivel", "#000000", marker="o", linestyle="--", label="FV disponível"),
            line("liquida", "#145a32", marker="s", label="Injeção líquida"),
            *bars,
        ],
        x_axis=AxisSpec(label="Hora do dia"),
        y_axis=AxisSpec(label="Potência [kW]"),
        legend_location="upper left",
    )


def r08() -> None:
    rows = [balance(h, 500) for h in HOURS]
    write_csv(
        "r08_sintetico.csv",
        {
            "pv": [row["disponivel"] - row["corte"] for row in rows],
            "pcc": [row["liquida"] for row in rows],
            # convention declared in the label: positive charges, negative discharges
            "bess": [row["carga"] - row["descarga"] for row in rows],
        },
    )
    area = LayerSpec(
        id="pv",
        kind="area",
        source="s1",
        x="hora",
        y="pv",
        label="PV (P)",
        color="#f5b041",
        alpha=0.4,
    )
    bars = LayerSpec(
        id="bess",
        kind="bar",
        source="s1",
        x="hora",
        y="bess",
        label="BESS (+ carrega)",
        color="#52be80",
    )
    zero = LayerSpec(id="zero", kind="hline", value=0, color="#000000", linewidth=1)
    project(
        "r08_sintetico",
        "R08 — potências por unidade (um painel)",
        [area, line("pcc", "#1f4e79", marker="o", label="PCC (+ injeta)"), bars, zero],
        x_axis=AxisSpec(label="Hora do dia"),
        y_axis=AxisSpec(label="P [kW]"),
        legend_location="upper left",
    )


if __name__ == "__main__":
    for build in (r01, r02, r03, r04, r08):
        build()
