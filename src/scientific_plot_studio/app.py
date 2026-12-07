import sys
import traceback

from PySide6.QtCore import QLibraryInfo, QTranslator
from PySide6.QtWidgets import QApplication, QMessageBox

from .ui.main_window import MainWindow


def report_unexpected(kind, value, trace) -> None:
    """A bug in a slot would otherwise only reach the terminal."""
    traceback.print_exception(kind, value, trace)
    QMessageBox.critical(
        None,
        "Erro inesperado",
        f"{kind.__name__}: {value}\n\nSalve o projeto com outro nome e anote o que estava fazendo.",
    )


def main() -> int:
    app = QApplication(sys.argv)
    sys.excepthook = report_unexpected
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
