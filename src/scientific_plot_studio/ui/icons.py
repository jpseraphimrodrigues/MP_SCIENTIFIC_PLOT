"""Monochrome line icons written as SVG, tinted with the theme. Own drawings: no license to carry."""

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QAbstractButton

from . import theme

PIXELS = (16, 20, 24, 32, 40, 48)  # 100 % to 200 % screen scale
PROPERTY = "splot_icon"
SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" '
    'stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">{body}</svg>'
)
FRAME = '<rect x="3" y="4" width="18" height="16"/>'
DRAWINGS = {
    "open": '<path d="M3 19V5h6l2 2h10v12z"/><path d="M3 10h18"/>',
    "project": '<path d="M5 3h10l4 4v14H5z"/><path d="M15 3v4h4"/><path d="M8 17l3-4 2 2 3-5"/>',
    "save": '<path d="M4 4h13l3 3v13H4z"/><path d="M8 4v5h7V4"/><rect x="7" y="13" width="10" height="7"/>',
    "export": '<path d="M5 13v7h14v-7"/><path d="M12 15V3"/><path d="M7 8l5-5 5 5"/>',
    "undo": '<path d="M9 5L4 10l5 5"/><path d="M4 10h10a6 6 0 010 12h-2"/>',
    "redo": '<path d="M15 5l5 5-5 5"/><path d="M20 10H10a6 6 0 000 12h2"/>',
    "home": '<path d="M3 11l9-8 9 8"/><path d="M5 10v11h14V10"/>',
    "back": '<path d="M11 5l-7 7 7 7"/><path d="M4 12h16"/>',
    "forward": '<path d="M13 5l7 7-7 7"/><path d="M20 12H4"/>',
    "pan": '<path d="M12 3v18M3 12h18"/><path d="M9 6l3-3 3 3M9 18l3 3 3-3M6 9l-3 3 3 3M18 9l3 3-3 3"/>',
    "zoom": '<circle cx="10" cy="10" r="6.5"/><path d="M15 15l6 6"/><path d="M7 10h6M10 7v6"/>',
    "zoom_box": '<rect x="3" y="9" width="9" height="11"/><rect x="13" y="3" width="8" height="8"/><path d="M12 9l1-6M12 20l9-9"/>',
    "graph": '<path d="M3 3v18h18"/><path d="M6 16l4-7 4 4 6-8"/>',
    "data": FRAME + '<path d="M3 9.5h18M3 14.5h18M11 4v16"/>',
    "split": '<rect x="2" y="4" width="20" height="16"/><path d="M12 4v16"/><path d="M4 16l3-6 3 3M14 9h6M14 12h6M14 15h6"/>',
    "panel_left": FRAME + '<path d="M9 4v16"/><path d="M5.5 8h1M5.5 11h1"/>',
    "panel_right": FRAME + '<path d="M15 4v16"/><path d="M17.5 8h1M17.5 11h1"/>',
    "panel_bottom": FRAME + '<path d="M3 14h18"/><path d="M6 17h6"/>',
    "edit": '<path d="M4 20l1-5L16 4l4 4L9 19z"/><path d="M13 7l4 4"/>',
    "duplicate": '<rect x="8" y="8" width="13" height="13"/><path d="M16 8V3H3v13h5"/>',
    "remove": '<path d="M4 6h16M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7M14 10v7"/>',
    "up": '<path d="M12 20V4M6 10l6-6 6 6"/>',
    "down": '<path d="M12 4v16M6 14l6 6 6-6"/>',
}


def icon(name: str) -> QIcon:
    result = QIcon()
    for mode, token, opacity in (
        (QIcon.Mode.Normal, "text", 1.0),
        (QIcon.Mode.Disabled, "muted", 0.45),
    ):
        tint = QColor(theme.color(token)).name()
        renderer = QSvgRenderer(QByteArray(SVG.format(color=tint, body=DRAWINGS[name]).encode()))
        for size in PIXELS:
            pixmap = QPixmap(size, size)
            pixmap.fill(Qt.GlobalColor.transparent)
            painter = QPainter(pixmap)
            painter.setOpacity(opacity)
            renderer.render(painter, QRectF(0, 0, size, size))
            painter.end()
            result.addPixmap(pixmap, mode)
    return result


def set_icon(target, name: str) -> None:
    """Give an action or button an icon that `retint` redraws when the theme changes."""
    target.setProperty(PROPERTY, name)
    target.setIcon(icon(name))


def retint(window) -> None:
    for kind in (QAction, QAbstractButton):
        for target in window.findChildren(kind):
            if name := target.property(PROPERTY):
                target.setIcon(icon(name))
