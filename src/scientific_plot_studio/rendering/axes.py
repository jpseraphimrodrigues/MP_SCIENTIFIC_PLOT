"""Scale, limits, ticks and formats of one axis."""

import matplotlib.dates
import numpy as np
from matplotlib.ticker import FormatStrFormatter, MultipleLocator

from ..models import AxisSpec
from .series import Diagnostic

MAX_TICKS = 1000


def configure_axis(
    ax, name: str, spec: AxisSpec, kind: str | None, values, diagnostics: list[Diagnostic]
) -> None:
    """name: "x" or "y". kind: of X data ("data", "texto"), None for numbers."""
    axis = ax.xaxis if name == "x" else ax.yaxis
    title = name.upper()

    def warn(message: str) -> None:
        diagnostics.append(Diagnostic("warning", message))

    (ax.set_xlabel if name == "x" else ax.set_ylabel)(spec.label)
    categorical = kind in ("data", "texto")
    if spec.scale == "log":
        if categorical:
            warn(f"Escala log não se aplica a eixo de {kind}.")
        else:
            hidden = sum(int(np.sum(v <= 0)) for v in values)
            if hidden:
                warn(f"Escala log em {title}: {hidden} valor(es) não positivo(s) não aparecem.")
            (ax.set_xscale if name == "x" else ax.set_yscale)("log")

    if (spec.min, spec.max) != (None, None):
        if categorical:
            warn(f"Limites manuais de {title} não se aplicam a eixo de {kind}.")
        else:
            (ax.set_xlim if name == "x" else ax.set_ylim)(spec.min, spec.max)
            one_sided = (spec.min is None) != (spec.max is None)
            if one_sided and axis.get_inverted():
                warn(f"Eixo {title} invertido pelo limite manual: informe também o outro limite.")
    if spec.invert:
        axis.set_inverted(True)

    if spec.tick_step is not None:
        low, high = sorted(axis.get_view_interval())
        if categorical or spec.scale == "log":
            warn(f"Passo das marcas de {title} só vale para eixo numérico linear.")
        elif (high - low) / spec.tick_step > MAX_TICKS:
            warn(f"Passo das marcas de {title} pequeno demais; ignorado.")
        else:
            axis.set_major_locator(MultipleLocator(spec.tick_step))
    if spec.decimals is not None and not categorical:
        axis.set_major_formatter(FormatStrFormatter(f"%.{spec.decimals}f"))
    if spec.date_format and kind == "data":
        axis.set_major_formatter(matplotlib.dates.DateFormatter(spec.date_format))
    if spec.rotation:
        ax.tick_params(axis=name, labelrotation=spec.rotation)
