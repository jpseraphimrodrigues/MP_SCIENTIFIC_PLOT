"""Build the user manual in PDF from docs/manual/manual.md and screenshots of the real program.

    uv run --with reportlab python tools/manual/build.py

reportlab is used only here, so it is not a dependency of the program.

The text uses a small subset of Markdown: #, ##, lists, tables, ``` blocks, "> " notes,
![caption](shot:name){60%} for pictures and "::grade fig:name|Caption ..." for a grid of them.
"""

import re
import sys
import tempfile
from importlib.metadata import version
from pathlib import Path
from xml.sax.saxutils import escape

import matplotlib
from PIL import Image as Picture
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    CondPageBreak,
    Frame,
    Image,
    KeepTogether,
    ListFlowable,
    ListItem,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    Preformatted,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.platypus.tableofcontents import TableOfContents

sys.path.insert(0, str(Path(__file__).parent))
import screens  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
MANUAL = ROOT / "docs" / "manual"
TARGET = MANUAL / "Manual-Scientific-Plot-Studio.pdf"
WIDTH = A4[0] - 4 * cm
INK, ACCENT, SOFT = colors.HexColor("#1f2933"), colors.HexColor("#2f5d82"), "#eef3f7"
MARK = colors.HexColor(screens.MARK)


def fonts() -> None:
    folder = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
    for name, file in (
        ("Sans", "DejaVuSans.ttf"),
        ("Sans-Bold", "DejaVuSans-Bold.ttf"),
        ("Sans-Italic", "DejaVuSans-Oblique.ttf"),
        ("Sans-BoldItalic", "DejaVuSans-BoldOblique.ttf"),
        ("Mono", "DejaVuSansMono.ttf"),
    ):
        pdfmetrics.registerFont(TTFont(name, str(folder / file)))
    pdfmetrics.registerFontFamily(
        "Sans",
        normal="Sans",
        bold="Sans-Bold",
        italic="Sans-Italic",
        boldItalic="Sans-BoldItalic",
    )


def style(name: str, **changes) -> ParagraphStyle:
    values = {"fontName": "Sans", "fontSize": 9.5, "leading": 14, "textColor": INK}
    return ParagraphStyle(name, **{**values, **changes})


def styles() -> dict[str, ParagraphStyle]:
    return {
        "body": style("body", spaceAfter=6),
        "cell": style("cell", fontSize=8.5, leading=11.5),
        "head": style("head", fontName="Sans-Bold", fontSize=8.5, textColor=colors.white),
        "h1": style(
            "h1",
            fontName="Sans-Bold",
            fontSize=17,
            leading=22,
            textColor=ACCENT,
            spaceBefore=4,
            spaceAfter=10,
        ),
        "h2": style(
            "h2",
            fontName="Sans-Bold",
            fontSize=11.5,
            leading=15,
            textColor=ACCENT,
            spaceBefore=10,
            spaceAfter=5,
        ),
        "caption": style(
            "caption",
            fontSize=8,
            leading=11,
            alignment=1,
            textColor=colors.HexColor("#5c6b7a"),
            spaceAfter=8,
        ),
        "code": style(
            "code",
            fontName="Mono",
            fontSize=8,
            leading=11,
            backColor=SOFT,
            borderPadding=6,
            leftIndent=6,
            spaceBefore=4,
            spaceAfter=10,
        ),
        "note": style("note", fontSize=9, leading=13),
    }


def inline(text: str) -> str:
    text = escape(text)
    text = re.sub(r"`([^`]+)`", r'<font name="Mono" size="8.5">\1</font>', text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    return re.sub(r"(?<![\w*])\*([^*\n]+?)\*(?!\w)", r"<i>\1</i>", text)


class Manual(BaseDocTemplate):
    def __init__(self, path: str):
        super().__init__(
            path,
            pagesize=A4,
            leftMargin=2 * cm,
            rightMargin=2 * cm,
            topMargin=1.8 * cm,
            bottomMargin=1.8 * cm,
            title="Scientific Plot Studio — Manual do usuário",
            author="Scientific Plot Studio",
            lang="pt-BR",
        )
        frame = Frame(
            self.leftMargin,
            self.bottomMargin,
            self.width,
            self.height,
            id="text",
            leftPadding=0,
            rightPadding=0,
        )
        self.addPageTemplates(
            [
                PageTemplate("cover", frame),
                PageTemplate("page", frame, onPage=self.decorate),
            ]
        )

    def decorate(self, canvas, document) -> None:
        canvas.saveState()
        canvas.setFont("Sans", 7.5)
        canvas.setFillColor(colors.HexColor("#7b8794"))
        canvas.drawString(2 * cm, 1.1 * cm, "Scientific Plot Studio — Manual do usuário")
        canvas.drawRightString(A4[0] - 2 * cm, 1.1 * cm, str(document.page))
        canvas.restoreState()

    def afterFlowable(self, flowable) -> None:
        level = {"h1": 0, "h2": 1}.get(getattr(getattr(flowable, "style", None), "name", ""))
        if level is None:
            return
        text = flowable.getPlainText()
        key = f"s{self.seq.nextf('heading')}"
        self.canv.bookmarkPage(key)
        self.canv.addOutlineEntry(text, key, level, closed=level == 0)
        if level == 0:
            self.notify("TOCEntry", (0, text, self.page, key))


def picture(path: Path, width: float, tallest: float = 12.5 * cm) -> Image:
    with Picture.open(path) as source:
        ratio = source.height / source.width
    width = min(width, tallest / ratio)
    image = Image(str(path), width=width, height=width * ratio)
    image.hAlign = "CENTER"
    return image


def table(rows: list[list[str]], look) -> Table:
    count = len(rows[0])
    longest = [max(len(row[i]) for row in rows) for i in range(count)]
    weights = [min(max(size, 15), 55) for size in longest]
    widths = [WIDTH * w / sum(weights) for w in weights]
    cells = [[Paragraph(inline(c), look["head"]) for c in rows[0]]]
    cells += [[Paragraph(inline(c), look["cell"]) for c in row] for row in rows[1:]]
    result = Table(cells, colWidths=widths, repeatRows=1)
    result.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), ACCENT),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor(SOFT)]),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c5d1dc")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    result.spaceBefore, result.spaceAfter = 4, 10
    return result


def note(text: str, look) -> Table:
    warning = text.startswith("Atenção:")
    label, _, rest = text.partition(":")
    rest = rest.strip()
    body = Paragraph(f"<b>{label}.</b> {inline(rest[:1].upper() + rest[1:])}", look["note"])
    result = Table([[body]], colWidths=[WIDTH])
    result.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#fff4e6" if warning else SOFT)),
                ("LINEBEFORE", (0, 0), (0, -1), 3, MARK if warning else ACCENT),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ]
        )
    )
    result.spaceBefore, result.spaceAfter = 4, 10
    return result


def grid(items: list[str], folders, look) -> Table:
    cells = []
    for item in items:
        reference, _, caption = item.partition("|")
        kind, _, name = reference.partition(":")
        cells.append(
            [
                picture(folders[kind] / f"{name}.png", WIDTH / 2 - 8),
                Paragraph(caption.replace("_", " "), look["caption"]),
            ]
        )
    rows = [cells[i : i + 2] for i in range(0, len(cells), 2)]
    return Table(rows, colWidths=[WIDTH / 2] * 2, style=[("VALIGN", (0, 0), (-1, -1), "TOP")])


def parse(text: str, folders: dict[str, Path], look) -> list:
    story: list = []
    lines = text.splitlines()
    index = 0
    figure = 0

    def block(pattern: str) -> list[str]:
        nonlocal index
        found = []
        while index < len(lines) and re.match(pattern, lines[index]):
            found.append(lines[index])
            index += 1
        return found

    while index < len(lines):
        line = lines[index]
        if line.startswith("# "):
            story += [CondPageBreak(7 * cm), Paragraph(inline(line[2:]), look["h1"])]
        elif line.startswith("## "):
            story.append(Paragraph(inline(line[3:]), look["h2"]))
        elif line.startswith("```"):
            index += 1
            code = []
            while not lines[index].startswith("```"):
                code.append(lines[index])
                index += 1
            story.append(Preformatted("\n".join(code), look["code"]))
        elif line.startswith("|"):
            rows = [
                [cell.strip() for cell in row.strip().strip("|").split("|")] for row in block(r"\|")
            ]
            built = table(rows, look)
            story.append(KeepTogether(built) if len(rows) <= 12 else built)
            continue
        elif line.startswith("> "):
            story.append(note(line[2:], look))
        elif line.startswith("::grade "):
            story.append(grid(line.split()[1:], folders, look))
        elif line.startswith("!["):
            caption, kind, name, share = re.match(
                r"!\[(.*?)\]\((\w+):(\w+)\)(?:\{(\d+)%\})?", line
            ).groups()
            parts = [picture(folders[kind] / f"{name}.png", WIDTH * int(share or 100) / 100)]
            if caption:
                figure += 1
                parts += [Spacer(1, 3), Paragraph(f"Figura {figure}. {caption}", look["caption"])]
            else:
                parts.append(Spacer(1, 8))
            story.append(KeepTogether(parts))
        elif re.match(r"(- |\d+\. )", line):
            numbered = line[0].isdigit()
            items = block(r"\d+\. " if numbered else r"- ")
            story.append(
                ListFlowable(
                    [
                        ListItem(Paragraph(inline(re.sub(r"^(- |\d+\. )", "", item)), look["body"]))
                        for item in items
                    ],
                    bulletType="1" if numbered else "bullet",
                    bulletFontName="Sans",
                    bulletFontSize=8.5,
                    leftIndent=16,
                )
            )
            continue
        elif line.strip():
            story.append(Paragraph(inline(line), look["body"]))
        index += 1
    return story


def hold_headings(story: list) -> list:
    """Keep each heading, its short introduction and the next block on the same page."""
    result: list = []
    held: list = []
    for item in story:
        name = getattr(getattr(item, "style", None), "name", "")
        introduces = name in ("h1", "h2") or (held and name == "body")
        if isinstance(item, CondPageBreak):
            result.append(item)
        elif introduces:
            held.append(item)
        elif held:
            inside = item._content if isinstance(item, KeepTogether) else [item]
            result.append(KeepTogether([*held, *inside]))
            held = []
        else:
            result.append(item)
    return result + held


def cover(figures: Path, look) -> list:
    number = version("scientific-plot-studio")
    return [
        Spacer(1, 3.5 * cm),
        Paragraph(
            "Scientific Plot Studio",
            style("t", fontName="Sans-Bold", fontSize=30, leading=36, textColor=ACCENT),
        ),
        Spacer(1, 6),
        Paragraph("Manual do usuário", style("s", fontSize=17, leading=22)),
        Spacer(1, 4),
        Paragraph("Figuras científicas a partir de CSV, sem programar", look["body"]),
        Spacer(1, 1.5 * cm),
        picture(figures / "paineis.png", WIDTH),
        Spacer(1, 3 * cm),
        Paragraph(f"Versão {number} · dezembro de 2026 · Licença MIT", look["body"]),
        Paragraph("Todos os dados mostrados neste manual são fictícios.", look["body"]),
        NextPageTemplate("page"),
        PageBreak(),
    ]


def contents(look) -> list:
    toc = TableOfContents()
    toc.levelStyles = [style("toc", fontSize=10.5, leading=20)]
    toc.dotsMinLevel = 0
    heading = ParagraphStyle("contents", parent=look["h1"])  # not listed in itself
    return [Paragraph("Sumário", heading), toc, PageBreak()]


def main() -> None:
    fonts()
    look = styles()
    with tempfile.TemporaryDirectory() as temporary:
        folders = {"shot": Path(temporary) / "shots", "fig": Path(temporary) / "figs"}
        data = screens.example_data(MANUAL / "exemplos")
        screens.window_shots(data, folders["shot"])
        screens.figures(data, folders["fig"])
        text = (MANUAL / "manual.md").read_text(encoding="utf-8")
        story = (
            cover(folders["fig"], look) + contents(look) + hold_headings(parse(text, folders, look))
        )
        Manual(str(TARGET)).multiBuild(story)
    print(f"Pronto: {TARGET.relative_to(ROOT)} ({TARGET.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
