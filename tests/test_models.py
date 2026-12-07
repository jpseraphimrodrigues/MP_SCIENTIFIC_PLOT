import pytest

from scientific_plot_studio.models import (
    AxisSpec,
    FigureSpec,
    FilterSpec,
    LayerSpec,
    PanelSpec,
    Project,
    SpecError,
    StatSpec,
    from_dict,
    set_grid,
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
    assert (project.schema_version, project.figure.title) == (3, "antigo")


def test_stage_3_grid_must_match_panels():
    with pytest.raises(SpecError):
        Project(figure=FigureSpec(rows=2, cols=1)).validate()


def test_set_grid_keeps_filled_panels_and_refuses_to_drop_them():
    figure = FigureSpec()
    figure.panels[0].layers.append(make_layer())
    set_grid(figure, 2, 3)
    assert len(figure.panels) == 6 and len({p.id for p in figure.panels}) == 6
    figure.panels[4].layers.append(make_layer(id="b"))
    set_grid(figure, 1, 2)  # the two filled panels move together, empty ones go
    assert [layer.id for panel in figure.panels for layer in panel.layers] == ["a", "b"]
    with pytest.raises(SpecError, match="painéis com camadas"):
        set_grid(figure, 1, 1)
    assert len(figure.panels) == 2


@pytest.mark.parametrize(
    "figure",
    [
        FigureSpec(row_heights=[1.0, 2.0]),
        FigureSpec(col_widths=[0.0]),
        FigureSpec(global_legend="middle"),
        FigureSpec(font_size=500),
        FigureSpec(panels=[PanelSpec(y_axis=AxisSpec(scale="cubic"))]),
        FigureSpec(panels=[PanelSpec(y_axis=AxisSpec(scale="log", min=0.0))]),
        FigureSpec(panels=[PanelSpec(y_axis=AxisSpec(tick_step=0.0))]),
        FigureSpec(panels=[PanelSpec(legend_anchor=[1.0])]),
    ],
)
def test_stage_3_invalid_figures(figure):
    with pytest.raises(SpecError):
        Project(figure=figure).validate()


def test_statistics_need_a_source_and_a_known_operation():
    stat = StatSpec(op="mean", column="v")
    text = LayerSpec(id="t", kind="text", value=0.0, value2=1.0, stats=[stat])
    with pytest.raises(SpecError):
        project_with(text).validate()
    text.source = "s1"
    project_with(text).validate()
    stat.op = "exec"
    with pytest.raises(SpecError):
        project_with(text).validate()


def test_version_2_projects_are_migrated():
    assert from_dict({"schema_version": 2}).schema_version == 3
