"""Screenshots of the window, plus startup, memory and drawing figures, to compare versions.

uv run python tools/capture_ui.py FOLDER [light|dark]   (runs without a display)
"""

import hashlib
import os
import resource
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
start = time.perf_counter()

from PySide6.QtWidgets import QApplication  # noqa: E402

from scientific_plot_studio.data import load_data, read_table, sniff  # noqa: E402
from scientific_plot_studio.persistence import load_project  # noqa: E402
from scientific_plot_studio.rendering import export_figure  # noqa: E402

FIXTURES = Path(__file__).resolve().parent.parent / "tests" / "fixtures"


def main(folder: Path, theme: str) -> None:
    app = QApplication.instance() or QApplication([])
    try:  # absent in the version before themes
        from scientific_plot_studio.ui import theme as themes

        themes.apply(app, theme)
    except ImportError:
        pass
    from scientific_plot_studio.ui.main_window import MainWindow

    window = MainWindow()
    window.confirm_discard = lambda: True
    window.show()
    app.processEvents()
    print(f"início até a janela: {time.perf_counter() - start:.2f} s")

    def shot(name: str, width: int = 1366, height: int = 768) -> None:
        window.resize(width, height)
        for _ in range(3):
            app.processEvents()
        window.refresh()
        app.processEvents()
        window.grab().save(str(folder / f"{name}-{theme}.png"))

    folder.mkdir(parents=True, exist_ok=True)
    shot("1-vazio")
    csv = FIXTURES / "r01_sintetico.csv"
    options, _ = sniff(csv)
    window.add_source(csv, options, read_table(csv, options))
    shot("2-csv")
    window.x_combo.setCurrentIndex(0)
    window.columns.item(1).setSelected(True)
    window.add_button.click()
    shot("3-simples")
    window.open_project(FIXTURES / "r04_sintetico.splot.json")
    shot("4-composto")
    share = window.preview.width() / window.width()
    print(f"largura do canvas em 1366: {share:.0%}")
    shot("5-composto-1280", 1280, 720)

    times = []
    for _ in range(5):
        began = time.perf_counter()
        window.refresh()
        times.append(time.perf_counter() - began)
    print(f"redesenho R04 (mediana): {sorted(times)[2]:.2f} s")
    print(f"memória de pico: {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024} MB")

    digest = hashlib.sha256()
    with tempfile.TemporaryDirectory() as temporary:
        for number in range(1, 10):
            project = load_project(FIXTURES / f"r0{number}_sintetico.splot.json")
            tables, units, _ = load_data(project)
            target = Path(temporary) / f"{number}.png"
            export_figure(project.figure, tables, target, units=units)
            digest.update(target.read_bytes())
    print(f"impressão das exportações R01–R09: {digest.hexdigest()[:16]}")


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else "light")
