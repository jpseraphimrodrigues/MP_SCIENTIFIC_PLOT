import os
import runpy
import subprocess
import sys

import numpy as np
import pytest
from matplotlib.image import imread

from scientific_plot_studio.data import load_data
from scientific_plot_studio.models import (
    DataSource,
    ImportOptions,
    LayerSpec,
    PanelSpec,
    Project,
    TransformSpec,
)
from scientific_plot_studio.persistence import write_script
from scientific_plot_studio.rendering import export_figure


@pytest.fixture
def project(tmp_path):
    data = tmp_path / "dados.csv"
    data.write_text("hora;g\n0;0\n1;500\n2;1000\n", encoding="utf-8")
    layer = LayerSpec(id="a", kind="line", source="s", x="hora", y="g_pu", label="normalizada")
    project = Project(sources=[DataSource("s", str(data), ImportOptions(sep=";"))])
    project.transforms = [
        TransformSpec(id="t", op="normalize", source="s", columns=["g"], output="g_pu")
    ]
    project.figure.dpi = 100
    project.figure.panels = [PanelSpec(layers=[layer])]
    return project


def expected(project, path):
    tables, units, _ = load_data(project)
    export_figure(project.figure, tables, path, units=units)
    return imread(path)


def test_the_script_draws_the_same_figure_without_the_interface(project, tmp_path):
    script = tmp_path / "figura.py"
    assert write_script(project, script) == []
    probe = (
        "import runpy, sys; sys.argv = ['figura.py', 'do_script.png']\n"
        "try: runpy.run_path('figura.py', run_name='__main__')\n"
        "except SystemExit as end: assert not end.code\n"
        "assert not any(m.startswith('PySide6') for m in sys.modules)\n"
    )
    subprocess.run([sys.executable, "-c", probe], cwd=tmp_path, check=True, timeout=60)
    np.testing.assert_array_equal(
        imread(tmp_path / "do_script.png"), expected(project, tmp_path / "do_programa.png")
    )


def test_the_script_has_no_absolute_path_and_does_nothing_on_import(project, tmp_path):
    script = tmp_path / "figura.py"
    write_script(project, script)
    assert str(tmp_path) not in script.read_text(encoding="utf-8")
    before = sorted(tmp_path.iterdir())
    runpy.run_path(str(script))  # not as __main__
    assert sorted(tmp_path.iterdir()) == before


def test_data_outside_the_script_folder_is_referred_by_name_only(project, tmp_path):
    folder = tmp_path / "scripts"
    folder.mkdir()
    notes = write_script(project, folder / "figura.py")
    text = (folder / "figura.py").read_text(encoding="utf-8")
    assert "'dados.csv'" in text and ".." not in text.split("SPEC = ")[1]
    assert any("dados.csv" in note for note in notes)


def test_text_from_the_project_stays_data(project, tmp_path):
    hostile = "'''\nimport os; os.mkdir('invadido')\n'''\\"
    project.figure.title = hostile
    script = tmp_path / "figura.py"
    write_script(project, script)
    namespace = runpy.run_path(str(script))
    assert namespace["SPEC"]["figure"]["title"] == hostile
    assert not os.path.exists("invadido")


def test_the_script_never_overwrites(project, tmp_path, capsys):
    script = tmp_path / "figura.py"
    write_script(project, script)
    main = runpy.run_path(str(script))
    target = tmp_path / "saida.png"
    target.write_bytes(b"antigo")
    assert main["run"](main["SPEC"], tmp_path, [str(target)]) == 1
    assert target.read_bytes() == b"antigo"
    assert "já existe" in capsys.readouterr().err
