"""Application icon and splash screen, drawn in code (the same art feeds the installers)."""

from importlib.metadata import PackageNotFoundError, version

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPixmap

NAME = "Scientific Plot Studio"
BACKGROUND = "#14324a"


def logo(size: int) -> QPixmap:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    _draw_logo(painter, size)
    painter.end()
    return pixmap


def _draw_logo(painter: QPainter, size: float) -> None:
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(size / 100, size / 100)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(BACKGROUND))
    painter.drawRoundedRect(QRectF(0, 0, 100, 100), 20, 20)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(QColor("#9fb8cc"), 3))
    painter.drawPolyline([QPointF(18, 18), QPointF(18, 82), QPointF(84, 82)])
    for color, start, first, second, end in (
        ("#ff9f43", (18, 70), (42, 8), (58, 92), (84, 30)),
        ("#4db6ff", (18, 54), (40, 78), (62, 20), (84, 62)),
    ):
        curve = QPainterPath(QPointF(*start))
        curve.cubicTo(QPointF(*first), QPointF(*second), QPointF(*end))
        pen = QPen(QColor(color), 5)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawPath(curve)
    painter.restore()


def splash_pixmap() -> QPixmap:
    pixmap = QPixmap(460, 260)
    pixmap.fill(QColor(BACKGROUND))
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.translate(180, 24)
    _draw_logo(painter, 100)
    painter.resetTransform()
    painter.setPen(QColor("white"))
    font = QFont(painter.font())
    font.setPixelSize(26)
    font.setBold(True)
    painter.setFont(font)
    painter.drawText(QRectF(0, 140, 460, 36), Qt.AlignmentFlag.AlignCenter, NAME)
    font.setPixelSize(14)
    font.setBold(False)
    painter.setFont(font)
    painter.setPen(QColor("#9fb8cc"))
    subtitle = "Figuras científicas a partir de CSV"
    painter.drawText(QRectF(0, 180, 460, 22), Qt.AlignmentFlag.AlignCenter, subtitle)
    try:
        footer = f"versão {version('scientific-plot-studio')} · carregando…"
    except PackageNotFoundError:
        footer = "carregando…"
    painter.drawText(QRectF(0, 222, 460, 22), Qt.AlignmentFlag.AlignCenter, footer)
    painter.end()
    return pixmap
