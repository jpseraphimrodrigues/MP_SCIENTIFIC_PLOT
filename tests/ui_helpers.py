from PySide6.QtCore import Qt

from scientific_plot_studio.data import read_table, sniff


def add_csv(window, path):
    options, _ = sniff(path)
    window.add_source(path, options, read_table(path, options))


def add_lines(window, *columns, kind="line"):
    window.x_combo.setCurrentIndex(window.x_combo.findData("hora"))
    for row in range(window.columns.count()):
        item = window.columns.item(row)
        item.setSelected(item.data(Qt.ItemDataRole.UserRole) in columns)
    window.kind_combo.setCurrentIndex(window.kind_combo.findData(kind))
    window.add_button.click()
    window.refresh()


def drawn_lines(window):
    return window.preview.figure.axes[0].lines
