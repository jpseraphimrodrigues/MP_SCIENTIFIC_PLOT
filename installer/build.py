"""Build the file to distribute, for the system this runs on (no cross-compilation).

Linux: dist/ScientificPlotStudio-<version>-x86_64.AppImage
Windows: dist/ScientificPlotStudio-<version>-windows.exe

    uv run --group build python installer/build.py

On Linux, appimagetool (https://github.com/AppImage/appimagetool, release 1.9.1) is downloaded
into build/tools on first use and checked against the SHA-256 below.
"""

import hashlib
import os
import shutil
import subprocess
import sys
import sysconfig
import urllib.request
from importlib.metadata import PackageNotFoundError, distribution, version
from pathlib import Path

import PyInstaller.__main__

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
DIST = ROOT / "dist"
NAME = "ScientificPlotStudio"
VERSION = version("scientific-plot-studio")
APPIMAGETOOL = "https://github.com/AppImage/appimagetool/releases/download/1.9.1/"
APPIMAGETOOL_FILE = "appimagetool-x86_64.AppImage"
APPIMAGETOOL_SHA256 = "ed4ce84f0d9caff66f50bcca6ff6f35aae54ce8135408b3fa33abfc3cb384eb0"
DISTRIBUTED = (
    "pyside6-essentials",
    "shiboken6",
    "matplotlib",
    "numpy",
    "pandas",
    "contourpy",
    "cycler",
    "fonttools",
    "kiwisolver",
    "packaging",
    "pillow",
    "pyparsing",
    "python-dateutil",
    "six",
)


def make_icon(target: Path) -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtGui import QGuiApplication

    from scientific_plot_studio.ui.branding import logo

    app = QGuiApplication.instance() or QGuiApplication([])
    if not logo(256).save(str(target)):
        raise SystemExit(f"Não foi possível gravar o ícone {target.name}")
    del app


def freeze(icon: Path, one_file: bool) -> None:
    hidden = [f"matplotlib.backends.backend_{name}" for name in ("agg", "pdf", "svg", "ps")]
    PyInstaller.__main__.run(
        [
            str(ROOT / "installer" / "entry.py"),
            f"--name={NAME}",
            "--windowed",
            "--noconfirm",
            "--clean",
            "--onefile" if one_file else "--onedir",
            f"--icon={icon}",
            f"--distpath={BUILD / 'frozen'}",
            f"--workpath={BUILD / 'work'}",
            f"--specpath={BUILD}",
            "--copy-metadata=scientific-plot-studio",
            *(f"--hidden-import={module}" for module in hidden),
            *(f"--exclude-module={module}" for module in ("tkinter", "pytest", "IPython")),
        ]
    )


def collect_licenses(target: Path) -> None:
    """The program's licence and those of Python, Qt and the packages that go inside it."""
    target.mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / "LICENSE", target)
    shutil.copy(ROOT / "docs" / "LICENCAS.md", target)
    shutil.copytree(ROOT / "installer" / "licenses", target, dirs_exist_ok=True)
    # Windows keeps it beside the interpreter, other systems inside the standard library
    for folder in (Path(sys.base_prefix), Path(sysconfig.get_path("stdlib"))):
        if (folder / "LICENSE.txt").is_file():
            shutil.copy(folder / "LICENSE.txt", target / "python-LICENSE.txt")
            break
    else:
        raise SystemExit("Licença do Python não encontrada; o pacote não pode sair sem ela.")
    for name in DISTRIBUTED:
        try:
            files = distribution(name).files or []
        except PackageNotFoundError:  # not every optional dependency is installed
            continue
        for entry in files:
            if entry.name.upper().startswith(("LICENSE", "LICENCE", "COPYING", "NOTICE")):
                source = Path(entry.locate())
                if source.is_file():
                    shutil.copy(source, target / f"{name}-{entry.name}")


def appimagetool() -> Path:
    tool = BUILD / "tools" / APPIMAGETOOL_FILE
    if not tool.exists():
        tool.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(APPIMAGETOOL + APPIMAGETOOL_FILE, tool)
    if hashlib.sha256(tool.read_bytes()).hexdigest() != APPIMAGETOOL_SHA256:
        raise SystemExit(f"{tool} não confere com o SHA-256 esperado; apague e rode de novo.")
    tool.chmod(0o755)
    return tool


def build_appimage() -> Path:
    icon = BUILD / "scientific-plot-studio.png"
    make_icon(icon)
    freeze(icon, one_file=False)
    appdir = BUILD / "AppDir"
    shutil.rmtree(appdir, ignore_errors=True)
    shutil.copytree(BUILD / "frozen" / NAME, appdir / "usr" / "bin", symlinks=True)
    collect_licenses(appdir / "usr" / "share" / "licenses")
    shutil.copy(icon, appdir / icon.name)
    (appdir / "scientific-plot-studio.desktop").write_text(
        "[Desktop Entry]\nType=Application\nName=Scientific Plot Studio\n"
        f"Exec={NAME} %f\nIcon=scientific-plot-studio\nCategories=Science;\n",
        encoding="utf-8",
    )
    run = appdir / "AppRun"
    run.write_text(
        f'#!/bin/sh\nexec "$(dirname "$(readlink -f "$0")")/usr/bin/{NAME}" "$@"\n',
        encoding="utf-8",
    )
    run.chmod(0o755)
    DIST.mkdir(exist_ok=True)
    target = DIST / f"{NAME}-{VERSION}-x86_64.AppImage"
    subprocess.run(
        [str(appimagetool()), "--appimage-extract-and-run", str(appdir), str(target)],
        check=True,
        env={**os.environ, "ARCH": "x86_64"},
    )
    return target


def build_exe() -> Path:
    icon = BUILD / "scientific-plot-studio.ico"
    make_icon(icon)
    freeze(icon, one_file=True)
    DIST.mkdir(exist_ok=True)
    target = DIST / f"{NAME}-{VERSION}-windows.exe"
    shutil.copy(BUILD / "frozen" / f"{NAME}.exe", target)
    collect_licenses(DIST / "licencas")
    return target


if __name__ == "__main__":
    BUILD.mkdir(exist_ok=True)
    result = build_exe() if sys.platform == "win32" else build_appimage()
    print(f"Pronto: {result} ({result.stat().st_size / 1e6:.0f} MB)")
