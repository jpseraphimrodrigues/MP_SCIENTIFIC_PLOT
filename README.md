# Scientific Plot Studio

**Publication-ready scientific figures from CSV files, without writing code.**

Open your data, pick columns, stack layers, adjust what you see and export. A desktop app for Windows and Linux that works fully offline and never modifies your CSV.

[![CI](https://github.com/jpseraphimrodrigues/MP_SCIENTIFIC_PLOT/actions/workflows/ci.yml/badge.svg)](https://github.com/jpseraphimrodrigues/MP_SCIENTIFIC_PLOT/actions/workflows/ci.yml)
[![Latest release](https://img.shields.io/github/v/release/jpseraphimrodrigues/MP_SCIENTIFIC_PLOT)](https://github.com/jpseraphimrodrigues/MP_SCIENTIFIC_PLOT/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

**[Download](https://github.com/jpseraphimrodrigues/MP_SCIENTIFIC_PLOT/releases/latest)** · **[User manual (PDF, Portuguese)](docs/manual/Manual-Scientific-Plot-Studio.pdf)** · **[Quick start](#quick-start)**

<p align="center">
  <img src="docs/images/window.png" width="900" alt="Main window: data panel, live figure preview, layer properties and layer list">
</p>

> [!NOTE]
> The interface and the documentation are currently in **Portuguese**. Everything you type into a figure (titles, labels, legends, math) can be in any language.
> This is an **early (alpha) version**.

## What you can make

All figures below were rendered by the program from synthetic data.

<table>
  <tr>
    <td width="50%"><img src="docs/images/panels.png" alt="Four panels showing the daily voltage range of four buses with a limit line"><br><sub><b>Panel grids</b> with shared axes, one panel per value of a column</sub></td>
    <td width="50%"><img src="docs/images/hatching.png" alt="Area hatched only where the curve exceeds a limit"><br><sub><b>Conditional fills and hatching</b></sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/images/stacked.png" alt="Stacked bars with a voltage curve on a second Y axis"><br><sub><b>Stacked bars</b> and a <b>second Y axis</b></sub></td>
    <td width="50%"><img src="docs/images/zoom.png" alt="Line plot with a zoom inset and a box with peak and energy"><br><sub><b>Zoom insets</b> and <b>statistics boxes</b> computed from your data</sub></td>
  </tr>
</table>

## Features

**Compose by clicking**
- Layers: line, steps, scatter, bars (grouped, stacked, floating), area and area between curves, reference lines, bands, rectangles, text and statistics, zoom insets.
- Drag columns onto the figure, or create one layer per value of a column.
- Click a curve to edit it; right-click a point to annotate it.
- Edit several layers at once, copy styles, undo and redo.

**Calculate without a spreadsheet**
- A three-step assistant with a before/after preview: min–max envelope, sums and ratios, group summaries, time resampling, normalisation, cumulative sum, derivative, time integral, filter, join and pivot.
- Combine columns from different files by matching rows on a key column.
- Each calculation creates a new data source. Your files stay untouched.

**Get it ready for print**
- Figure size in centimetres, with single-column, double-column and presentation presets.
- Colour-blind friendly (Okabe–Ito) and monochrome palettes.
- Export to **PDF, SVG, PNG, TIFF and EPS**.

**Reproducible**
- Projects are readable `.splot.json` files that keep your choices and the paths to your CSVs.
- Templates reuse a figure design on new data.
- Export a Python script that redraws the figure.

**Private by design**
- No account, no cloud, no telemetry, no network needed.
- Data is never silently sorted, interpolated, converted or filled in. Missing values stay missing.

## Download

Get the files from the **[latest release](https://github.com/jpseraphimrodrigues/MP_SCIENTIFIC_PLOT/releases/latest)**.

| System | File | How to run |
|---|---|---|
| Windows | `ScientificPlotStudio-…-windows.exe` | Double-click; there is no installer. The file is not signed, so SmartScreen may warn: *More info → Run anyway*. |
| Linux (x86_64, Ubuntu 22.04 or newer) | `ScientificPlotStudio-…-x86_64.AppImage` | `chmod +x` the file, then run it. |

If the AppImage does not start, install `libfuse2` or add `--appimage-extract-and-run`.

The builds pass an automated self-test. They have had little hands-on use so far, especially on Windows, so please [report problems](https://github.com/jpseraphimrodrigues/MP_SCIENTIFIC_PLOT/issues).

## Quick start

1. **Abrir CSV** (Open CSV), or drop the file on the window. Check the preview and import.
2. Choose the **Eixo X** (X axis), select one or more **Colunas Y** (Y columns).
3. Click **Adicionar camada(s)** (Add layer).
4. Adjust the result in the **Camada** (Layer), **Painel** (Panel), **Figura** (Figure) and **Legenda** (Legend) tabs.
5. `Ctrl+S` saves the project, `Ctrl+E` exports the figure.

Example CSV files to follow along are in [docs/manual/exemplos](docs/manual/exemplos), and the [manual](docs/manual/Manual-Scientific-Plot-Studio.pdf) walks through every feature with screenshots.

<details>
<summary><b>Keyboard shortcuts</b></summary>

| Shortcut | Action |
|---|---|
| `Ctrl+O` / `Ctrl+Shift+O` | open CSV / open project |
| `Ctrl+S` / `Ctrl+E` | save project / export figure |
| `Ctrl+Z` / `Ctrl+Y` | undo / redo |
| `Ctrl+T` | calculate |
| `Ctrl+1` … `Ctrl+4` | layer, panel, figure, legend properties |
| `F5` / `F6` / `F7` | graph, data, side by side |
| `Ctrl+Shift+F` | focus mode (figure only) |
| `Ctrl+D` / `Delete` | duplicate / remove layer |

</details>

## Run from source

Requires [uv](https://docs.astral.sh/uv/); it installs the right Python and everything else inside a local `.venv`.

```bash
git clone https://github.com/jpseraphimrodrigues/MP_SCIENTIFIC_PLOT.git
cd MP_SCIENTIFIC_PLOT
uv sync --locked
uv run scientific-plot-studio
```

To open a ready-made example: `uv run scientific-plot-studio tests/fixtures/r04_sintetico.splot.json` (examples `r01` to `r09`).

On Linux/X11, Qt also needs the system packages `libxcb-cursor0`, `libxkbcommon-x11-0`, `libegl1` and `libgl1`.

## AI agents and command line

From a source checkout, an MCP client such as Claude Code or Codex can create, edit and export projects, restricted to the folders you authorise. The same operations are available as a command-line tool. See [docs/MCP.md](docs/MCP.md).

> [!WARNING]
> Whatever an agent reads (column names, ranges, previews, sample rows) is sent to its model provider. Do not use it with data that must stay on your computer.

## Development

```bash
uv run pytest
uv run ruff check src tests installer tools
uv run --group build python installer/build.py   # AppImage on Linux, .exe on Windows, in dist/
```

Built with Python 3.12, PySide6 (Qt), Matplotlib, pandas and NumPy. The window edits a declarative figure model, and the same renderer draws both the preview and the exported file.

| Document (in Portuguese) | Content |
|---|---|
| [Development guide](docs/DESENVOLVIMENTO.md) | code layout and workflow |
| [Specification](docs/ESPECIFICACAO.md) | goals, priorities and the documents behind them |
| [Status](docs/STATUS.md) | what is verified and the known limitations |
| [Changelog](CHANGELOG.md) | what changed |
| [AGENTS.md](AGENTS.md) | rules for AI coding agents |

## Current limitations

- Panels form a regular grid; one panel cannot span several cells.
- One figure per project.
- Calculated tables cannot be exported as CSV.
- Interface in Portuguese only.

The full list is in [docs/STATUS.md](docs/STATUS.md).

## License

[MIT](LICENSE). The bundled libraries keep their own licences, including Qt for Python under the LGPL; see [docs/LICENCAS.md](docs/LICENCAS.md).
