"""What else has to understand calculations: removal, units, templates and the agent service."""

import pytest
from ui_helpers import add_csv, add_lines, drawn_lines

from scientific_plot_studio.models import SpecError, TransformSpec
from scientific_plot_studio.persistence import load_template, make_template
from scientific_plot_studio.service import Workspace


def csv(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


@pytest.fixture
def two(window, tmp_path):
    add_csv(window, csv(tmp_path, "a.csv", "hora;p\n0;10\n1;20\n"))
    add_csv(window, csv(tmp_path, "b.csv", "hora;q\n0;1\n1;2\n"))
    return window


def ids(window):
    return [source.id for source in window.project.sources]


def difference(window):
    a, b = ids(window)
    return TransformSpec(id="t", op="difference", source=a, columns=["p", "q"], sources=[a, b],
                         keys={a: "hora", b: "hora"}, output="saldo", new_table=True)  # fmt: skip


def test_a_second_source_cannot_be_removed_while_read(two):
    two.add_transform(difference(two))
    assert two.source_combo.currentText() == "saldo"
    assert not two.remove_source(ids(two)[1])


def test_a_calculation_read_by_another_cannot_be_removed(two):
    two.add_transform(difference(two))
    two.add_transform(TransformSpec(id="u", op="scale", source="t", columns=["saldo"],
                                    output="dobro", factor=2.0, new_table=True))  # fmt: skip
    assert not two.remove_transform("t")
    assert two.remove_transform("u") and two.remove_transform("t")


def test_the_unit_of_the_result_can_be_declared(two):
    two.add_transform(difference(two))
    two.set_unit("t", "saldo", "kW")
    assert two.project.transforms[0].unit == "kW" and two._units()["t"]["saldo"] == "kW"


def test_a_template_carries_a_calculation_of_one_source(window, tmp_path):
    add_csv(window, csv(tmp_path, "a.csv", "hora;g\n0;0\n1;500\n2;1000\n"))
    source = window.project.sources[0].id
    window.add_transform(TransformSpec(id="t", op="normalize", source=source, columns=["g"],
                                       output="g_pu", new_table=True))  # fmt: skip
    add_lines(window, "g_pu")
    assert window.save_template_to(tmp_path / "t.json")
    window.new_project()
    add_csv(window, csv(tmp_path, "outro.csv", "t;irr\n0;1\n1;2\n2;4\n"))
    template = load_template(tmp_path / "t.json")
    other = window.project.sources[0].id
    window.apply_template(template, {"fonte1": other}, {"fonte1": {"hora": "t", "g": "irr"}})
    window.refresh()
    assert list(drawn_lines(window)[0].get_ydata()) == [0.25, 0.5, 1]


def test_a_template_refuses_a_calculation_of_several_sources(two):
    two.add_transform(difference(two))
    add_lines(two, "saldo")
    with pytest.raises(SpecError):
        make_template(two.project)


def test_the_service_says_where_the_result_is(tmp_path):
    csv(tmp_path, "a.csv", "hora;p;q\n0;3;1\n")
    work = Workspace([tmp_path])
    project = str(tmp_path / "f.splot.json")
    work.create_project(project)
    source = work.add_data(project, str(tmp_path / "a.csv"))["source"]
    made = work.add_transform(project, "difference", source, "r",
                              {"columns": ["p", "q"], "new_table": True})  # fmt: skip
    assert made["table"] == made["transform"]
    work.add_layer(project, "line", source=made["table"], x="hora", y="r")
