"""Gera os CSVs e projetos de exemplo R01–R09.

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
    StatSpec,
)
from scientific_plot_studio.persistence import save_project

HERE = Path(__file__).resolve().parent
HOURS = range(24)
SHARES = (0.4, 0.6, 0.8, 0.5, 0.3)  # R07: pontos de SOC por hora, vezes o índice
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


def save(name: str, title: str, panels: list[PanelSpec], width=10.0, height=5.0, **figure) -> None:
    csv = HERE / f"{name}.csv"
    source = DataSource(id="s1", path=str(csv), options=BR, sha256=read_table(csv, BR).sha256)
    for number, panel in enumerate(panels, start=1):
        panel.id = f"p{number}"
    figure.setdefault("rows", len(panels))
    spec = FigureSpec(
        title=f"{title} (dados sintéticos)",
        width_in=width,
        height_in=height,
        panels=panels,
        **figure,
    )
    project = Project(sources=[source], figure=spec)
    project.validate()
    save_project(project, HERE / f"{name}.splot.json")


def project(name: str, title: str, layers: list[LayerSpec], **panel) -> None:
    save(name, title, [PanelSpec(layers=layers, **panel)])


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


COLORS = ["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd", "#8c564b"]


def hour_axis(label: str = "Hora do dia", step: float = 2.0) -> AxisSpec:
    return AxisSpec(label=label, tick_step=step, min=-0.6, max=23.6)


def energy(column: str, label: str) -> StatSpec:
    # hourly mean power: each sample holds for one hour, including the last one
    return StatSpec(
        op="integral",
        column=column,
        x="hora",
        method="left",
        last_duration=1.0,
        label=label,
        unit="kWh",
    )


def box(stats: list[StatSpec], text: str = "", x: float = 0.99, y: float = 0.97) -> LayerSpec:
    return LayerSpec(
        id="resumo",
        kind="text",
        source="s1",
        text=text,
        stats=stats,
        value=x,
        value2=y,
        color="#000000",
        monospace=True,
    )


def balance_layers(suffix: str = "", marker: bool = True) -> list[LayerSpec]:
    bars = [
        LayerSpec(
            id=column,
            kind="bar",
            source="s1",
            x="hora",
            y=column + suffix,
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
    return [
        line(
            "disponivel" + suffix,
            "#000000",
            id="disponivel",
            marker="o" if marker else "",
            linestyle="--",
            label="FV disponível",
        ),
        line(
            "liquida" + suffix,
            "#145a32",
            id="liquida",
            marker="s" if marker else "",
            label="Injeção líquida",
        ),
        *bars,
    ]


def r04() -> None:
    rows = [balance(h, 1800) for h in HOURS]
    stored, level = [], 4000.0
    for row in rows:
        stored.append(level)
        level += 0.9 * row["carga"] - row["descarga"] / 0.9
    columns = {key: [row[key] for row in rows] for key in rows[0]}
    write_csv("r04_sintetico.csv", {**columns, "armazenada": stored})
    summary = box(
        [
            energy("disponivel", "FV disponível"),
            energy("injetada", "FV injetada"),
            energy("carga", "Carga da BESS"),
            energy("descarga", "Descarga"),
            energy("corte", "Cortada"),
        ],
        "Energia do dia",
    )
    main = PanelSpec(
        layers=[*balance_layers(), summary],
        y_axis=AxisSpec(label="Potência [kW]", max=2300.0, min=0.0),
        x_axis=hour_axis(),
        legend_location="upper left",
    )
    storage = PanelSpec(
        layers=[
            line("armazenada", "#1f77b4", marker="o", label="Energia armazenada"),
            reference(6500, "Máximo (SOC 90 %)", "#c0392b"),
            reference(1500, "Mínimo (SOC 20 %)", "#d68910"),
        ],
        y_axis=AxisSpec(label="Energia [kWh]", min=0.0, max=9800.0),
        x_axis=hour_axis(),
        legend_location="upper left",
        legend_columns=3,
    )
    save(
        "r04_sintetico",
        "R04 — balanço PV–BESS",
        [main, storage],
        height=7.5,
        row_heights=[2.4, 1.0],
        share_x=True,
    )


def r05() -> None:
    columns: dict[str, list[float]] = {
        "sem": [1.015 + 0.056 * sun(h) for h in HOURS],
        "com": [min(1.05, 1.015 + 0.056 * sun(h)) for h in HOURS],
        "min_sem": [0.922 + 0.09 * sun(h) for h in HOURS],
        "min_com": [0.938 + 0.045 * sun(h) for h in HOURS],
        "iteracoes": [300 * sun(h) if 8 < h < 16 else 190 * (h > 18) for h in HOURS],
    }
    for k in range(6):
        columns[f"rho{k + 1}"] = [1 - 0.35 * sun(h) ** 4 for h in HOURS]
        columns[f"sigma{k + 1}"] = [
            (0.29 - 0.035 * k) * math.exp(-(h - 18) / 7) if h >= 18 else 0.0 for h in HOURS
        ]
    write_csv("r05_sintetico.csv", columns)

    def agents(prefix: str, name: str) -> list[LayerSpec]:
        return [
            line(f"{prefix}{k + 1}", COLORS[k], marker="o", markersize=3.0, label=f"{name}{k + 1}")
            for k in range(6)
        ]

    voltage = PanelSpec(
        layers=[
            line("sem", "#c0392b", linestyle="--", marker="o", label="Sem controle"),
            line("com", "#21618c", marker="s", label="Com consenso"),
            line("min_sem", "#d68910", linestyle="--", marker="o", label="Mínima, sem controle"),
            line("min_com", "#117864", marker="s", label="Mínima, com consenso"),
            reference(1.05, "Limite superior", "#7b241c", ":"),
            reference(0.93, "Limite inferior", "#9a7d0a", ":"),
        ],
        x_axis=hour_axis(),
        y_axis=AxisSpec(label="Tensão [pu]", min=0.91, max=1.11, decimals=2),
        legend_location="upper left",
        legend_columns=3,
        legend_size=8.0,
    )
    rho = PanelSpec(
        layers=agents("rho", "PV"),
        x_axis=hour_axis(),
        y_axis=AxisSpec(label="Fator ρ", min=0.0, max=1.05),
        legend_location="lower left",
        legend_columns=3,
        legend_size=8.0,
    )
    sigma = PanelSpec(
        layers=agents("sigma", "BESS"),
        x_axis=hour_axis(),
        y_axis=AxisSpec(label="Fator σ", min=-0.02, max=0.34),
        legend_location="upper left",
        legend_columns=3,
        legend_size=8.0,
    )
    iterations = PanelSpec(
        layers=[
            LayerSpec(
                id="it",
                kind="bar",
                source="s1",
                x="hora",
                y="iteracoes",
                color="#7d3c98",
                in_legend=False,
            )
        ],
        x_axis=hour_axis(),
        y_axis=AxisSpec(label="Iterações"),
    )
    save(
        "r05_sintetico",
        "R05 — controle proporcional",
        [voltage, rho, sigma, iterations],
        height=11.0,
        row_heights=[2.2, 1.5, 1.5, 1.0],
        share_x=True,
    )


PEAKS = [540, 350, 160, 390, 85, 270]
BUSES = [824, 816, 828, 830, 850, 832]


def units_csv(name: str) -> None:
    columns: dict[str, list[float]] = {}
    for number, peak in enumerate(PEAKS, start=1):
        rows = [balance(h, peak) for h in HOURS]
        for key in rows[0]:
            columns[f"{key}_{number}"] = [row[key] for row in rows]
        columns[f"pv_{number}"] = [row["disponivel"] - row["corte"] for row in rows]
        # convention declared in the legend: positive charges, negative discharges
        columns[f"bess_{number}"] = [row["carga"] - row["descarga"] for row in rows]
    write_csv(f"{name}.csv", columns)


def grid_2x3(name: str, title: str, panels: list[PanelSpec]) -> None:
    save(
        name,
        title,
        panels,
        width=14,
        height=8,
        rows=2,
        cols=3,
        share_x=True,
        share_y=True,
        global_legend="bottom",
        global_legend_columns=6,
    )


def r06() -> None:
    units_csv("r06_sintetico")
    panels = []
    for number, bus in enumerate(BUSES, start=1):
        summary = box(
            [
                energy(f"disponivel_{number}", "Disponível"),
                energy(f"corte_{number}", "Cortada"),
                energy(f"descarga_{number}", "Descarga"),
            ],
            x=0.02,
        )
        summary.alpha = 0.9
        panels.append(
            PanelSpec(
                title=f"PV{number} / BESS{number} — barra {bus}",
                layers=[*balance_layers(f"_{number}", marker=False), summary],
                x_axis=hour_axis(step=4.0),
                y_axis=AxisSpec(label="Potência [kW]", min=0.0, max=800.0),
            )
        )
    grid_2x3("r06_sintetico", "R06 — balanço por unidade", panels)


def r08() -> None:
    units_csv("r08_sintetico")
    panels = []
    for number, bus in enumerate(BUSES, start=1):
        area = LayerSpec(
            id="pv",
            kind="area",
            source="s1",
            x="hora",
            y=f"pv_{number}",
            label="PV (P)",
            color="#f5b041",
            alpha=0.4,
        )
        bars = LayerSpec(
            id="bess",
            kind="bar",
            source="s1",
            x="hora",
            y=f"bess_{number}",
            label="BESS (+ carrega)",
            color="#52be80",
        )
        zero = LayerSpec(id="zero", kind="hline", value=0, color="#000000", linewidth=1)
        pcc = line(f"liquida_{number}", "#1f4e79", id="pcc", marker="o", label="PCC (+ injeta)")
        pcc.markersize = 3.0
        panels.append(
            PanelSpec(
                title=f"Unidade {number} (barra {bus})",
                layers=[area, pcc, bars, zero],
                x_axis=hour_axis(step=4.0),
                y_axis=AxisSpec(label="P [kW]"),
            )
        )
    grid_2x3("r08_sintetico", "R08 — potências por unidade", panels)


def r09() -> None:
    columns: dict[str, list[float]] = {
        "pior": [0.015 * math.sin(h / 2.3) for h in HOURS],
        "pedida": [440 * math.exp(-(h - 18) / 8) if h >= 18 else 0.0 for h in HOURS],
        "limite": [290 + 190 * sun(h - 3) for h in HOURS],
        "iteracoes": [{16: 178.0, 17: 210.0, 18: 6.0}.get(h, 0.0) for h in HOURS],
    }
    for k in range(6):
        columns[f"u{k + 1}"] = [
            (0.31 - 0.04 * k * (h > 18)) * math.exp(-(h - 18) / 8) if h >= 18 else 0.0
            for h in HOURS
        ]
        columns[f"incl{k + 1}"] = [(0.012 - 0.0007 * k) * math.sin(h / 2.6) for h in HOURS]
    columns["aplicada"] = [
        min(p, m) for p, m in zip(columns["pedida"], columns["limite"], strict=True)
    ]
    write_csv("r09_sintetico.csv", columns)

    def agents(prefix: str, legend: bool) -> list[LayerSpec]:
        layers = [
            line(f"{prefix}{k + 1}", COLORS[k], marker="o", markersize=3.0, label=f"PV{k + 1}")
            for k in range(6)
        ]
        for layer in layers:
            layer.in_legend = legend
        return layers

    state = PanelSpec(
        layers=agents("u", legend=True),
        x_axis=hour_axis(),
        y_axis=AxisSpec(label="u (fração de P_nom)", min=-0.03, max=1.05),
        legend_location="upper left",
        legend_columns=3,
        legend_size=8.0,
    )
    slope = PanelSpec(
        layers=[
            *agents("incl", legend=False),
            line("pior", "#000000", linestyle=":", label="Pior barra sem ação nova"),
            reference(0.005, "Referência (±0,005 pu/h)", "#c0392b"),
            LayerSpec(id="ref-neg", kind="hline", value=-0.005, color="#c0392b", linestyle="--"),
        ],
        x_axis=hour_axis(),
        y_axis=AxisSpec(label="Inclinação [pu/h]", min=-0.025, max=0.02),
        legend_location="lower left",
        legend_size=8.0,
    )
    power = PanelSpec(
        layers=[
            line("pedida", "#7f8c8d", linestyle="--", marker="s", label="Pedida"),
            line("aplicada", "#1f4e79", marker="o", label="Aplicada"),
            line("limite", "#d68910", label="Limite de energia"),
        ],
        x_axis=hour_axis(),
        y_axis=AxisSpec(label="Descarga [kW]"),
        legend_location="upper left",
        legend_size=8.0,
    )
    iterations = PanelSpec(
        layers=[
            LayerSpec(
                id="it",
                kind="bar",
                source="s1",
                x="hora",
                y="iteracoes",
                color="#7d3c98",
                in_legend=False,
            )
        ],
        x_axis=hour_axis(),
        y_axis=AxisSpec(label="Iterações"),
    )
    save(
        "r09_sintetico",
        "R09 — consenso de rampa",
        [state, slope, power, iterations],
        height=11.0,
        row_heights=[1.5, 1.8, 1.5, 1.0],
        share_x=True,
    )


def r07() -> None:
    """Tanques: segmentos fornecidos como dados, com a convenção FIFO declarada aqui.

    O programa só desenha; a contabilização (qual energia saiu primeiro) é feita neste gerador.
    """
    initial = [75.0, 65.0, 55.0, 45.0, 35.0, 25.0]
    discharged = [41.0, 30.0, 22.0, 18.0, 10.0, 8.0]
    capacity = [2163.2, 1402.8, 642.4, 1554.8, 338.0, 1098.4]
    tanks = ["tanque;reserva;base_util;utilizavel;nivel;descarregada;maximo;faixa;total"]
    segments = ["tanque;base;altura;hora"]
    for k, (start, out, size) in enumerate(zip(initial, discharged, capacity, strict=True)):
        charged = [(hour, share * k) for hour, share in zip(range(9, 14), SHARES, strict=True)]
        usable = max(start - 20 - out, 0.0)
        remaining = max(out - (start - 20), 0.0)  # FIFO: what the initial energy did not cover
        level = 20 + usable
        for hour, amount in charged:
            used = min(amount, remaining)
            remaining -= used
            if amount - used > 0:
                segments.append(f"T{k};{level:.2f};{amount - used:.2f};{hour}")
                level += amount - used
        change = level - start
        label = (
            f"PV{k + 1} / BESS{k + 1}\nbarra {BUSES[k]}\n{change * size / 100:+.0f} kWh\n"
            f"SOC {start:.0f} % → {level:.1f} %"
        )
        tanks.append(f'"{label}";20;20;{usable:.2f};{level:.2f};{out:.2f};90;10;100')
        segments = [row.replace(f"T{k};", f'"{label}";') for row in segments]
    for name, rows in (("r07_sintetico", tanks), ("r07_segmentos", segments)):
        text = "\n".join(rows).replace(".", ",") + "\n"
        (HERE / f"{name}.csv").write_text(text, encoding="utf-8-sig")

    def bar(layer_id: str, y: str, label: str, color: str, **changes) -> LayerSpec:
        values = {"source": "s1", "x": "tanque", "bar_width": 0.6, "in_legend": True}
        return LayerSpec(
            id=layer_id, kind="bar", y=y, label=label, color=color, **{**values, **changes}
        )

    layers = [
        bar(
            "reserva",
            "reserva",
            "Reserva (abaixo de 20 %)",
            "#cfd8dc",
            hatch="//",
            edgecolor="#90a4ae",
        ),
        bar(
            "faixa",
            "faixa",
            "Acima do máximo (90 %)",
            "#fadbd8",
            base_column="maximo",
            hatch="\\\\",
            edgecolor="#e6a19b",
        ),
        bar(
            "usavel", "utilizavel", "Energia inicial utilizável", "#5b8db8", base_column="base_util"
        ),
        bar(
            "horas",
            "altura",
            "",
            "#2874a6",
            source="s2",
            base_column="base",
            color_column="hora",
            colormap="YlGnBu",
            color_min=8.0,
            color_max=14.0,
            colorbar="Hora em que a energia entrou",
            in_legend=False,
        ),
        bar(
            "descarregada",
            "descarregada",
            "Energia descarregada",
            "#fad7a0",
            base_column="nivel",
            hatch="xx",
            edgecolor="#d68910",
        ),
        bar("contorno", "total", "", "#263238", fill=False, linewidth=2.0, in_legend=False),
        LayerSpec(
            id="nivel",
            kind="scatter",
            source="s1",
            x="tanque",
            y="nivel",
            marker="_",
            markersize=90.0,
            linewidth=2.5,
            color="#0d47a1",
            label="Nível final",
        ),
        reference(20.0, "", "#d68910"),
        reference(90.0, "", "#c0392b"),
    ]
    panel = PanelSpec(
        id="p1",
        layers=layers,
        y_axis=AxisSpec(label="Nível do tanque = SOC [%]", min=0.0, max=101.0, tick_step=10.0),
        group_bars=False,
        grid=False,
        legend_location="outside bottom",
        legend_columns=3,
    )
    sources = []
    for source_id, name in (("s1", "r07_sintetico"), ("s2", "r07_segmentos")):
        csv = HERE / f"{name}.csv"
        sources.append(
            DataSource(id=source_id, path=str(csv), options=BR, sha256=read_table(csv, BR).sha256)
        )
    spec = FigureSpec(
        title="R07 — BESS como tanques, contabilização FIFO (dados sintéticos)",
        width_in=14,
        height_in=8,
        panels=[panel],
    )
    project = Project(sources=sources, figure=spec)
    project.validate()
    save_project(project, HERE / "r07_sintetico.splot.json")


if __name__ == "__main__":
    for build in (r01, r02, r03, r04, r05, r06, r07, r08, r09):
        build()
