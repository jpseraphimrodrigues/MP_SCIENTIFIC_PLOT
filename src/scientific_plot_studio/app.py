import sys

import numpy as np
import pandas as pd
from PySide6.QtWidgets import QApplication

from .models import AxisSpec, FigureSpec, LayerSpec, PanelSpec
from .ui.main_window import MainWindow


def _demo() -> tuple[FigureSpec, dict[str, pd.DataFrame]]:
    hours = np.arange(24)
    table = pd.DataFrame({"hora": hours, "tensao": 1.0 + 0.04 * np.sin((hours - 6) / 24 * 6.283)})
    layer = LayerSpec(id="a", kind="line", source="demo", x="hora", y="tensao", marker="o")
    panel = PanelSpec(
        x_axis=AxisSpec(label="Hora do dia"),
        y_axis=AxisSpec(label="Tensão [pu]"),
        layers=[layer],
    )
    return FigureSpec(title="Dados sintéticos de demonstração", panels=[panel]), {"demo": table}


def main() -> int:
    app = QApplication(sys.argv)
    window = MainWindow(*_demo())
    window.show()
    return app.exec()
