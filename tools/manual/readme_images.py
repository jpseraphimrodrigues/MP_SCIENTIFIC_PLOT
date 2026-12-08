"""Pictures of the README (docs/images), from synthetic data with English labels.

Run: QT_QPA_PLATFORM=offscreen uv run python tools/manual/readme_images.py
"""

import math
import tempfile
from pathlib import Path

from screens import HOURS, Studio, _number, _sun, _write  # sets the Qt environment first

from scientific_plot_studio.data import load_data
from scientific_plot_studio.models import (
    DataSource,
    FigureSpec,
    FilterSpec,
    ImportOptions,
    LayerSpec,
    PanelSpec,
    Project,
    StatSpec,
)
from scientific_plot_studio.rendering import export_figure

OUT = Path(__file__).resolve().parents[2] / "docs" / "images"
BUSES = ("bus_1", "bus_2", "bus_3", "bus_4")
BLUE, ORANGE, RED = "#0072b2", "#e69f00", "#c0392b"


def voltage(bus: int, hour: int) -> float:
    evening = math.exp(-(((hour - 20) / 2.2) ** 2))
    return 0.985 + 0.004 * bus + (0.030 + 0.008 * bus) * _sun(hour) - 0.030 * evening


def load(hour: int) -> float:
    return 190 + 110 * math.exp(-(((hour - 19) / 3) ** 2)) + 40 * math.exp(-(((hour - 8) / 2) ** 2))


def data(folder: Path) -> dict[str, Path]:
    paths = {name: folder / f"{name}.csv" for name in ("voltages", "ranges", "energy")}
    _write(
        paths["voltages"],
        ["hour", *BUSES[:3]],
        [[str(h), *(_number(voltage(b, h)) for b in (1, 2, 3))] for h in HOURS],
    )
    _write(
        paths["ranges"],
        ["hour", "bus", "v_max", "v_min"],
        [
            [str(h), name, _number(voltage(b, h) + 0.004), _number(voltage(b, h) - 0.006)]
            for h in HOURS
            for b, name in enumerate(BUSES, start=1)
        ],
    )
    _write(
        paths["energy"],
        ["hour", "solar_kw", "load_kw"],
        [[str(h), _number(480 * _sun(h)), _number(load(h))] for h in HOURS],
    )
    return paths


def window_picture(paths: dict[str, Path]) -> None:
    studio = Studio(OUT)
    window = studio.window
    studio.add_csv(paths["voltages"])
    studio.settle()
    studio.add("hour", *BUSES[:3])
    window.kind_combo.setCurrentIndex(window.kind_combo.findData("hline"))
    window.add_button.click()
    window.layer_inspector.value.setText("1,05")
    window.layer_inspector.label.setText("Limit 1.05 pu")
    panel = window.panel_inspector
    panel.title.setText("Bus voltages (synthetic data)")
    panel.axis.setCurrentIndex(panel.axis.findData("x_axis"))
    panel.label.setText("Hour")
    panel.axis.setCurrentIndex(panel.axis.findData("y_axis"))
    panel.label.setText("Voltage (pu)")
    window.layer_list.setCurrentRow(2)
    window.show_inspector(0)
    studio.shot("window")
    window.close()


def figures(paths: dict[str, Path]) -> None:
    options = ImportOptions(sep=";", decimal=",", encoding="utf-8-sig")
    sources = [DataSource(id=name, path=str(path), options=options) for name, path in paths.items()]
    tables, units, _ = load_data(Project(sources=sources))
    ids: list[str] = []

    def layer(kind: str, source: str = "", x: str = "", y: str = "", **more) -> LayerSpec:
        ids.append(f"{kind}{len(ids)}")
        return LayerSpec(id=ids[-1], kind=kind, source=source, x=x, y=y, **more)

    def energy(kind: str, y: str, **more) -> LayerSpec:
        return layer(kind, "energy", "hour", y, **more)

    def draw(name: str, panels, **more) -> None:
        for number, panel in enumerate(panels, start=1):
            panel.id = f"p{number}"
        figure = FigureSpec(
            width_in=4.0, height_in=2.8, panels=panels, font_size=8.0, dpi=200, **more
        )
        export_figure(figure, tables, OUT / f"{name}.png", units=units, overwrite=True)

    solar = {"label": "Solar", "color": ORANGE}
    demand = {"label": "Load", "color": BLUE}
    limit = {"value": 1.05, "color": RED, "linestyle": "--"}

    envelopes = [
        PanelSpec(
            title=f"Bus {number}",
            legend=number == 1,
            legend_location="lower right",
            layers=[
                layer(
                    "area",
                    "ranges",
                    "hour",
                    "v_max",
                    y2="v_min",
                    filters=[FilterSpec("bus", "==", bus)],
                    label="Daily range",
                    color=BLUE,
                    alpha=0.35,
                ),
                layer("hline", label="1.05 pu", **limit),
            ],
        )
        for number, bus in enumerate(BUSES, start=1)
    ]
    draw("panels", envelopes, rows=2, cols=2, share_x=True, share_y=True)
    draw(
        "hatching",
        [
            PanelSpec(
                title="Highlight only what exceeds a limit",
                layers=[
                    energy(
                        "area",
                        "solar_kw",
                        baseline=300.0,
                        condition="greater",
                        interpolate=True,
                        hatch="////",
                        color="#d55e00",
                        alpha=0.4,
                        label="Surplus",
                    ),
                    energy("line", "solar_kw", **solar),
                    layer("hline", value=300.0, label="Limit", color=RED, linestyle="--"),
                ],
            )
        ],
    )
    draw(
        "stacked",
        [
            PanelSpec(
                title="Stacked bars and a second Y axis",
                legend_location="upper left",
                layers=[
                    energy("bar", "load_kw", stack="a", **demand),
                    energy("bar", "solar_kw", stack="a", **solar),
                    layer(
                        "line",
                        "voltages",
                        "hour",
                        "bus_3",
                        axis="right",
                        label="Voltage",
                        color="#222222",
                        linestyle="--",
                    ),
                ],
            )
        ],
    )
    draw(
        "zoom",
        [
            PanelSpec(
                title="Zoom inset and computed statistics",
                legend=False,
                layers=[
                    energy("line", "solar_kw", **solar),
                    energy("line", "load_kw", **demand),
                    layer(
                        "zoom",
                        value=17.0,
                        value2=21.0,
                        y_start=150.0,
                        y_end=320.0,
                        color="#555555",
                        box=[0.09, 0.50, 0.26, 0.27],
                    ),
                    layer(
                        "text",
                        "energy",
                        value=0.03,
                        value2=0.95,
                        monospace=True,
                        color="#000000",
                        stats=[
                            StatSpec(
                                op="max", column="solar_kw", label="Peak", unit="kW", decimals=0
                            ),
                            StatSpec(
                                op="integral",
                                column="solar_kw",
                                x="hour",
                                label="Energy",
                                unit="kWh",
                                decimals=0,
                            ),
                        ],
                    ),
                ],
            )
        ],
    )


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        paths = data(Path(folder))
        figures(paths)
        window_picture(paths)


if __name__ == "__main__":
    main()
