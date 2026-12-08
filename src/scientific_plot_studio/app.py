import sys
import tempfile
import traceback
from pathlib import Path

from PySide6.QtCore import QLibraryInfo, QSettings, Qt, QTranslator
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMessageBox, QSplashScreen

from .ui import theme
from .ui.branding import NAME, logo, splash_pixmap

# the window and the plotting libraries are imported later, with the splash already on screen


def report_unexpected(kind, value, trace) -> None:
    """A bug in a slot would otherwise only reach the terminal."""
    traceback.print_exception(kind, value, trace)
    QMessageBox.critical(
        None,
        "Erro inesperado",
        f"{kind.__name__}: {value}\n\nSalve o projeto com outro nome e anote o que estava fazendo.",
    )


def selftest(folder: Path) -> int:
    """Open the window and export every format: proves that a packaged program is complete."""
    import pandas as pd

    from .models import FigureSpec, LayerSpec, PanelSpec
    from .rendering import export_figure
    from .ui.main_window import MainWindow

    MainWindow().deleteLater()
    table = pd.DataFrame({"x": [0.0, 1.0, 2.0], "y": [1.0, 3.0, 2.0]})
    layer = LayerSpec(id="a", kind="line", source="s", x="x", y="y")
    spec = FigureSpec(panels=[PanelSpec(layers=[layer])], dpi=100)
    for suffix in ("png", "svg", "pdf", "tiff", "eps"):
        export_figure(spec, {"s": table}, Path(folder) / f"selftest.{suffix}")
    return 0


def main() -> int:
    app = QApplication(sys.argv)
    if "--selftest" in app.arguments():
        try:  # report the failure through the exit code, which the build checks
            with tempfile.TemporaryDirectory() as folder:
                return selftest(Path(folder))
        except Exception:
            traceback.print_exc()
            return 1
    app.setOrganizationName("ScientificPlotStudio")
    app.setApplicationName(NAME)
    saved = QSettings().value("theme", "system")
    theme.apply(app, saved if saved in theme.MODES else "system")
    app.styleHints().colorSchemeChanged.connect(
        lambda _: QSettings().value("theme", "system") == "system" and theme.apply(app, "system")
    )
    app.setWindowIcon(QIcon(logo(256)))
    splash = QSplashScreen(splash_pixmap(), Qt.WindowType.WindowStaysOnTopHint)
    splash.show()
    app.processEvents()
    sys.excepthook = report_unexpected
    translator = QTranslator(app)  # Qt's own buttons and dialogs in Portuguese
    translations = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    if translator.load("qtbase_pt_BR", translations):
        app.installTranslator(translator)
    from .ui.main_window import MainWindow

    window = MainWindow()
    window.show()
    splash.finish(window)
    # optional argument: a project or a data file to open
    for path in app.arguments()[1:2]:
        if path.lower().endswith(".json"):
            window.open_project(path)
        else:
            window.open_csv(path)
    return app.exec()
