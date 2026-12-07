import pandas as pd
from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt

ROOT = QModelIndex()


class TableModel(QAbstractTableModel):
    """Virtualized view of a DataFrame: Qt only asks for the visible cells."""

    def __init__(self, data: pd.DataFrame, parent=None):
        super().__init__(parent)
        self._data = data

    def rowCount(self, parent=ROOT) -> int:
        return 0 if parent.isValid() else len(self._data)

    def columnCount(self, parent=ROOT) -> int:
        return 0 if parent.isValid() else len(self._data.columns)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if role != Qt.ItemDataRole.DisplayRole or not index.isValid():
            return None
        value = self._data.iat[index.row(), index.column()]
        return "(ausente)" if pd.isna(value) else str(value)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if role != Qt.ItemDataRole.DisplayRole:
            return None
        if orientation == Qt.Orientation.Horizontal:
            return str(self._data.columns[section])
        return str(section + 1)


def type_name(column: pd.Series) -> str:
    if pd.api.types.is_datetime64_any_dtype(column):
        return "data"
    return "número" if pd.api.types.is_numeric_dtype(column) else "texto"
