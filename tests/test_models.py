import pytest

from scientific_plot_studio.models import (
    FigureSpec,
    FilterSpec,
    LayerSpec,
    PanelSpec,
    Project,
    SpecError,
    from_dict,
    to_dict,
)


def make_layer(**changes):
    return LayerSpec(**{"id": "a", "kind": "line", "source": "s1", "x": "h", "y": "v", **changes})


def project_with(layer):
    return Project(figure=FigureSpec(panels=[PanelSpec(layers=[layer])]))


def test_round_trip_keeps_the_model():
    project = project_with(make_layer(label="PV1"))
    assert from_dict(to_dict(project)) == project


@pytest.mark.parametrize(
    "layer",
    [
        make_layer(kind="__import__('os')"),
        make_layer(alpha=2.0),
        make_layer(color="not-a-color"),
        make_layer(linewidth=float("nan")),
        make_layer(marker="?"),
    ],
)
def test_invalid_layer_is_rejected(layer):
    with pytest.raises(SpecError):
        project_with(layer).validate()


def test_unknown_field_is_an_error_instead_of_ignored():
    data = to_dict(project_with(make_layer()))
    data["figure"]["panels"][0]["layers"][0]["gradient"] = "x"
    with pytest.raises(SpecError, match="gradient"):
        from_dict(data)


def test_wrong_type_is_rejected():
    data = to_dict(project_with(make_layer()))
    data["figure"]["width_in"] = "7"
    with pytest.raises(SpecError, match="width_in"):
        from_dict(data)


def test_huge_raster_is_rejected():
    with pytest.raises(SpecError):
        Project(figure=FigureSpec(width_in=90, height_in=90, dpi=1200)).validate()


def test_duplicate_layer_ids_are_rejected():
    project = Project(figure=FigureSpec(panels=[PanelSpec(layers=[make_layer(), make_layer()])]))
    with pytest.raises(SpecError):
        project.validate()


@pytest.mark.parametrize(
    "changes",
    [
        {"kind": "hline"},  # reference without value
        {"kind": "hspan", "value": 2.0, "value2": 1.0},
        {"kind": "line", "x": ""},
        {"hatch": "abc"},
        {"axis": "top"},
        {"filters": [FilterSpec(column="h", op="eval", value="1")]},
        {"condition": "maybe"},
    ],
)
def test_stage_2_invalid_layers(changes):
    with pytest.raises(SpecError):
        project_with(make_layer(**changes)).validate()


def test_reference_needs_no_source():
    layer = LayerSpec(id="r", kind="hline", value=1.05)
    project_with(layer).validate()
    assert from_dict(to_dict(project_with(layer))) == project_with(layer)


def test_version_1_projects_are_migrated():
    data = {"schema_version": 1, "sources": [], "figure": {"title": "antigo"}}
    project = from_dict(data)
    assert (project.schema_version, project.figure.title) == (2, "antigo")
