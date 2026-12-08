"""'Calcular' in three steps: what to do, with which data, and check before and after."""

import uuid
from collections.abc import Mapping, Sequence

import pandas as pd
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from ..data import evaluate
from ..models import COLUMN_OPS, SpecError, TransformSpec, validate_transform
from .calc_catalog import GOALS, OPERATIONS, describe
from .calc_questions import Questions
from .table_model import TableModel

STEPS = ("1. O que fazer", "2. Com quais dados", "3. Conferir")
SHOWN_ROWS = 200
DATA = Qt.ItemDataRole.UserRole


class CalcDialog(QDialog):
    """`editing` with `used_by` empty changes that calculation; with users it only copies it."""

    def __init__(
        self,
        tables: Mapping[str, pd.DataFrame],
        units: Mapping[str, Mapping[str, str]],
        names: Mapping[str, str],
        parent=None,
        source: str | None = None,
        editing: TransformSpec | None = None,
        used_by: Sequence[str] = (),
    ):
        super().__init__(parent)
        self.setWindowTitle("Editar cálculo" if editing else "Calcular")
        self._tables, self._units, self._names = tables, units, dict(names)
        self._editing, self._used_by = editing, list(used_by)
        self._copy = bool(editing and used_by)
        if editing and not self._copy:
            self._names.pop(editing.id, None)  # its own name is free
        self._id = editing.id if editing and not self._copy else uuid.uuid4().hex[:8]
        self._named = editing is not None  # a name the user chose is never replaced
        self.draw_requested = False
        self.step = 0

        self.notice = QLabel(objectName="notice", wordWrap=True)
        self.notice.setTextFormat(Qt.TextFormat.PlainText)
        if self._copy:
            users = "\n".join(f"• {item}" for item in used_by)
            self.notice.setText(
                f"Este cálculo está em uso:\n{users}\n"
                "Ele não será alterado. Salve como cópia ou cancele."
            )
        self.notice.setVisible(self._copy)
        self._tabs = [QLabel(text) for text in STEPS]
        header = QHBoxLayout()
        for label in self._tabs:
            header.addWidget(label)
        header.addStretch()

        self.questions = Questions(tables, names if not editing else self._names, source)
        self.pages = QStackedWidget()
        self.pages.addWidget(self._build_goals())
        self.pages.addWidget(QScrollArea(widget=self.questions, widgetResizable=True))
        self.pages.addWidget(self._build_check())

        self.problem = QLabel(objectName="problem", wordWrap=True)
        self.back_button = QPushButton("Voltar")
        self.next_button = QPushButton("Avançar")
        self.create_button = QPushButton(
            "Salvar como cópia" if self._copy else "Salvar" if editing else "Criar"
        )
        self.draw_button = QPushButton(
            "Salvar cópia e desenhar"
            if self._copy
            else "Salvar e desenhar a faixa"
            if editing
            else "Criar e desenhar a faixa"
        )
        cancel = QPushButton("Cancelar")
        buttons = QHBoxLayout()
        buttons.addWidget(self.back_button)
        buttons.addStretch()
        for button in (cancel, self.next_button, self.create_button, self.draw_button):
            button.setAutoDefault(False)
            buttons.addWidget(button)
        self.back_button.setAutoDefault(False)
        self.back_button.clicked.connect(lambda: self.go_to(self.step - 1))
        self.next_button.clicked.connect(lambda: self.go_to(self.step + 1))
        self.create_button.clicked.connect(self.accept)
        self.draw_button.clicked.connect(self._draw)
        cancel.clicked.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addWidget(self.notice)
        layout.addLayout(header)
        layout.addWidget(self.pages, 1)
        layout.addWidget(self.problem)
        layout.addLayout(buttons)
        self.resize(780, 580)

        self.questions.changed.connect(self._update)
        if editing:
            self.choose(editing.op)
            self.questions.load(editing)
            self.name.setText(
                self._free(f"{editing.output} (cópia)") if self._copy else editing.output
            )
            self.unit.setText(editing.unit)
            self.go_to(2)
        else:
            self.choose("range")
            self.go_to(0)

    # construction

    def _build_goals(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        grid = QGridLayout()
        self.cards: dict[str, QPushButton] = {}
        for index, (key, (title, purpose, _)) in enumerate(GOALS.items()):
            card = QPushButton(f"{title}\n{purpose}", objectName="card", checkable=True)
            card.setAutoExclusive(True)
            card.setAutoDefault(False)
            card.clicked.connect(lambda _=False, k=key: self._show_goal(k))
            grid.addWidget(card, index // 2, index % 2)
            self.cards[key] = card
        self.operations = QListWidget()
        self.operations.currentItemChanged.connect(lambda item, _: self._operation_chosen(item))
        self.operations.itemDoubleClicked.connect(lambda _: self.go_to(1))
        layout.addLayout(grid)
        layout.addWidget(QLabel("Qual operação?"))
        layout.addWidget(self.operations, 1)
        return page

    def _build_check(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.summary = QLabel(wordWrap=True)
        self.summary.setTextFormat(Qt.TextFormat.PlainText)
        self.before, self.after = QTableView(), QTableView()
        sides = QHBoxLayout()
        for title, view in (("Antes", self.before), ("Depois", self.after)):
            side = QVBoxLayout()
            side.addWidget(QLabel(title))
            side.addWidget(view)
            sides.addLayout(side)
        self.notes = QLabel(objectName="hint", wordWrap=True)
        self.notes.setTextFormat(Qt.TextFormat.PlainText)
        self.name = QLineEdit()
        self.unit = QLineEdit(placeholderText="automática")
        self._fields = QFormLayout()
        self._fields.addRow("&Nome do resultado", self.name)
        self._fields.addRow("&Unidade", self.unit)
        self.name.textChanged.connect(lambda _: self._renamed())
        self.unit.textChanged.connect(lambda _: self._update())
        layout.addWidget(self.summary)
        layout.addLayout(sides, 1)
        layout.addWidget(self.notes)
        layout.addLayout(self._fields)
        return page

    def _renamed(self) -> None:
        self._named = True  # the suggestion is written with the signals blocked
        self._update()

    # navigation

    def choose(self, op: str) -> None:
        goal = next(key for key, (_, _, ops) in GOALS.items() if op in ops)
        self._show_goal(goal, op)

    def _show_goal(self, goal: str, op: str | None = None) -> None:
        self.cards[goal].setChecked(True)
        self.operations.blockSignals(True)
        self.operations.clear()
        for name in GOALS[goal][2]:
            title, explanation, _ = OPERATIONS[name]
            item = QListWidgetItem(f"{title} — {explanation}", self.operations)
            item.setData(DATA, name)
        self.operations.blockSignals(False)
        self.operations.setCurrentRow(list(GOALS[goal][2]).index(op) if op else 0)

    def _operation_chosen(self, item: QListWidgetItem | None) -> None:
        if item is not None and hasattr(self, "problem"):
            self.questions.set_op(item.data(DATA))
        elif item is not None:
            self.questions.op = item.data(DATA)

    def go_to(self, step: int) -> None:
        self.step = max(0, min(step, 2))
        if self.step == 1:
            self.questions.set_op(self.questions.op)
        self.pages.setCurrentIndex(self.step)
        for index, label in enumerate(self._tabs):
            label.setObjectName("step" if index == self.step else "hint")
            label.style().unpolish(label)
            label.style().polish(label)
        self._update()

    def _draw(self) -> None:
        self.draw_requested = True
        self.accept()

    # the result

    def _new_table(self) -> bool:
        """Only an old calculation edited in place keeps adding a column to its source."""
        return not (self._editing and not self._copy and self._editing.adds_column)

    def spec(self) -> TransformSpec:
        """Raises SpecError when an answer is missing."""
        return self.questions.spec(
            self._id, self.name.text().strip(), self.unit.text().strip(), self._new_table()
        )

    def _try(self, output: str):
        """(spec, tables, units, notes) of the current answers, or SpecError."""
        spec = self.questions.spec(self._id, output, self.unit.text().strip(), self._new_table())
        validate_transform(spec)
        tables, units, messages = evaluate([spec], self._tables, self._units)
        failed = [m for m in messages if "não aplicada: " in m]
        if failed or spec.table not in tables:
            raise SpecError(failed[0].split("não aplicada: ", 1)[1] if failed else "sem resultado")
        notes = [m.split(": ", 1)[1] for m in messages]
        return spec, tables, units, notes

    def _update(self) -> None:
        if not hasattr(self, "draw_button"):
            return
        problem, ready = "", True
        self.back_button.setVisible(self.step > 0)
        self.next_button.setVisible(self.step < 2)
        self.create_button.setVisible(self.step == 2)
        self.draw_button.setVisible(self.step == 2 and self.questions.op == "range")
        self._fields.setRowVisible(self.unit, self.questions.op in COLUMN_OPS)
        try:
            if self.step == 1:
                self._try(self._unused_column())
            elif self.step == 2:
                self._show_check()
        except (SpecError, KeyError) as error:
            problem, ready = str(error), False
        self.problem.setText(problem)
        for button in (self.next_button, self.create_button, self.draw_button):
            button.setEnabled(ready)

    def _show_check(self) -> None:
        if not self._named:
            self.name.blockSignals(True)
            self.name.setText(self._free(OPERATIONS[self.questions.op][2]))
            self.name.blockSignals(False)
        output = self.name.text().strip()
        spec, tables, _, notes = self._try(output or self._unused_column())
        before = self._before(spec)
        result = tables[spec.table]
        after = result
        if spec.op in COLUMN_OPS:  # only what took part and the new column
            context = [c for c in result.columns[:1] if c not in spec.columns]
            shown = [*context, *[c for c in spec.columns if c in result.columns]]
            if len(set(spec.column_tables())) > 1:
                shown = list(result.columns)
            after = result[list(dict.fromkeys([*shown, spec.output]))]
        self._set_table(self.before, before)
        self._set_table(self.after, after)
        sentence = describe(spec, self._names)
        text = f"{sentence[:1].upper()}{sentence[1:]}.\n"
        text += f"{len(before)} linha(s) → {len(result)} linha(s)."
        if spec.op == "range" and len(result):
            key = result.columns[0]
            values = sum(len(tables[t]) for t in spec.column_tables()) / len(result)
            text += f" Para cada {key}, {values:g} valor(es) viram um menor e um maior."
        self.summary.setText(text)
        self.notes.setText("\n".join(notes))
        if not output:
            raise SpecError("informe o nome do resultado")
        taken = output in self._names.values() and not spec.adds_column
        if taken or (self._copy and output == self._editing.output):
            raise SpecError("já existe uma fonte ou um cálculo com esse nome")

    def _before(self, spec: TransformSpec) -> pd.DataFrame:
        """The columns that take part; several sources are stacked and labelled."""
        parts = []
        for table_id, columns in spec.reads().items():
            table = self._tables[table_id]
            names = [c for c in table.columns if c in columns] or list(table.columns)
            if len(names) < len(table.columns):  # keep the first column as context
                names = list(dict.fromkeys([table.columns[0], *names]))
            parts.append((table_id, table[names]))
        if len(parts) == 1:
            return parts[0][1]
        labelled = [part.assign(fonte=self._names.get(t, t)) for t, part in parts]
        joined = pd.concat(labelled, ignore_index=True)
        return joined[["fonte", *[c for c in joined.columns if c != "fonte"]]]

    def _set_table(self, view: QTableView, table: pd.DataFrame) -> None:
        view.setModel(TableModel(table.head(SHOWN_ROWS), view))

    def _free(self, name: str) -> str:
        """A name that no source, calculation or column already has."""
        taken = set(self._names.values())
        taken.update(c for table in self._tables.values() for c in table.columns)
        if self._editing and not self._copy:
            taken.discard(self._editing.output)
        free, count = name, 1
        while free in taken:
            count += 1
            free = f"{name} {count}"
        return free

    def _unused_column(self) -> str:
        return self._free("resultado")
