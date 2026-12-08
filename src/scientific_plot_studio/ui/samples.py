"""Small pictures of line styles, markers, hatches and colours, shown inside the choices."""

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QPolygonF

from . import theme

SIZE = QSize(36, 14)
DASHES = {"-": [], "--": [4, 2], "-.": [4, 2, 1, 2], ":": [1, 2]}


def _picture(draw) -> QIcon:
    pixmap = QPixmap(SIZE * 2)
    pixmap.setDevicePixelRatio(2)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    draw(painter)
    painter.end()
    return QIcon(pixmap)


def _pen(width: float = 1.6) -> QPen:
    return QPen(QColor(theme.color("text")), width)


def line_style(style: str) -> QIcon:
    def draw(painter) -> None:
        if style not in DASHES:
            return
        pen = _pen()
        if DASHES[style]:
            pen.setDashPattern(DASHES[style])
        painter.setPen(pen)
        painter.drawLine(QPointF(2, 7), QPointF(34, 7))

    return _picture(draw)


def marker(shape: str) -> QIcon:
    polygons = {
        "^": [(18, 2), (23, 11), (13, 11)],
        "v": [(13, 3), (23, 3), (18, 12)],
        "D": [(18, 2), (23, 7), (18, 12), (13, 7)],
        "s": [(14, 3), (22, 3), (22, 11), (14, 11)],
        "*": [
            (18, 1),
            (20, 5),
            (24, 6),
            (21, 9),
            (22, 13),
            (18, 11),
            (14, 13),
            (15, 9),
            (12, 6),
            (16, 5),
        ],
    }
    strokes = {"x": [(14, 3, 22, 11), (22, 3, 14, 11)], "+": [(18, 2, 18, 12), (13, 7, 23, 7)]}

    def draw(painter) -> None:
        painter.setPen(_pen())
        painter.setBrush(QColor(theme.color("text")))
        if shape in polygons:
            painter.drawPolygon(QPolygonF([QPointF(x, y) for x, y in polygons[shape]]))
        elif shape in ("o", "."):
            radius = 4.5 if shape == "o" else 2
            painter.drawEllipse(QPointF(18, 7), radius, radius)
        for x1, y1, x2, y2 in strokes.get(shape, []):
            painter.drawLine(QPointF(x1, y1), QPointF(x2, y2))

    return _picture(draw)


def hatch(pattern: str) -> QIcon:
    """Like Matplotlib: repeating the symbol makes the hatch denser."""

    def draw(painter) -> None:
        box = QRectF(1, 1, 34, 12)
        painter.setPen(_pen(1))
        painter.drawRect(box)
        painter.setClipRect(box)
        for symbol in set(pattern):
            step = max(8 // pattern.count(symbol), 3)
            for x in range(-12, 48, step):
                if symbol in "/x":
                    painter.drawLine(QPointF(x, 13), QPointF(x + 12, 1))
                if symbol in "\\x":
                    painter.drawLine(QPointF(x, 1), QPointF(x + 12, 13))
                if symbol in "|+":
                    painter.drawLine(QPointF(x, 1), QPointF(x, 13))
                if symbol == "o":
                    painter.drawEllipse(QPointF(x, 7), 2, 2)
                if symbol == ".":
                    painter.drawPoint(QPointF(x, 5))
                    painter.drawPoint(QPointF(x + 2, 9))
                if symbol == "*":
                    painter.drawLine(QPointF(x - 2, 7), QPointF(x + 2, 7))
                    painter.drawLine(QPointF(x, 5), QPointF(x, 9))
            if symbol in "-+":
                for y in range(4, 13, step):
                    painter.drawLine(QPointF(1, y), QPointF(35, y))

    return _picture(draw)


def colour(value: str) -> QIcon:
    def draw(painter) -> None:
        painter.setPen(QPen(QColor(theme.color("divider")), 1))
        painter.setBrush(QColor(value))
        painter.drawRect(QRectF(1, 1, 34, 12))

    return _picture(draw)
