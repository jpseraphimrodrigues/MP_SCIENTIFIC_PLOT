import json

import pytest

from scientific_plot_studio.commands import History
from scientific_plot_studio.models import (
    DataSource,
    FigureSpec,
    FilterSpec,
    LayerSpec,
    PanelSpec,
    Project,
    SpecError,
)
from scientific_plot_studio.persistence import (
    apply_template,
    load_project,
    load_template,
    make_template,
    save_project,
    save_template,
    template_transforms,
)


def test_history_undo_redo_and_new_edit_drops_redo():
    history = History("a")
    history.push("b")
    history.push("b")  # no change, no new step
    history.push("c")
    assert (history.undo(), history.undo(), history.undo()) == ("b", "a", None)
    assert history.redo() == "b"
    history.push("d")
    assert (history.redo(), history.current) == (None, "d")


@pytest.fixture
def project():
    layer = LayerSpec(
        id="l",
        kind="area",
        source="s1",
        x="hora",
        y="vmax",
        y2="vmin",
        hatch="//",
        filters=[FilterSpec(column="agente", op="==", value="1")],
    )
    reference = LayerSpec(id="r", kind="hline", value=1.05)
    return Project(
        sources=[DataSource(id="s1", path="/segredo/medidas.csv", units={"vmax": "pu"})],
        figure=FigureSpec(title="T", panels=[PanelSpec(layers=[layer, reference])]),
    )


def test_p04_template_keeps_style_and_carries_no_data_or_paths(project, tmp_path):
    target = tmp_path / "m.splot-template.json"
    save_template(make_template(project), target)
    assert "segredo" not in target.read_text(encoding="utf-8")
    template = load_template(target)
    (alias,) = template.aliases
    assert alias.columns == ["agente", "hora", "vmax", "vmin"]
    assert alias.units == {"vmax": "pu"}

    mapping = {"hora": "t", "vmax": "max", "vmin": "min", "agente": "id"}
    figure = apply_template(template, {alias.alias: "novo"}, {alias.alias: mapping})
    layer = figure.panels[0].layers[0]
    assert (layer.source, layer.x, layer.y, layer.y2) == ("novo", "t", "max", "min")
    assert (layer.hatch, layer.filters[0].column) == ("//", "id")
    assert figure.title == "T" and figure.panels[0].layers[1].value == 1.05


def test_template_requires_every_column_mapped(project):
    template = make_template(project)
    alias = template.aliases[0].alias
    with pytest.raises(SpecError, match="agente"):
        apply_template(template, {alias: "novo"}, {alias: {"hora": "t", "vmax": "a", "vmin": "b"}})


def test_malformed_template_is_rejected(tmp_path):
    target = tmp_path / "bad.splot-template.json"
    target.write_text('{"schema_version": 3, "aliases": [], "run": "x"}', encoding="utf-8")
    with pytest.raises(SpecError):
        load_template(target)


def test_saving_over_a_version_1_project_keeps_a_backup(tmp_path):
    target = tmp_path / "p.splot.json"
    original = json.dumps({"schema_version": 1, "sources": [], "figure": {"title": "v1"}})
    target.write_text(original, encoding="utf-8")
    save_project(load_project(target), target)
    assert (tmp_path / "p.splot.json.v1.bak").read_text(encoding="utf-8") == original
    assert json.loads(target.read_text(encoding="utf-8"))["schema_version"] == 6


def test_templates_from_an_older_version_still_load(tmp_path):
    target = tmp_path / "antigo.splot-template.json"
    figure = '{"title": "antigo"}'
    target.write_text(
        '{"schema_version": 3, "aliases": [], "figure": ' + figure + "}", encoding="utf-8"
    )
    assert load_template(target).figure.title == "antigo"


def transformed_project(op="normalize", source="s", layer_source="s", **fields):
    from scientific_plot_studio.models import DataSource, LayerSpec, TransformSpec

    project = Project(sources=[DataSource(id="s", path="a.csv", units={"g": "W/m²"})])
    project.transforms = [
        TransformSpec(id="t", op=op, source=source, columns=["g"], output="g_pu", **fields)
    ]
    project.figure.panels[0].layers = [
        LayerSpec(id="a", kind="line", source=layer_source, x="hora", y="g_pu")
    ]
    return project


def test_a_template_carries_column_transforms_and_maps_their_inputs(tmp_path):
    target = tmp_path / "t.splot-template.json"
    save_template(make_template(transformed_project()), target)
    template = load_template(target)
    assert template.aliases[0].columns == ["g", "hora"]  # the derived column is not asked for
    chosen = {"fonte1": "novo"}, {"fonte1": {"g": "irradiancia", "hora": "h"}}
    figure = apply_template(template, *chosen)
    transforms = template_transforms(template, *chosen)
    assert (transforms[0].source, transforms[0].columns) == ("novo", ["irradiancia"])
    layer = figure.panels[0].layers[0]
    assert (layer.source, layer.x, layer.y) == ("novo", "h", "g_pu")


def test_a_template_refuses_derived_tables():
    project = transformed_project(op="filter", layer_source="t")
    project.transforms[0].filters = [FilterSpec("g", ">", "0")]
    with pytest.raises(SpecError, match="tabela derivada"):
        make_template(project)
