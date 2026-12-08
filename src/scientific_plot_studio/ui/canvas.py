from collections.abc import Mapping

import pandas as pd
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from matplotlib.patheffects import withStroke
from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtWidgets import (
    QLabel,
    QPushButton,
    QRubberBand,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ..models import FigureSpec
from ..rendering import Diagnostic, render
from ..rendering.renderer import layout_check, style_context

HIGHLIGHT = "#ffc400"


class PreviewCanvas(QWidget):
    """Figure at its physical size, scaled to fit: the preview only changes the screen DPI."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.figure = Figure()
        self.canvas = FigureCanvasQTAgg(self.figure)
        self.canvas.setParent(self)
        # follows the mouse during a drag: redrawing the figure would be too slow
        self.outline = QRubberBand(QRubberBand.Shape.Rectangle, self.canvas)
        self._size_in = (7.1, 4.0)
        self._font_size = 10.0
        self.highlighted: tuple[str, ...] = ()  # gids of the selected layers; screen only
        self.home: dict = {}  # axes -> limits as rendered, to tell whether the user zoomed
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setObjectName("stage")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.placeholder = QWidget(self)
        self.message = QLabel(objectName="hint", alignment=Qt.AlignmentFlag.AlignCenter)
        self.open_button = QPushButton("Abrir CSV…")
        layout = QVBoxLayout(self.placeholder)
        layout.addStretch()
        layout.addWidget(self.message)
        layout.addWidget(self.open_button, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addStretch()
        self.placeholder.hide()

    def show_empty(self, message: str) -> None:
        """Show the invitation instead of blank axes; an empty message shows the figure."""
        self.message.setText(message)
        self.open_button.setVisible("CSV" in message)
        self.placeholder.setVisible(bool(message))
        self.canvas.setVisible(not message)

    def scale(self) -> float:
        """Size on screen relative to the physical size of the figure."""
        return self.figure.dpi / self.canvas.devicePixelRatioF() / self.logicalDpiX()

    def sizeHint(self) -> QSize:
        return QSize(800, 500)

    def show_figure(
        self,
        spec: FigureSpec,
        tables: Mapping[str, pd.DataFrame],
        units: Mapping[str, Mapping[str, str]] | None = None,
    ) -> list[Diagnostic]:
        self._size_in = (spec.width_in, spec.height_in)
        self._font_size = spec.font_size
        self._fit()
        try:
            _, diagnostics = render(spec, tables, self.figure, units)
            self._apply_highlight()
            with style_context(spec.font_size), layout_check(diagnostics):
                self.canvas.draw()
            self.home = {ax: (ax.get_xlim(), ax.get_ylim()) for ax in self.figure.axes}
        except Exception as error:  # e.g. invalid mathtext only fails at draw time
            self.figure.clear()
            return [Diagnostic("error", f"Não foi possível desenhar a figura: {error}")]
        return diagnostics

    def show_outline(self, x0: float, y0: float, width: float, height: float) -> None:
        """Rectangle given in figure pixels, origin at the bottom left like Matplotlib."""
        ratio = self.canvas.devicePixelRatioF()
        top = self.canvas.height() - (y0 + height) / ratio
        rect = (x0 / ratio, top, width / ratio, height / ratio)
        self.outline.setGeometry(QRect(*(round(v) for v in rect)))
        self.outline.show()

    def highlight(self, *gids: str) -> None:
        if gids == self.highlighted:
            return
        self.highlighted = gids
        self._apply_highlight()
        with style_context(self._font_size):
            self.canvas.draw()

    def _apply_highlight(self) -> None:
        for ax in self.figure.axes:
            for artist in [*ax.lines, *ax.collections, *ax.patches, *ax.texts]:
                if "/" not in (artist.get_gid() or ""):
                    continue
                effects = []
                if artist.get_gid() in self.highlighted:
                    width = getattr(artist, "get_linewidth", lambda: 1.5)()
                    width = float(width[0] if hasattr(width, "__len__") else width)
                    effects = [withStroke(linewidth=width + 5, foreground=HIGHLIGHT)]
                artist.set_path_effects(effects)
            for inset in ax.child_axes:  # zoom boxes: their border
                glow = [withStroke(linewidth=6, foreground=HIGHLIGHT)]
                effects = glow if inset.get_gid() in self.highlighted else []
                for spine in inset.spines.values():
                    spine.set_path_effects(effects)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.placeholder.setGeometry(self.rect())
        self._fit()

    def _fit(self) -> None:
        width_in, height_in = self._size_in
        scale = max(min((self.width() - 16) / width_in, (self.height() - 16) / height_in), 10)
        width, height = round(width_in * scale), round(height_in * scale)
        self.figure.set_dpi(scale * self.canvas.devicePixelRatioF())
        self.canvas.setGeometry(
            (self.width() - width) // 2, (self.height() - height) // 2, width, height
        )
        # whole pixels, or the last row of the widget keeps garbage
        self.figure.set_size_inches(width / scale, height / scale, forward=False)
        self.canvas.draw_idle()
