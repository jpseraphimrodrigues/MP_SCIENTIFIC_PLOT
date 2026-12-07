"""Medição manual, fora da suíte: uv run python tests/bench.py"""

import io
import resource
import tempfile
import time
from pathlib import Path

import numpy as np

from scientific_plot_studio.data import read_table
from scientific_plot_studio.models import FigureSpec, ImportOptions, LayerSpec, PanelSpec
from scientific_plot_studio.rendering import render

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
start = time.perf_counter()
figure, _ = render(FigureSpec(dpi=100, panels=[PanelSpec(layers=layers)]), data)
figure.savefig(io.BytesIO(), format="png")  # forces a real Agg draw
print(f"desenho 6 séries x 10 mil pontos: {time.perf_counter() - start:.2f} s")
print(f"pico de memória: {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024:.0f} MB")
