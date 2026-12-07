"""Gera r01_sintetico.csv: dados SINTÉTICOS (não extraídos das imagens de referência)."""

import math
from pathlib import Path

lines = ["hora;PV1;PV2;PV3;PV4;PV5;PV6"]
for hour in range(24):
    sun = max(0.0, math.sin((hour - 6) / 12 * math.pi))
    values = [1.014 - 0.007 * k + (0.020 + 0.003 * k) * sun for k in range(6)]
    lines.append(";".join([str(hour)] + [f"{v:.4f}".replace(".", ",") for v in values]))
Path(__file__).with_name("r01_sintetico.csv").write_text(
    "\n".join(lines) + "\n", encoding="utf-8-sig"
)
