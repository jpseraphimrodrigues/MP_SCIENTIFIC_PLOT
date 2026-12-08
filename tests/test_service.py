"""What agents and the command line can do: create and edit project files, safely."""

import threading

import pytest

from scientific_plot_studio.persistence import load_project
from scientific_plot_studio.service import ServiceError, Workspace


@pytest.fixture
def folder(tmp_path):
    inside = tmp_path / "trabalho"
    inside.mkdir()
    rows = [
        f"2026-01-01 {h:02d}:00;{h * 10};{1 + h / 1000:.3f}".replace(".", ",") for h in range(24)
    ]
    (inside / "dia.csv").write_text("hora;potencia;tensao\n" + "\n".join(rows), encoding="utf-8")
    return inside


@pytest.fixture
def work(folder):
    return Workspace([folder])


@pytest.fixture
def project(work, folder):
    path = str(folder / "fig.splot.json")
    work.create_project(path)
    work.add_data(path, str(folder / "dia.csv"))
    return path


def layers(project):
    return load_project(project).figure.panels[0].layers


def test_columns_are_described_without_sending_the_rows(work, folder):
    found = work.inspect_csv(str(folder / "dia.csv"))
    assert found["rows"] == 24 and "sample" not in found
    names = {c["name"]: c["type"] for c in found["columns"]}
    assert names == {"hora": "data", "potencia": "número", "tensao": "número"}
    assert len(work.inspect_csv(str(folder / "dia.csv"), sample_rows=500)["sample"]) == 20


def test_time_series_secondary_axis_hatched_hours_and_export(work, project, folder):
    work.add_layer(project, "line", x="hora", y="potencia")
    work.add_layer(project, "line", x="hora", y="tensao", options={"axis": "right"})
    band = {"value": "2026-01-01 15:00", "value2": "2026-01-01 18:00", "hatch": "//", "alpha": 0.3}
    added = work.add_layer(project, "vspan", options=band)
    assert layers(project)[-1].date_values and added["layer"] == layers(project)[-1].id
    for suffix in ("png", "svg", "pdf"):
        work.export_figure(project, str(folder / f"f.{suffix}"))
        assert (folder / f"f.{suffix}").stat().st_size > 1000
    state = work.describe_project(project)
    assert [x["kind"] for x in state["figure"]["panels"][0]["layers"]] == ["line", "line", "vspan"]


def test_edit_undo_and_redo(work, project):
    layer = work.add_layer(project, "line", x="hora", y="potencia")["layer"]
    work.update_layer(project, layer, {"color": "#ff0000"})
    work.configure_panel(project, "p1", {"title": "Dia", "y_axis": {"label": "kW", "min": 0}})
    work.configure_panel(project, "p1", {"y_axis": {"max": 300}})
    axis = load_project(project).figure.panels[0].y_axis
    assert (axis.label, axis.min, axis.max) == ("kW", 0, 300)
    for _ in range(3):
        work.undo(project)
    assert layers(project)[0].color == ""
    work.redo(project)
    assert layers(project)[0].color == "#ff0000"


def test_grid_transforms_and_removal(work, project):
    work.configure_figure(project, {"rows": 2, "share_x": True})
    work.add_transform(project, "scale", "dia", "mw", {"columns": ["potencia"], "factor": 0.001})
    layer = work.add_layer(project, "bar", panel="p2", x="hora", y="mw")["layer"]
    with pytest.raises(ServiceError, match="mw"):
        work.remove_transform(project, load_project(project).transforms[0].id)
    work.remove_layer(project, layer)
    work.remove_transform(project, load_project(project).transforms[0].id)
    assert not load_project(project).transforms


@pytest.mark.parametrize(
    ("kind", "fields", "message"),
    [
        ("line", {"x": "hora", "y": "nao_existe"}, "nao_existe"),
        ("line", {"x": "hora", "y": "potencia", "options": {"corr": "red"}}, "desconhecidos"),
        ("pizza", {}, "tipo"),
        ("vline", {"options": {"value": "amanhã"}}, "data"),
    ],
)
def test_a_wrong_request_is_refused_and_nothing_is_written(work, project, kind, fields, message):
    before = open(project, encoding="utf-8").read()
    with pytest.raises(ServiceError, match=message):
        work.add_layer(project, kind, **fields)
    assert open(project, encoding="utf-8").read() == before


def test_files_outside_the_allowed_folders_are_refused(work, project, folder, tmp_path):
    secret = tmp_path / "segredo.csv"
    secret.write_text("a;b\n1;2\n", encoding="utf-8")
    (folder / "atalho.csv").symlink_to(secret)
    for path in (secret, folder / "atalho.csv", folder / ".." / "segredo.csv"):
        with pytest.raises(ServiceError, match="fora das pastas"):
            work.inspect_csv(str(path))
    with pytest.raises(ServiceError, match="fora das pastas"):
        work.export_figure(project, str(tmp_path / "f.png"))
    # a project that points outside does not become a way to read the file
    wide = Workspace([tmp_path])
    wide.add_data(project, str(secret))
    with pytest.raises(ServiceError, match="fora das pastas"):
        work.describe_project(project)


def test_nothing_is_overwritten_without_asking(work, project, folder):
    with pytest.raises(ServiceError, match="já existe"):
        work.create_project(project)
    work.export_figure(project, str(folder / "f.png"))
    with pytest.raises(ServiceError, match="já existe"):
        work.export_figure(project, str(folder / "f.png"))
    work.export_figure(project, str(folder / "f.png"), overwrite=True)
    with pytest.raises(ServiceError, match=".splot.json"):
        work.create_project(str(folder / "dia.csv"), overwrite=True)


def test_simultaneous_writes_are_all_kept(work, folder, project):
    def add(number):
        Workspace([folder]).add_layer(project, "hline", options={"value": number})

    threads = [threading.Thread(target=add, args=(n,)) for n in range(6)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(x.value for x in layers(project)) == list(range(6))


def test_undo_does_not_discard_changes_made_in_the_program(work, project):
    work.add_layer(project, "line", x="hora", y="potencia")
    text = open(project, encoding="utf-8").read()
    open(project, "w", encoding="utf-8").write(text.replace('"title": ""', '"title": "à mão"'))
    with pytest.raises(ServiceError, match="alterado fora"):
        work.undo(project)
    assert "à mão" in open(project, encoding="utf-8").read()


def test_preview_is_a_png(work, project):
    work.add_layer(project, "line", x="hora", y="potencia")
    assert work.preview(project).startswith(b"\x89PNG")
