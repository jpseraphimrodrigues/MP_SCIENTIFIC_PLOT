from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QCompleter, QFormLayout, QWidget


def property_form(widget: QWidget) -> QFormLayout:
    """Label beside the field; above it when the system font leaves no room for both."""
    form = QFormLayout(widget)
    form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
    return form


def narrow(box: QComboBox) -> QComboBox:
    """Lets the combo follow the panel width instead of its longest item."""
    box.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    box.setMinimumContentsLength(6)
    return box


def combo(items: dict[str, str]) -> QComboBox:
    """Combo showing Portuguese labels; currentData() is the model value."""
    box = narrow(QComboBox())
    for value, label in items.items():
        box.addItem(label, value)
    return box


def search_combo() -> QComboBox:
    """Combo that can be searched by typing, without creating new entries."""
    box = narrow(QComboBox())
    box.setEditable(True)
    box.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
    box.completer().setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
    box.completer().setFilterMode(Qt.MatchFlag.MatchContains)
    box.lineEdit().editingFinished.connect(
        lambda: box.setEditText(box.itemText(box.currentIndex()))
    )
    return box
