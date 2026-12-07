import sys

from PySide6.QtCore import QLibraryInfo, QTranslator
from PySide6.QtWidgets import QApplication

from .ui.main_window import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    translator = QTranslator(app)  # Qt's own buttons and dialogs in Portuguese
    translations = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    if translator.load("qtbase_pt_BR", translations):
        app.installTranslator(translator)
    window = MainWindow()
    window.show()
    # optional argument: a project or a data file to open
    for path in app.arguments()[1:2]:
        if path.lower().endswith(".json"):
            window.open_project(path)
        else:
            window.open_csv(path)
    return app.exec()
