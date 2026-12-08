from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QListWidget, QWidget

ZONES = {"x": "Solte aqui: X", "left": "Solte aqui: Y esquerdo", "right": "Solte aqui: Y direito"}


class DropZones(QWidget):
    """Targets for dragging columns. The X combo and the add button do the same by keyboard."""

    def __init__(self, columns: QListWidget, dropped: Callable[[str, list[str]], None]):
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        for target, text in ZONES.items():
            layout.addWidget(_Zone(target, text, columns, dropped))


class _Zone(QLabel):
    def __init__(self, target: str, text: str, columns: QListWidget, dropped):
        super().__init__(text, alignment=Qt.AlignmentFlag.AlignCenter)
        self._target, self._columns, self._dropped = target, columns, dropped
        self.setAcceptDrops(True)
        self.setStyleSheet("border: 1px dashed palette(text); padding: 6px; margin: 4px 2px;")

    def dragEnterEvent(self, event) -> None:
        if event.source() is self._columns:
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:
        names = [item.data(Qt.ItemDataRole.UserRole) for item in self._columns.selectedItems()]
        # copy, so the list does not remove the dragged items
        event.setDropAction(Qt.DropAction.CopyAction)
        event.accept()
        self._dropped(self._target, names)
