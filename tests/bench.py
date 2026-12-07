"""Medição manual, fora da suíte: uv run python tests/bench.py"""

import resource
import tempfile
import time
from pathlib import Path

import numpy as np

from scientific_plot_studio.data import read_table
from scientific_plot_studio.models import FigureSpec, ImportOptions, LayerSpec, PanelSpec
from scientific_plot_studio.rendering import export_figure

with tempfile.TemporaryDirectory() as folder:
    path = Path(folder) / "grande.csv"
    values = np.random.default_rng(0).random((100_000, 20))
    header = ";".join(f"c{i}" for i in range(20))
    np.savetxt(path, values, delimiter=";", header=header, comments="", fmt="%.6f")
    start = time.perf_counter()
    table = read_table(path, ImportOptions(sep=";"))
    print(f"importação 100 mil x 20: {time.perf_counter() - start:.2f} s")

layers = [LayerSpec(id=str(i), kind="line", source="s", x="c0", y=f"c{i}") for i in range(1, 7)]
data = {"s": table.data.head(10_000).sort_values("c0")}
spec = FigureSpec(dpi=100, panels=[PanelSpec(layers=layers)])


def smooth(frame):
    x = frame["c0"]
    return frame.assign(
        **{f"c{i}": np.sin(20 * x + i) + 0.01 * frame[f"c{i}"] for i in range(1, 7)}
    )


for label, values in (
    ("ruído puro (pior caso)", data["s"]),
    ("curvas suaves", smooth(data["s"])),
):
    with tempfile.TemporaryDirectory() as folder:
        start = time.perf_counter()
        export_figure(spec, {"s": values}, Path(folder) / "f.png")
        print(f"desenho 6 séries x 10 mil pontos, {label}: {time.perf_counter() - start:.2f} s")
print(f"pico de memória: {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024:.0f} MB")
