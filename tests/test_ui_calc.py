"""The "Calcular" dialog: three steps, plain questions, before and after."""

import pandas as pd
import pytest
from PySide6.QtCore import Qt
from ui_helpers import add_csv

from scientific_plot_studio.data import evaluate
from scientific_plot_studio.models import COLUMN_OPS, TABLE_OPS, FilterSpec, TransformSpec
from scientific_plot_studio.ui.calc_catalog import GOALS, describe
from scientific_plot_studio.ui.calc_dialog import CalcDialog

TABLES = {
    "a": pd.DataFrame({"hora": [0, 0, 1, 1], "barra": ["x", "y", "x", "y"],
                       "p": [1.0, 2.0, 3.0, 4.0], "q": [4.0, 3.0, 2.0, 1.0]}),
    "b": pd.DataFrame({"hora": [0, 1], "r": [10.0, 20.0]}),
    "c": pd.DataFrame({"hora": [0, 1], "p": [5.0, 7.0]}),
}  # fmt: skip
NAMES = {"a": "tensoes.csv", "b": "rede.csv", "c": "geracao.csv"}


def make(qtbot, source="c", **options):
    dialog = CalcDialog(TABLES, {}, NAMES, source=source, **options)
    qtbot.addWidget(dialog)
    return dialog


def select(box, value):
    index = box.findData(value)
    assert index >= 0, value
    box.setCurrentIndex(index)


def fill(dialog, op):
    """Answers the questions of one operation the way a person would."""
    dialog.choose(op)
    dialog.go_to(1)
    if op in ("sum", "product", "row_min", "row_max", "row_mean"):
        select(dialog.questions.source, "a")
        dialog.questions.check("p", "a")
        dialog.questions.check("q", "a")
    elif op == "range":
        dialog.questions.check("p", "a")
        dialog.questions.check("q", "a")
        select(dialog.questions.each["a"], "hora")
    elif op in ("difference", "ratio"):
        dialog.questions.first.set("a", "q")
        dialog.questions.second.set("a", "p")
    elif op in ("scale", "normalize", "cumsum", "derivative", "integral"):
        select(dialog.questions.source, "c")
        select(dialog.questions.column, "p")
        select(dialog.questions.x, "hora")
    elif op in ("group", "resample", "unpivot"):
        select(dialog.questions.source, "a")
        dialog.questions.check("p")
        select(dialog.questions.by, "hora")
        select(dialog.questions.x, "hora")
        select(dialog.questions.key, "hora")
    elif op == "filter":
        select(dialog.questions.source, "a")
        select(dialog.questions.filter_column, "barra")
        dialog.questions.filter_value.setText("x")
    elif op == "join":
        select(dialog.questions.source, "b")
        select(dialog.questions.other, "c")
        select(dialog.questions.key, "hora")
        select(dialog.questions.other_key, "hora")
    elif op == "pivot":
        select(dialog.questions.source, "a")
        select(dialog.questions.column, "p")
        select(dialog.questions.key, "hora")
        select(dialog.questions.by, "barra")


def test_every_operation_has_a_place_in_the_cards():
    listed = [op for _, _, ops in GOALS.values() for op in ops]
    assert sorted(listed) == sorted(COLUMN_OPS + TABLE_OPS) and len(listed) == 19


@pytest.mark.parametrize("op", COLUMN_OPS + TABLE_OPS)
def test_every_operation_can_be_built_in_three_steps(qtbot, op):
    dialog = make(qtbot)
    fill(dialog, op)
    assert dialog.next_button.isEnabled(), dialog.problem.text()
    dialog.next_button.click()
    assert dialog.create_button.isEnabled(), dialog.problem.text()
    spec = dialog.spec()
    assert spec.op == op and spec.output and not spec.adds_column
    tables, _, _ = evaluate([spec], TABLES, {})
    assert spec.id in tables
    assert dialog.after.model().rowCount() > 0 and describe(spec, NAMES)


def test_the_step_does_not_advance_until_it_is_complete_and_says_why(qtbot):
    dialog = make(qtbot)
    dialog.choose("sum")
    dialog.go_to(1)
    assert not dialog.next_button.isEnabled() and "coluna" in dialog.problem.text()


def test_going_back_keeps_the_answers(qtbot):
    dialog = make(qtbot)
    fill(dialog, "scale")
    dialog.questions.factor.setText("3")
    dialog.next_button.click()
    dialog.back_button.click()
    dialog.back_button.click()
    dialog.next_button.click()
    assert dialog.questions.factor.text() == "3" and dialog.questions.column.currentData() == "p"


def test_subtraction_follows_the_order_chosen(qtbot):
    dialog = make(qtbot)
    fill(dialog, "difference")
    assert dialog.spec().columns == ["q", "p"]


def test_columns_of_two_files_ask_what_matches_the_rows(qtbot):
    dialog = make(qtbot)
    dialog.choose("difference")
    dialog.go_to(1)
    dialog.questions.first.set("b", "r")
    dialog.questions.second.set("c", "p")
    assert set(dialog.questions.each) == {"b", "c"}
    assert [dialog.questions.each[t].currentData() for t in ("b", "c")] == ["hora", "hora"]
    spec = dialog.spec()
    assert (spec.sources, spec.keys) == (["b", "c"], {"b": "hora", "c": "hora"})
    dialog.next_button.click()
    assert list(evaluate([dialog.spec()], TABLES, {})[0][spec.id].iloc[:, -1]) == [5.0, 13.0]


def test_a_range_over_two_files(qtbot):
    dialog = make(qtbot)
    dialog.choose("range")
    dialog.go_to(1)
    dialog.questions.check("p", "a")
    dialog.questions.check("p", "c")
    spec = dialog.spec()
    assert spec.sources == ["a", "c"] and spec.keys == {"a": "hora", "c": "hora"}
    dialog.next_button.click()
    assert dialog.draw_button.isVisibleTo(dialog)


def test_the_check_step_shows_before_after_and_the_warnings(qtbot):
    dialog = make(qtbot)
    fill(dialog, "range")
    dialog.next_button.click()
    assert dialog.before.model().rowCount() == 4 and dialog.after.model().rowCount() == 2
    assert "4 linha(s)" in dialog.summary.text() and "hora" in dialog.summary.text()
    assert dialog.name.text() == "Envelope" and dialog.summary.text().startswith("Menor e")
    dialog.name.setText("tensoes.csv")
    assert not dialog.create_button.isEnabled() and "esse nome" in dialog.problem.text()


def test_only_the_range_offers_to_draw(qtbot):
    dialog = make(qtbot)
    fill(dialog, "scale")
    dialog.next_button.click()
    assert not dialog.draw_button.isVisibleTo(dialog)


def stored(**fields):
    base = dict(id="old", op="scale", source="c", columns=["p"], output="dobro", factor=2.0,
                new_table=True)  # fmt: skip
    return TransformSpec(**{**base, **fields})


def test_editing_opens_at_the_check_filled_in(qtbot):
    dialog = make(qtbot, editing=stored())
    assert dialog.step == 2 and dialog.name.text() == "dobro"
    assert dialog.create_button.text() == "Salvar" and not dialog.notice.isVisibleTo(dialog)
    assert dialog.spec() == stored()


@pytest.mark.parametrize(
    "spec",
    [
        TransformSpec(id="old", op="range", source="a", columns=["p", "q"], by="hora",
                      output="faixa"),
        TransformSpec(id="old", op="difference", source="b", columns=["r", "p"],
                      sources=["b", "c"], keys={"b": "hora", "c": "hora"}, output="saldo",
                      new_table=True),
        TransformSpec(id="old", op="filter", source="a", output="só x",
                      filters=[FilterSpec("barra", "==", "x"), FilterSpec("p", ">", "1")]),
        TransformSpec(id="old", op="sum", source="a", columns=["p", "q"], output="legado"),
        TransformSpec(id="old", op="integral", source="c", columns=["p"], x="hora",
                      method="left", time_unit="min", output="e", new_table=True),
    ],
)  # fmt: skip
def test_editing_without_touching_changes_nothing(qtbot, spec):
    assert make(qtbot, editing=spec).spec() == spec


def test_a_calculation_in_use_can_only_be_copied(qtbot):
    dialog = make(qtbot, editing=stored(), used_by=["painel 1: dobro"])
    assert dialog.notice.isVisibleTo(dialog) and "painel 1: dobro" in dialog.notice.text()
    assert dialog.create_button.text() == "Salvar como cópia"
    assert dialog.draw_button.text() == "Salvar cópia e desenhar"
    assert dialog.name.text() != "dobro"
    copy = dialog.spec()
    assert copy.id != "old" and copy.new_table
    dialog.name.setText("dobro")
    assert not dialog.create_button.isEnabled()


@pytest.mark.parametrize("op", ["sum", "group", "scale", "difference"])
def test_a_calculation_whose_column_disappeared_still_opens_to_be_fixed(qtbot, op):
    columns = {"sum": ["p", "sumiu"], "group": ["sumiu"], "scale": ["sumiu"],
               "difference": ["p", "sumiu"]}[op]  # fmt: skip
    broken = TransformSpec(id="old", op=op, source="a", columns=columns, by="hora", output="x",
                           new_table=op != "group")  # fmt: skip
    dialog = make(qtbot, editing=broken)
    assert not dialog.create_button.isEnabled() and dialog.problem.text()


def test_the_dialog_fits_a_small_screen(qtbot):
    dialog = make(qtbot)
    fill(dialog, "range")
    smallest = dialog.minimumSizeHint()
    assert smallest.width() <= 1000 and smallest.height() <= 640, smallest


# in the window


@pytest.fixture
def loaded(window, tmp_path):
    path = tmp_path / "tensoes.csv"
    path.write_text("hora;barra;low;high\n0;a;0.97;1.0\n0;b;0.95;1.02\n1;a;0.98;1.01\n"
                    "1;b;0.96;1.05\n", encoding="utf-8")  # fmt: skip
    add_csv(window, path)
    return window


def envelope(window):
    source = window.project.sources[0].id
    return TransformSpec(id="env", op="range", source=source, columns=["low", "high"], by="hora",
                         output="Envelope")  # fmt: skip


def snapshot(window):
    window.refresh()
    ax = window.preview.figure.axes[0]
    return [line.get_xydata().tolist() for line in ax.lines] + [
        path.vertices.tolist() for item in ax.collections for path in item.get_paths()
    ]


def test_the_data_panel_offers_to_calculate_and_lists_what_was_done(loaded):
    assert loaded.columns.minimumHeight() >= 100  # the new rows must not squeeze the columns
    assert loaded.calc_button.isVisibleTo(loaded.data_panel)
    assert not loaded.calc_list.isVisibleTo(loaded.data_panel)
    assert "Calcular" in loaded.menu_actions
    assert loaded.menu_actions["Calcular"].shortcut().toString() == "Ctrl+T"
    loaded.save_calc(envelope(loaded))
    assert loaded.calc_list.isVisibleTo(loaded.data_panel) and loaded.calc_list.count() == 1
    text = loaded.calc_list.item(0).text()
    assert text.startswith("Envelope") and "para cada hora" in text
    assert loaded.source_combo.currentText() == "Envelope"
    assert not loaded.panel.layers


def test_creating_and_drawing_the_band(loaded):
    loaded.save_calc(envelope(loaded), draw=True)
    layer = loaded.panel.layers[0]
    assert (layer.kind, layer.source, layer.x) == ("area", "env", "hora")
    assert (layer.y, layer.y2, layer.label) == ("maior", "menor", "Envelope")
    loaded.refresh()
    assert loaded.preview.figure.axes[0].collections
    assert loaded.panel.x_axis.label == "hora"
    loaded.undo()
    assert not loaded.panel.layers and not loaded.project.transforms


def test_an_unused_calculation_is_changed_in_place(loaded):
    loaded.save_calc(envelope(loaded))
    source = loaded.project.sources[0].id
    loaded.save_calc(TransformSpec(id="other", op="cumsum", source=source, columns=["low"],
                                   output="x", new_table=True))  # fmt: skip
    changed = envelope(loaded)
    changed.output, changed.columns = "Faixa", ["high"]
    loaded.save_calc(changed)
    assert [t.id for t in loaded.project.transforms] == ["env", "other"]
    assert loaded.source_combo.currentText() == "Faixa"
    assert list(loaded.tables["env"]["menor"]) == [1.0, 1.01]


def test_editing_a_used_calculation_leaves_it_and_the_figure_alone(loaded, monkeypatch):
    loaded.save_calc(envelope(loaded), draw=True)
    before, original = snapshot(loaded), envelope(loaded)
    seen = {}

    def answer(dialog):
        seen["notice"] = dialog.notice.text()
        dialog.questions.tree.topLevelItem(0).child(3).setCheckState(0, Qt.CheckState.Unchecked)
        dialog.create_button.click()
        return dialog.result()

    monkeypatch.setattr(CalcDialog, "exec", answer)
    loaded.edit_calc("env")
    assert "painel 1" in seen["notice"]
    first, copy = loaded.project.transforms
    assert first == original and copy.id != "env" and copy.columns == ["low"]
    assert snapshot(loaded) == before


def test_editing_an_old_column_calculation_does_not_see_itself(loaded, monkeypatch):
    source = loaded.project.sources[0].id
    loaded.add_transform(TransformSpec(id="old", op="difference", source=source,
                                       columns=["high", "low"], output="folga"))  # fmt: skip
    monkeypatch.setattr(CalcDialog, "exec", lambda d: (d.create_button.click(), d.result())[1])
    loaded.edit_calc("old")
    assert [t.output for t in loaded.project.transforms] == ["folga"]
    assert loaded.project.transforms[0].adds_column and "folga" in loaded.tables[source]


def test_calculations_are_edited_and_removed_from_the_list(loaded, qtbot, monkeypatch):
    loaded.save_calc(envelope(loaded))
    opened = []
    monkeypatch.setattr(loaded, "edit_calc", opened.append)
    loaded.calc_list.setCurrentRow(0)
    qtbot.keyClick(loaded.calc_list, Qt.Key.Key_Return)
    loaded.calc_edit_button.click()
    assert opened == ["env", "env"]
    loaded.calc_remove_button.click()
    assert not loaded.project.transforms and loaded.calc_list.count() == 0
