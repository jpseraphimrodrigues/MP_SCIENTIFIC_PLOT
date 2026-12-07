import json
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from PIL import Image

from scientific_plot_studio.data import load_tables, read_table, sniff
from scientific_plot_studio.models import (
    DataSource,
    FigureSpec,
    LayerSpec,
    PanelSpec,
    Project,
    SpecError,
)
from scientific_plot_studio.persistence import load_project, save_project
from scientific_plot_studio.rendering import export_figure, render

FIXTURE = Path(__file__).parent / "fixtures" / "r01_sintetico.csv"


@pytest.fixture
def project(tmp_path):
    """R01 without reference lines (stage 2): six marked lines from a decimal-comma CSV."""
    csv = tmp_path / "r01.csv"
    shutil.copy(FIXTURE, csv)
    options, _ = sniff(csv)
    source = DataSource(id="s1", path=str(csv), options=options)
    source.sha256 = read_table(csv, options).sha256
    layers = [
        LayerSpec(id=f"l{i}", kind="line", source="s1", x="hora", y=f"PV{i}", marker="o")
        for i in range(1, 7)
    ]
    panel = PanelSpec(layers=layers, legend_columns=2)
    return Project(sources=[source], figure=FigureSpec(width_in=8, height_in=4, panels=[panel]))


def test_r01_six_lines_match_the_csv(project):
    tables, messages = load_tables(project)
    figure, diagnostics = render(project.figure, tables)
    lines = figure.axes[0].lines
    assert (len(lines), messages, diagnostics) == (6, [], [])
    first = FIXTURE.read_text(encoding="utf-8-sig").splitlines()[1].split(";")
    assert [line.get_ydata()[0] for line in lines] == [
        float(v.replace(",", ".")) for v in first[1:]
    ]


def test_p01_save_and_reopen(project, tmp_path):
    target = tmp_path / "fig.splot.json"
    save_project(project, target)
    assert json.loads(target.read_text(encoding="utf-8"))["sources"][0]["path"] == "r01.csv"
    assert load_project(target) == project


def test_p02_missing_or_changed_source_is_reported_not_fatal(project, tmp_path):
    csv = Path(project.sources[0].path)
    csv.write_bytes(csv.read_bytes() + b"24;1;1;1;1;1;1\n")
    assert any("mudou" in m for m in load_tables(project)[1])
    csv.unlink()
    tables, messages = load_tables(project)
    assert tables == {} and any("não" in m for m in messages)


@pytest.mark.parametrize(
    "content",
    [
        '{"schema_version": 99}',
        '{"schema_version": 1, "figure": {"width_in": NaN}}',
        '{"schema_version": 1, "figure": {"panels": [{"layers": [{"kind": "__import__"}]}]}}',
        "[" * 100_000,
        "not json",
    ],
)
def test_p03_s01_bad_projects_are_rejected(tmp_path, content):
    target = tmp_path / "bad.splot.json"
    target.write_text(content, encoding="utf-8")
    with pytest.raises(SpecError):
        load_project(target)
    assert target.read_text(encoding="utf-8") == content


def test_failed_save_keeps_the_previous_file(project, tmp_path):
    target = tmp_path / "fig.splot.json"
    target.write_text("antigo", encoding="utf-8")
    project.figure.dpi = -1
    with pytest.raises(SpecError):
        save_project(project, target)
    assert target.read_text(encoding="utf-8") == "antigo"


@pytest.mark.parametrize("suffix", ["png", "svg", "pdf"])
def test_e01_export_formats(project, tmp_path, suffix):
    target = tmp_path / f"fig.{suffix}"
    export_figure(project.figure, load_tables(project)[0], target)
    if suffix == "png":
        with Image.open(target) as image:
            assert image.size == (2400, 1200)
            assert image.info["dpi"] == pytest.approx((300, 300), abs=0.1)
    elif suffix == "svg":
        root = ET.parse(target).getroot()
        assert root.get("width") == "576pt"
        assert not list(root.iter("{http://www.w3.org/2000/svg}image"))
    else:
        assert target.read_bytes().startswith(b"%PDF")


def test_s02_export_never_overwrites_silently(project, tmp_path):
    target = tmp_path / "fig.png"
    target.write_bytes(b"x")
    with pytest.raises(FileExistsError):
        export_figure(project.figure, {}, target)
    assert target.read_bytes() == b"x"


def test_export_rejects_other_extensions(project, tmp_path):
    with pytest.raises(ValueError):
        export_figure(project.figure, {}, tmp_path / "dados.csv", overwrite=True)
