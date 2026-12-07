import pandas as pd
from PySide6.QtWidgets import QMainWindow

from ..models import FigureSpec
from .canvas import PreviewCanvas


class MainWindow(QMainWindow):
    def __init__(self, spec: FigureSpec, tables: dict[str, pd.DataFrame]):
        super().__init__()
        self.setWindowTitle("Scientific Plot Studio")
        self.preview = PreviewCanvas()
        self.setCentralWidget(self.preview)
        self.resize(1280, 720)
        diagnostics = self.preview.show_figure(spec, tables)
        self.statusBar().showMessage("; ".join(d.message for d in diagnostics))
