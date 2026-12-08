# Calcular passo a passo — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** replace the transformation dialog with a three-step "Calcular" flow that creates a new data source, can read several CSVs, draws the min–max band and edits calculations.

**Architecture:** the model gains three fields and one operation; `data/transforms.py` stays the only engine. A new Qt dialog builds a `TransformSpec`; the window lists, edits (unused only) and copies calculations.

**Tech Stack:** Python 3.12, pandas, PySide6, pytest-qt. No new dependencies.

**Spec:** `docs/superpowers/specs/2026-12-08-calcular-passo-a-passo-design.md`

## Global Constraints
- Never write the CSV; no `eval`/expressions; rows of different sources are matched by key only, never by position.
- Missing values stay missing; nothing is sorted or aggregated unless the operation says so.
- Calculations of old projects (column added to the source) keep working.
- `SCHEMA_VERSION = 6`. UI texts in Portuguese, code in English. Fits 1280×720.
- A calculation in use is never altered: only copy or cancel.

## Review Focus
1. Same column name in two CSVs (`p` and `p`): both kept, second shown as `p (2)`, result uses the right one.
2. Key repeated or of different types between sources: refused with a message that says what to do.
3. Templates / "Remapear colunas" over a single-source column calculation: still carries it.
4. Result name equal to an existing column or key (`menor`, `hora`): refused, not overwritten.
5. Project saved by the previous version (column calculations, schema 5): opens with the same values.

---

### Task 1: model and engine

**Files:** `models/spec.py`, `models/__init__.py`, `data/transforms.py`; new `tests/test_calc_engine.py`; update schema asserts (`test_models.py`, `test_zoom.py`, `test_history_template.py`).

**Produces:**
- `TransformSpec.new_table: bool = False`, `sources: list[str]` (parallel to `columns`; empty = all from `source`), `keys: dict[str, str]` (table id → column matching rows).
- `TransformSpec.adds_column -> bool`, `.table -> str` (`source` if adds_column else `id`), `.reads() -> dict[str, list[str]]`.
- `ROW_OPS` (sum, difference, product, ratio, row_min, row_max, row_mean); `"range"` in `TABLE_OPS`.
- `evaluate()` unchanged signature. Range result columns: `[key, "menor", "maior"]`.

- [ ] Failing tests: new-table column op (original table untouched, `tables[id]` has all columns + result); legacy unchanged; two sources matched by key out of order, unmatched keys empty with note "chave(s) não existem em todas as fontes", order of appearance; same name → `p (2)`; repeated key / different key types / incompatible units refused; range over long data (6 rows per hour → min/max), over wide columns, over two sources with repeated keys, all-missing group stays NaN; range equals group-max + group-min + join; chain over a new table; validation (sources length, key missing, multi-source on `scale`).
- [ ] Implement; run `uv run pytest tests/test_calc_engine.py tests/test_transforms.py`; commit.

### Task 2: everything that reads calculations

**Files:** `ui/source_actions.py`, `ui/transform_actions.py`, `persistence/template.py`, `service.py`; tests in `tests/test_calc_consumers.py`.

**Consumes:** `adds_column`, `table`, `reads()`.

- [ ] Failing tests: a source read only through `sources`/`keys` cannot be removed; removing a calculation lists calculations that read it; `make_template` on a layer over a single-source new-table op produces a column transform that applies to another CSV; multi-source refused; `set_unit` on the result column edits the calculation; service `add_transform` returns `spec.table`.
- [ ] Implement (template: map a single-source column table back to base source + column transform with `new_table=False`); run; commit.

### Task 3: the three-step dialog

**Files:** new `ui/calc_catalog.py`, `ui/calc_dialog.py`; delete `ui/transform_dialog.py` and its test; new `tests/test_ui_calc.py`.

**Produces:**
- `calc_catalog.GOALS: dict[str, tuple[str, str, tuple[str, ...]]]`, `OPERATIONS: dict[str, tuple[str, str]]` (title, sentence), `describe(spec, names) -> str`.
- `CalcDialog(tables, units, names, parent=None, source=None, editing: TransformSpec | None = None, used_by: Sequence[str] = ())` with `.choose(op)`, `.go_to(step)` (0–2), `.next_button`, `.create_button`, `.draw_button`, `.name`, `.spec()`, `.draw_requested`, `.notice` (QLabel), `.before`/`.after` (QTableView).

- [ ] Failing tests: every one of the 19 operations is built through the widgets and its spec evaluates; Next disabled with the reason until the step is complete; Back keeps values; subtraction order follows the two pickers; multi-source asks the keys; step 3 shows before/after and notes; editing opens at step 3 filled; with `used_by` the notice lists users, the button reads "Salvar como cópia", the name is a new one and the id differs; draw button only for `range`.
- [ ] Implement; run; commit.

### Task 4: window integration

**Files:** `ui/main_window.py`, `ui/transform_actions.py`; tests appended to `tests/test_ui_calc.py`.

**Produces:** `window.calc_button`, `window.calc_list` (item data = transform id), `window.edit_calc(id)`, `window.save_calc(spec, draw=False)`.

- [ ] Failing tests: button and list in the Dados panel; Ctrl+T/menu "Calcular…" open it; new calculation becomes the selected source; `save_calc(draw=True)` adds an area layer `y="maior"`, `y2="menor"`; editing an unused calculation keeps its id and place; a used one is untouched after copy, the figure is identical; undo; remove from the list.
- [ ] Implement; run; commit.

### Task 5: documentation and verification

**Files:** `docs/MANUAL.md`, `docs/MCP.md`, `CHANGELOG.md`, `docs/STATUS.md`.

- [ ] Update; `uv run ruff check . --exclude "MEUS TESTES"`; full `uv run pytest`; `--selftest`; export fingerprint of R01–R09 unchanged (`tools/capture_ui.py`); layout tests with `QT_FONT_DPI=144`; screenshots of the three steps inspected in light and dark; commit.
