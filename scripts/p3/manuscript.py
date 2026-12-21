"""Rebuild the editable manuscript from text, checked tables and the six figure files."""

import argparse
from datetime import datetime
from io import BytesIO
import json
from pathlib import Path
import re
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.shared import Pt, Mm, RGBColor

from scripts.p3.tables import build

ROOT = Path(__file__).resolve().parents[2]
PAPER = ROOT / "paper/p3"
RECORD = ROOT / "reports/p3"
OUT = ROOT / "output/pdf/P3"
NAME = "UAV_Localization_Transfer"
INK = "15283B"
TEAL = "006970"
DARK = "141C22"
GREY = "435363"
WIDTH = 166
FONTSANS = "Arial"
FONT = "Times New Roman"
FORMULAS = {
    "calibration": (
        "q = σ(β_{0} + β^{T}z)       p = σ(a + b logit(q))       b ≥ 0",
        "1",
    ),
    "event": ("Y = A · 1{ d ≤ 100 m }", "2"),
    "loss": (
        "B_{s}(p) = (1 / (9 n_{s}))  ∑_{i=1…nₛ}  ∑_{j=1…9}  (p_{sij} − Y_{sij})^{2}",
        "3",
    ),
    "reduction": ("Δ = ½ [ B_{1}(0.5) − B_{1}(p) + B_{2}(0.5) − B_{2}(p) ]", "4"),
    "decision": (
        "X_{i} = I_{i} F_{i} + (1 − I_{i}) P_{i}       I_{i} = A_{i} · 1{ r_{i} ≤ k }",
        "5",
    ),
    "update": ("p′ = σ(logit(p) + δ)       δ ∼ N(0, 1.5^{2})", "6"),
}
WIDTHS = [
    [0.121, 0.148, 0.117, 0.146, 0.157, 0.159, 0.152],
    [0.132, 0.09, 0.114, 0.107, 0.095, 0.112, 0.169, 0.181],
    [0.097, 0.097, 0.132, 0.119, 0.117, 0.139, 0.143, 0.106],
    [0.174, 0.12, 0.133, 0.124, 0.145, 0.148, 0.156],
    [0.157, 0.097, 0.103, 0.112, 0.133, 0.092, 0.158, 0.148],
]


def el(tag, **kwargs):
    node = OxmlElement(tag)
    for k, v in kwargs.items():
        node.set(qn("w:" + k), str(v))
    return node


def txt(para, value, size=11.5, bold=False, color=DARK, font=FONT):
    run = para.add_run(value)
    run.bold = bold
    run.font.size = Pt(size)
    run.font.name = font
    run.font.color.rgb = RGBColor.from_string(color)
    return run


def fmt(p, before=0, after=0, space=None):
    pf = p.paragraph_format
    pf.space_after = Pt(after)
    pf.space_before = Pt(before)
    pf.line_spacing = Pt(space) if space else 1.05
    pf.widow_control = True
    return p


def newdoc():
    d = Document()
    sec = d.sections[0]
    sec.page_width = Mm(210)
    sec.page_height = Mm(297)
    sec.left_margin = sec.right_margin = Mm((210 - WIDTH) / 2)
    sec.top_margin = Mm(22)
    sec.bottom_margin = Mm(21)
    sec.footer_distance = Mm(10)
    sec.header_distance = Mm(10)
    sec.different_first_page_header_footer = True
    for name in ["Normal", "Title", "Heading 1", "Heading 2", "Heading 3", "Caption"]:
        style = d.styles[name]
        style.font.name = FONT
        style.font.color.rgb = RGBColor.from_string(DARK)
        style.font.italic = False
        style.font.size = Pt(11.5)
        opt = style.element.get_or_add_pPr()
        for node in opt.findall(qn("w:pBdr")):
            opt.remove(node)
    for part in [sec.footer, sec.first_page_footer]:
        p = fmt(part.paragraphs[0])
        p.style = d.styles["Normal"]
        p.paragraph_format.tab_stops.add_tab_stop(Mm(WIDTH), WD_TAB_ALIGNMENT.RIGHT)
        txt(p, "UAV visual localization    /    Sarker", 8, False, GREY, FONTSANS)
        txt(p, "\t", 8)
        fld = el("w:fldSimple", instr="PAGE")
        p._p.append(fld)
    p = fmt(sec.header.paragraphs[0])
    p.style = d.styles["Normal"]
    p.paragraph_format.tab_stops.add_tab_stop(Mm(WIDTH), WD_TAB_ALIGNMENT.RIGHT)
    txt(p, "RESEARCH ARTICLE", 8, True, TEAL, FONTSANS)
    txt(p, "\tGeographic transfer of localization forecasts", 8, False, GREY, FONTSANS)
    d.core_properties.author = "Tonmoy Sarker"
    d.core_properties.last_modified_by = "Manuscript build"
    d.core_properties.comments = ""
    d.core_properties.created = d.core_properties.modified = datetime(2026, 12, 21)
    return d


def formula(d, name):
    eq, number = FORMULAS[name]
    p = fmt(d.add_paragraph(), 3, 8)
    p.paragraph_format.tab_stops.add_tab_stop(Mm(WIDTH / 2), WD_TAB_ALIGNMENT.CENTER)
    p.paragraph_format.tab_stops.add_tab_stop(Mm(WIDTH - 1), WD_TAB_ALIGNMENT.RIGHT)
    p.add_run("\t")
    math = el("m:oMath")

    def mr(parent, s):
        x = el("m:r")
        pr = el("m:rPr")
        pr.append(el("m:nor"))
        x.append(pr)
        body = el("m:t")
        body.set(qn("xml:space"), "preserve")
        body.text = s
        x.append(body)
        parent.append(x)

    pos = 0
    for m in re.finditer(r"(\d+\.\d+|.)([_^])\{([^{}]*)\}", eq):
        mr(math, eq[pos : m.start()])
        tag = "sub" if m[2] == "_" else "sup"
        script = el("m:s" + tag.title())
        base = el("m:e")
        mr(base, m[1])
        arg = el("m:" + tag)
        mr(arg, m[3])
        script.append(base)
        script.append(arg)
        math.append(script)
        pos = m.end()
    mr(math, eq[pos:])
    p._p.append(math)
    txt(p, "\t(" + number + ")", 10, False, GREY)


def grid(d, number, rows):
    widths = WIDTHS[number - 1]
    table = d.add_table(rows=0, cols=len(widths))
    table.autofit = False
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    opts = el("w:tblCellMar")
    for k, v in [("left", 66), ("right", 66), ("top", 60), ("bottom", 60)]:
        opts.append(el("w:" + k, w=v, type="dxa"))
    table._tbl.tblPr.append(opts)
    for col, w in zip(table.columns, widths, strict=True):
        col.width = Mm(WIDTH * w / sum(widths))
    for i, values in enumerate(rows):
        row = table.add_row()
        pr = row._tr.get_or_add_trPr()
        pr.append(el("w:cantSplit"))
        if not i:
            pr.append(el("w:tblHeader"))
        for j, (cell, val, w) in enumerate(zip(row.cells, values, widths, strict=True)):
            cell.width = Mm(WIDTH * w / sum(widths))
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            p = fmt(cell.paragraphs[0], space=10.6 if number == 1 else 11.5)
            numeric = (j >= 2 if number in (4, 5) else j > 0) and number != 1
            if numeric:
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            h = not i
            emphasis = (number == 2 and i == 3) or (number == 1 and i == 6)
            fill = (
                INK
                if h
                else ("DCEDEB" if emphasis else ("EDF3F5" if i % 2 else "F9FBFB"))
            )
            cell._tc.get_or_add_tcPr().append(el("w:shd", fill=fill))
            size = 8.35 if number == 1 else (8.65 if h else 9.1)
            txt(p, val, size, h or emphasis or j == 0, "FFFFFF" if h else INK, FONTSANS)


def caption(d, typ, n, value):
    p = fmt(d.add_paragraph(style="Caption"), 4, 5 if typ == "Table" else 9, 12.3)
    if typ == "Table":
        p.paragraph_format.keep_with_next = True
    txt(p, f"{typ} {n}.  ", 9.3, True, TEAL, FONTSANS)
    txt(p, value, 9.3, typ == "Table", INK, FONTSANS)


def ref(d, i, data):
    p = fmt(d.add_paragraph(), 0, 5, 12.1)
    p.paragraph_format.left_indent = Mm(8)
    p.paragraph_format.first_line_indent = Mm(-8)
    p.paragraph_format.tab_stops.add_tab_stop(Mm(8))
    p.paragraph_format.keep_together = True
    txt(p, str(i) + ".\t", 10.2, True, TEAL)
    txt(p, data["reference"] + " ", 10.2)
    link = el("w:hyperlink")
    link.set(qn("r:id"), p.part.relate_to(data["url"], RT.HYPERLINK, is_external=True))
    addr = data["url"].removeprefix("https://doi.org/")
    if addr == data["url"]:
        addr = "Source"
    else:
        addr = "doi.org/" + addr
    run = txt(p, addr, 10.1, False, TEAL)
    run.underline = True
    link.append(run._r)
    p._p.append(link)


def portable_save(d, path):
    buf = BytesIO()
    d.save(buf)
    path.parent.mkdir(exist_ok=True, parents=True)
    with ZipFile(buf) as src, ZipFile(path, "w") as out:
        for k in sorted(src.namelist()):
            info = ZipInfo(k, (2026, 12, 21, 0, 0, 0))
            out.writestr(info, src.read(k), compress_type=ZIP_DEFLATED, compresslevel=9)


def make(art, destination):
    d = newdoc()
    tables = build()
    if tables != json.loads((RECORD / "tables.json").read_text()):
        raise ValueError("Saved table data differ")
    declar = json.loads((PAPER / "declarations.json").read_text())
    cites = {
        item["id"]: item for item in json.loads((RECORD / "sources.json").read_text())
    }
    order = []

    def cite(m):
        ids = m[1].split(",")
        for tag in ids:
            if tag not in cites:
                raise ValueError(tag)
            if tag not in order:
                order.append(tag)
        return "[" + ", ".join(str(order.index(tag) + 1) for tag in ids) + "]"

    page = 1
    f = 0
    new = False
    for raw in (PAPER / "article.txt").read_text().splitlines():
        if not raw.strip():
            continue
        line = re.sub(r"\[([a-z0-9]+(?:,[a-z0-9]+)*)\]", cite, raw)
        token, _, s = line.partition(" ")
        if token == "@page":
            page += 1
            new = True
        elif token == "@title":
            p = fmt(d.add_paragraph(style="Title"), 0, 11, 28)
            txt(p, s, 25, True, "000000", FONT)
            d.core_properties.title = s
        elif token in ("#", "##", "###"):
            level = len(token)
            p = fmt(
                d.add_paragraph(style=f"Heading {level}"),
                0 if new else 8,
                6,
                (21, 16, 14)[level - 1],
            )
            p.paragraph_format.page_break_before = new
            new = False
            txt(
                p,
                s,
                (17.5, 13, 11)[level - 1],
                True,
                TEAL if level == 2 else INK,
                FONTSANS,
            )
        elif token == "@fig":
            f += 1
            key, val = s.split("|")
            p = fmt(d.add_paragraph(), 3, 4)
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.keep_with_next = True
            width = {
                "reliability": 158,
                "groups": 161,
                "navigation": 163,
                "cases": 162,
            }.get(key, 165)
            shape = p.add_run().add_picture(str(art / (key + ".png")), width=Mm(width))
            shape._inline.docPr.set("descr", val)
            caption(d, "Figure", f, val)
        elif token == "@eq":
            formula(d, s)
        elif token == "@table":
            k, val = s.split("|")
            caption(d, "Table", k, val)
            grid(d, int(k), tables[int(k) - 1])
        elif token == "@refs":
            a, b = map(int, s.split())
            for k in range(a, b + 1):
                ref(d, k, cites[order[k - 1]])
        elif token == "@note":
            txt(fmt(d.add_paragraph(), 5, 7, 11.8), s, 9.15, False, GREY, FONTSANS)
        elif token in ("@author", "@address", "@lead"):
            size = 12.5 if token == "@author" else 10.2 if token == "@lead" else 9.7
            txt(
                fmt(d.add_paragraph(), 4 if token == "@lead" else 0, 3, size + 2.2),
                s,
                size,
                token != "@address",
                INK,
                FONTSANS,
            )
        elif token == "@keywords":
            p = fmt(d.add_paragraph(), 5, 3, 13)
            txt(p, "Keywords   ", 9.5, True, TEAL, FONTSANS)
            txt(p, s, 9.5, False, INK, FONTSANS)
        elif token == "-":
            p = fmt(d.add_paragraph(), 0, 3, 13)
            p.paragraph_format.left_indent = Mm(5)
            p.paragraph_format.first_line_indent = Mm(-5)
            p.paragraph_format.tab_stops.add_tab_stop(Mm(5))
            txt(p, "•\t", 10.5, True, TEAL)
            txt(p, s, 10.8)
        else:
            if token in ("@roles", "@funding"):
                line = declar[token[1:]]
            elif token == "@abstract":
                line = s
            elif token.startswith("@"):
                raise ValueError(token)
            size = 11.5
            p = fmt(d.add_paragraph(), 0, 7, 15)
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            txt(p, line, size)
    if new or set(order) != set(cites) or f != 6:
        raise ValueError("Missing elements")
    portable_save(d, destination)
    print(
        page,
        "planned pages",
        len(tables),
        "tables",
        f,
        "figures",
        len(order),
        "references",
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--art", type=Path, default=ROOT / "build/p3/art")
    cli.add_argument("--output", type=Path, default=OUT / (NAME + ".docx"))
    args = cli.parse_args()
    make(args.art, args.output)
