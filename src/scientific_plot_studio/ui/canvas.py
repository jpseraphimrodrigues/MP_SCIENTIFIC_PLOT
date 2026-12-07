from collections.abc import Mapping

import pandas as pd
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PySide6.QtCore import QSize
from PySide6.QtWidgets import QSizePolicy, QWidget

from ..models import FigureSpec
from ..rendering import Diagnostic, render
from ..rendering.renderer import layout_check, style_context


class PreviewCanvas(QWidget):
    """Figure at its physical size, scaled to fit: the preview only changes the screen DPI."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.figure = Figure()
        self.canvas = FigureCanvasQTAgg(self.figure)
        self.canvas.setParent(self)
        self._size_in = (7.1, 4.0)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def sizeHint(self) -> QSize:
        return QSize(800, 500)

    def show_figure(
        self,
        spec: FigureSpec,
        tables: Mapping[str, pd.DataFrame],
        units: Mapping[str, Mapping[str, str]] | None = None,
    ) -> list[Diagnostic]:
        self._size_in = (spec.width_in, spec.height_in)
        self._fit()
        try:
            _, diagnostics = render(spec, tables, self.figure, units)
            with style_context(spec.font_size), layout_check(diagnostics):
                self.canvas.draw()
        except Exception as error:  # e.g. invalid mathtext only fails at draw time
            self.figure.clear()
            return [Diagnostic("error", f"Não foi possível desenhar a figura: {error}")]
        return diagnostics

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._fit()

    def _fit(self) -> None:
        width_in, height_in = self._size_in
        scale = max(min(self.width() / width_in, self.height() / height_in), 10)
        width, height = round(width_in * scale), round(height_in * scale)
        self.figure.set_dpi(scale * self.canvas.devicePixelRatioF())
        self.canvas.setGeometry(
            (self.width() - width) // 2, (self.height() - height) // 2, width, height
        )
        self.figure.set_size_inches(width_in, height_in, forward=False)
        self.canvas.draw_idle()
