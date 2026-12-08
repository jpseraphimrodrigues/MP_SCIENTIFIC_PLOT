"""Scale, limits, ticks and formats of one axis."""

import matplotlib.dates
import numpy as np
from matplotlib.ticker import Formatter, MaxNLocator, MultipleLocator

from ..models import AxisSpec
from .series import Diagnostic

MAX_TICKS = 1000
MAX_DECIMALS = 12


def _exact(value: float, decimals: int, scale: float) -> bool:
    return abs(round(value, decimals) - value) <= 1e-9 * scale


class _DecimalFormatter(Formatter):
    """The chosen decimal places, or more when they would put a wrong number on a tick."""

    def __init__(self, decimals: int):
        self.decimals = decimals
        self.places = decimals

    def __call__(self, value, pos=None):
        return f"{value:.{self.places}f}"

    def format_ticks(self, values):
        steps = np.diff(np.unique(values))
        self.places = self.decimals
        while self.places < MAX_DECIMALS and not all(
            _exact(v, self.places, abs(v) or (steps.min() if steps.size else 1)) for v in values
        ):
            self.places += 1
        return super().format_ticks(values)


class _DecimalLocator(MaxNLocator):
    """Automatic ticks that can be written with the chosen decimal places."""

    def __init__(self, decimals: int):
        super().__init__(nbins="auto", steps=[1, 2, 5, 10])
        self.smallest = 10.0**-decimals

    def tick_values(self, vmin, vmax):
        ticks = super().tick_values(vmin, vmax)
        if len(ticks) < 2 or ticks[1] - ticks[0] >= self.smallest * (1 - 1e-9):
            return ticks
        return MultipleLocator(self.smallest).tick_values(vmin, vmax)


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

    low, high = sorted(axis.get_view_interval())
    if spec.decimals is not None and not categorical:
        axis.set_major_formatter(_DecimalFormatter(spec.decimals))
        if spec.scale == "linear":
            smallest = 10.0**-spec.decimals
            more = f"Eixo {title}: as marcas mostram mais casas decimais que o escolhido"
            if spec.tick_step is not None:
                if not _exact(spec.tick_step, spec.decimals, spec.tick_step):
                    warn(f"{more}, por causa do passo.")
            elif high - low < 2 * smallest:  # not even two ticks would fit
                warn(f"{more}, porque o intervalo é pequeno.")
            else:
                axis.set_major_locator(_DecimalLocator(spec.decimals))
    if spec.tick_step is not None:
        if categorical or spec.scale == "log":
            warn(f"Passo das marcas de {title} só vale para eixo numérico linear.")
        elif (high - low) / spec.tick_step > MAX_TICKS:
            warn(f"Passo das marcas de {title} pequeno demais; ignorado.")
        else:
            axis.set_major_locator(MultipleLocator(spec.tick_step))
    if spec.date_format and kind == "data":
        axis.set_major_formatter(matplotlib.dates.DateFormatter(spec.date_format))
    if spec.rotation:
        ax.tick_params(axis=name, labelrotation=spec.rotation)
