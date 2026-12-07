"""Small line icons drawn in code: the same on every system and no image files to ship."""

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPalette, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import QApplication

SIZE = 24  # drawing units; the pixmap has twice as many pixels for dense screens


def icon(name: str) -> QIcon:
    pixmap = QPixmap(SIZE * 2, SIZE * 2)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(2, 2)
    color = QApplication.palette().color(QPalette.ColorRole.ButtonText)
    pen = QPen(color, 1.7)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    _DRAWINGS[name](painter, color)
    painter.end()
    return QIcon(pixmap)


def _lines(painter, *points) -> None:
    painter.drawPolyline(QPolygonF([QPointF(x, y) for x, y in points]))


def _graph(painter, color) -> None:
    _lines(painter, (3, 3), (3, 21), (21, 21))
    _lines(painter, (6, 16), (10, 9), (14, 13), (20, 5))


def _data(painter, color) -> None:
    painter.drawRect(QRectF(3, 4, 18, 16))
    for y in (9.5, 14.5):
        _lines(painter, (3, y), (21, y))
    _lines(painter, (11, 4), (11, 20))


def _split(painter, color) -> None:
    painter.drawRect(QRectF(2, 4, 20, 16))
    _lines(painter, (12, 4), (12, 20))
    _lines(painter, (4, 16), (7, 10), (10, 13))
    for y in (9, 12, 15):
        _lines(painter, (14, y), (20, y))


def _panel(side: QRectF):
    def draw(painter, color) -> None:
        painter.drawRect(QRectF(3, 4, 18, 16))
        painter.fillRect(side, QColor(color))

    return draw


def _duplicate(painter, color) -> None:
    painter.drawRect(QRectF(8, 8, 13, 13))
    _lines(painter, (16, 8), (16, 3), (3, 3), (3, 16), (8, 16))


def _remove(painter, color) -> None:
    _lines(painter, (4, 6), (20, 6))
    _lines(painter, (9, 6), (9, 3), (15, 3), (15, 6))
    _lines(painter, (6, 6), (7, 21), (17, 21), (18, 6))
    for x in (10, 14):
        _lines(painter, (x, 10), (x, 17))


def _up(painter, color) -> None:
    _lines(painter, (12, 20), (12, 4))
    _lines(painter, (6, 10), (12, 4), (18, 10))


def _down(painter, color) -> None:
    _lines(painter, (12, 4), (12, 20))
    _lines(painter, (6, 14), (12, 20), (18, 14))


_DRAWINGS = {
    "graph": _graph,
    "data": _data,
    "split": _split,
    "panel_left": _panel(QRectF(3, 4, 6, 16)),
    "panel_right": _panel(QRectF(15, 4, 6, 16)),
    "panel_bottom": _panel(QRectF(3, 14, 18, 6)),
    "duplicate": _duplicate,
    "remove": _remove,
    "up": _up,
    "down": _down,
}
