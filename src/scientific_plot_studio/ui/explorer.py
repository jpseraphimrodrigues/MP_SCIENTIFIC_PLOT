"""The list of columns: name on the left, type and unit aligned on the right."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import QListWidget, QStyle, QStyledItemDelegate, QWidget

from . import theme

SEPARATOR = " — "  # the item text is "name [unit] — type"


class ColumnList(QListWidget):
    """Shows the drop targets only while columns are being dragged."""

    zones: QWidget | None = None

    def __init__(self, **options):
        super().__init__(**options)
        self.setItemDelegate(_Delegate(self))
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.ActionsContextMenu)

    def startDrag(self, actions) -> None:
        self.zones.show()
        try:
            super().startDrag(actions)  # returns after the drop
        finally:
            self.zones.hide()


class _Delegate(QStyledItemDelegate):
    def paint(self, painter, option, index) -> None:
        self.initStyleOption(option, index)
        name, _, kind = option.text.rpartition(SEPARATOR)
        if not name:
            super().paint(painter, option, index)
            return
        option.text = ""
        style = option.widget.style()
        style.drawControl(QStyle.ControlElement.CE_ItemViewItem, option, painter, option.widget)
        area = option.rect.adjusted(8, 0, -8, 0)
        metrics = QFontMetrics(option.font)
        room = area.width() - metrics.horizontalAdvance(kind) - 8
        painter.save()
        painter.setPen(option.palette.text().color())
        painter.drawText(
            area,
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
            metrics.elidedText(name, Qt.TextElideMode.ElideMiddle, room),
        )
        painter.setPen(theme.color("muted"))
        painter.drawText(area, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, kind)
        painter.restore()
