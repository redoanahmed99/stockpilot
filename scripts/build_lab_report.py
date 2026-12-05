"""Build the CSE 3206 StockPilot lab report (DOCX).

Usage:
    python scripts/build_lab_report.py

The DOCX is written to ``docs/submission/``. A companion PowerShell step
converts it to PDF with Microsoft Word (see the end of this file's docstring).

Everything is generated from the real project evidence: screenshots in
``docs/screenshots`` and diagrams in ``docs/figures``.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Mm, Pt, RGBColor
from report_toc import TOC_ENTRIES

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "docs" / "screenshots"
FIGS = ROOT / "docs" / "figures"
OUT = ROOT / "docs" / "submission"
OUT.mkdir(parents=True, exist_ok=True)

NAVY = RGBColor(0x1F, 0x38, 0x64)
ACCENT = RGBColor(0x2E, 0x74, 0xB5)
GREY = RGBColor(0x59, 0x59, 0x59)
BODY_FONT = "Times New Roman"
MONO_FONT = "Consolas"
CONTENT_WIDTH = 6.27

# The table of contents is static so the build never depends on Word field
# updates. Page numbers come from a first PDF pass (see export_lab_report.ps1);
# until then every entry shows "00", which occupies the same single line.
TOC_PAGES_FILE = OUT / "toc_pages.json"
TOC_PAGES = (
    json.loads(TOC_PAGES_FILE.read_text(encoding="utf-8"))
    if TOC_PAGES_FILE.exists()
    else {}
)
HEADINGS: list[str] = []

TOKEN = re.compile(r"(\*\*.+?\*\*|\*[^*]+?\*|`.+?`)")


# --------------------------------------------------------------------------- #
# Low-level helpers
# --------------------------------------------------------------------------- #
def _set_font(run, size: float | None = None, bold: bool = False,
              italic: bool = False, color: RGBColor | None = None,
              name: str = BODY_FONT) -> None:
    run.font.name = name
    run._element.rPr.rFonts.set(qn("w:eastAsia"), name)
    if size is not None:
        run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    if color is not None:
        run.font.color.rgb = color


def add_rich(paragraph, text: str, size: float = 11, color: RGBColor | None = None,
             bold: bool = False, italic: bool = False) -> None:
    """Add text with **bold**, *italic* and `code` inline markup (nestable)."""
    for part in TOKEN.split(text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**") and len(part) > 4:
            add_rich(paragraph, part[2:-2], size=size, color=color,
                     bold=True, italic=italic)
        elif part.startswith("`") and part.endswith("`") and len(part) > 2:
            run = paragraph.add_run(part[1:-1])
            _set_font(run, size - 0.5, bold=bold, color=color, italic=italic,
                      name=MONO_FONT)
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            add_rich(paragraph, part[1:-1], size=size, color=color,
                     bold=bold, italic=True)
        else:
            run = paragraph.add_run(part)
            _set_font(run, size, bold=bold, color=color, italic=italic)


def para(text: str = "", size: float = 11, align=None, space_after: float = 6,
         space_before: float = 0, first_line: float | None = None,
         color: RGBColor | None = None, bold: bool = False,
         italic: bool = False, keep_next: bool = False) -> object:
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_after = Pt(space_after)
    pf.space_before = Pt(space_before)
    pf.line_spacing = 1.15
    if first_line is not None:
        pf.first_line_indent = Inches(first_line)
    if align is not None:
        p.alignment = align
    if keep_next:
        pf.keep_with_next = True
    if text:
        add_rich(p, text, size=size, color=color, bold=bold, italic=italic)
    return p


def bullet(text: str, size: float = 11) -> None:
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.1
    add_rich(p, text, size=size)


def numbered(text: str, size: float = 11) -> None:
    p = doc.add_paragraph(style="List Number")
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.1
    add_rich(p, text, size=size)


def h1(text: str) -> None:
    HEADINGS.append(text)
    p = doc.add_heading(text, level=1)
    p.paragraph_format.page_break_before = True


def h2(text: str) -> None:
    HEADINGS.append(text)
    doc.add_heading(text, level=2)


def h3(text: str) -> None:
    doc.add_heading(text, level=3)


def _shade(cell, hex_fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    tc_pr.append(shd)


def _cell_margins(table, top: int = 40, bottom: int = 40, left: int = 80, right: int = 80) -> None:
    tbl_pr = table._tbl.tblPr
    mar = OxmlElement("w:tblCellMar")
    for side, value in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")
        mar.append(node)
    tbl_pr.append(mar)


def _no_borders(table) -> None:
    tbl_pr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        node = OxmlElement(f"w:{edge}")
        node.set(qn("w:val"), "nil")
        borders.append(node)
    tbl_pr.append(borders)


def table(headers, rows, widths, font_size: float = 8.5, header_fill: str = "1F3864",
          zebra: bool = True, align_center_cols: set[int] | None = None) -> None:
    align_center_cols = align_center_cols or set()
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    _cell_margins(t)

    header = t.rows[0]
    tr_pr = header._tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    tr_pr.append(tbl_header)
    for idx, label in enumerate(headers):
        cell = header.cells[idx]
        cell.width = Inches(widths[idx])
        _shade(cell, header_fill)
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.space_before = Pt(0)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        add_rich(p, label, size=font_size, color=RGBColor(0xFF, 0xFF, 0xFF), bold=True)

    for r_idx, row in enumerate(rows):
        cells = t.add_row().cells
        tr_pr = t.rows[-1]._tr.get_or_add_trPr()
        cant_split = OxmlElement("w:cantSplit")
        tr_pr.append(cant_split)
        for idx, value in enumerate(row):
            cell = cells[idx]
            cell.width = Inches(widths[idx])
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP
            if zebra and r_idx % 2 == 1:
                _shade(cell, "F2F5F9")
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.line_spacing = 1.0
            if idx in align_center_cols:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            add_rich(p, str(value), size=font_size)

    for idx, width in enumerate(widths):
        t.columns[idx].width = Inches(width)


def code_block(text: str) -> None:
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_after = Pt(8)
    pf.space_before = Pt(4)
    pf.line_spacing = 1.0
    pf.left_indent = Inches(0.15)
    ppr = p._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), "F4F6F8")
    ppr.append(shd)
    for line in text.split("\n"):
        run = p.add_run(line)
        _set_font(run, 8.5, name=MONO_FONT)
        run.add_break()


def callout(text: str) -> None:
    t = doc.add_table(rows=1, cols=1)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    _no_borders(t)
    _cell_margins(t, top=140, bottom=140, left=180, right=180)
    cell = t.rows[0].cells[0]
    cell.width = Inches(CONTENT_WIDTH)
    _shade(cell, "EEF3FB")
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(0)
    add_rich(p, text, size=9.5)
    para("", space_after=2)


def figure(path: Path, caption: str, width: float = 6.1) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    run = p.add_run()
    run.add_picture(str(path), width=Inches(width))
    cap = doc.add_paragraph(style="Caption")
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.space_after = Pt(10)
    add_rich(cap, caption, size=8.5, italic=True, color=GREY)


def figure_grid(items: list[tuple[Path, str]], width: float = 2.95,
                caption_size: float = 8.0) -> None:
    rows = (len(items) + 1) // 2
    t = doc.add_table(rows=rows, cols=2)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    _no_borders(t)
    _cell_margins(t, top=20, bottom=20, left=30, right=30)
    for row in t.rows:
        tr_pr = row._tr.get_or_add_trPr()
        tr_pr.append(OxmlElement("w:cantSplit"))
    for idx, (path, caption) in enumerate(items):
        cell = t.cell(idx // 2, idx % 2)
        cell.width = Inches(3.1)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(2)
        p.add_run().add_picture(str(path), width=Inches(width))
        cap = cell.add_paragraph()
        cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cap.paragraph_format.space_after = Pt(6)
        add_rich(cap, caption, size=caption_size, italic=True, color=GREY)
    para("", space_after=2)


def add_field(paragraph, instruction: str) -> None:
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), instruction)
    run = OxmlElement("w:r")
    text = OxmlElement("w:t")
    text.text = "1"
    run.append(text)
    fld.append(run)
    paragraph._p.append(fld)


def _bottom_border(paragraph, color: str = "1F3864", size: int = 8) -> None:
    ppr = paragraph._p.get_or_add_pPr()
    borders = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), str(size))
    bottom.set(qn("w:space"), "4")
    bottom.set(qn("w:color"), color)
    borders.append(bottom)
    ppr.append(borders)


# --------------------------------------------------------------------------- #
# Document setup
# --------------------------------------------------------------------------- #
doc = Document()
core = doc.core_properties
core.title = "StockPilot — Inventory & Billing for a Small Shop"
core.subject = "CSE 3206 Software Engineering Sessional — CO4 Lab Report"
core.author = "Redoan Ahmed (2203092)"
core.keywords = "software engineering, design patterns, FastAPI, OpenAPI, Git, TDD"

section = doc.sections[0]
section.page_width = Mm(210)
section.page_height = Mm(297)
section.left_margin = Inches(1.0)
section.right_margin = Inches(1.0)
section.top_margin = Inches(0.9)
section.bottom_margin = Inches(0.85)
section.header_distance = Inches(0.45)
section.footer_distance = Inches(0.4)
section.different_first_page_header_footer = True

normal = doc.styles["Normal"]
normal.font.name = BODY_FONT
normal._element.rPr.rFonts.set(qn("w:eastAsia"), BODY_FONT)
normal.font.size = Pt(11)
normal.paragraph_format.space_after = Pt(6)

heading_specs = {
    "Heading 1": (14, NAVY, 16, 8),
    "Heading 2": (12, ACCENT, 12, 4),
    "Heading 3": (11, NAVY, 8, 3),
}
for style_name, (size, color, before, after) in heading_specs.items():
    st = doc.styles[style_name]
    st.font.name = BODY_FONT
    st._element.rPr.rFonts.set(qn("w:eastAsia"), BODY_FONT)
    st.font.size = Pt(size)
    st.font.bold = True
    st.font.color.rgb = color
    st.paragraph_format.space_before = Pt(before)
    st.paragraph_format.space_after = Pt(after)
    st.paragraph_format.keep_with_next = True
    st.paragraph_format.line_spacing = 1.0

h1_ppr = doc.styles["Heading 1"].element.get_or_add_pPr()
h1_border = OxmlElement("w:pBdr")
h1_bottom = OxmlElement("w:bottom")
h1_bottom.set(qn("w:val"), "single")
h1_bottom.set(qn("w:sz"), "8")
h1_bottom.set(qn("w:space"), "3")
h1_bottom.set(qn("w:color"), "1F3864")
h1_border.append(h1_bottom)
h1_ppr.append(h1_border)

caption_style = doc.styles["Caption"]
caption_style.font.name = BODY_FONT
caption_style.font.size = Pt(8.5)
caption_style.font.italic = True
caption_style.font.color.rgb = GREY

# headers/footers and the TOC are refreshed by the export step (see README)

# header / footer (not on the cover because of different first page)
header = section.header
hp = header.paragraphs[0]
hp.paragraph_format.tab_stops.add_tab_stop(Inches(CONTENT_WIDTH), WD_TAB_ALIGNMENT.RIGHT)
hp.paragraph_format.space_after = Pt(2)
add_rich(hp, "CSE 3206 — Software Engineering Sessional", size=8.5, color=GREY)
r = hp.add_run("\tStockPilot — Lab Report")
_set_font(r, 8.5, color=GREY)
_bottom_border(hp, "BFBFBF", 4)

footer = section.footer
fp = footer.paragraphs[0]
fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
add_rich(fp, "Page ", size=8.5, color=GREY)
add_field(fp, "PAGE")
add_rich(fp, " of ", size=8.5, color=GREY)
add_field(fp, "NUMPAGES")


# --------------------------------------------------------------------------- #
# Cover page
# --------------------------------------------------------------------------- #
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(4)
add_rich(p, "Heaven's Light is Our Guide", size=11, italic=True, color=GREY)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(2)
p.add_run().add_picture(str(FIGS / "ruet_logo.png"), width=Inches(1.15))

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(0)
add_rich(p, "Rajshahi University of Engineering & Technology", size=16, bold=True, color=NAVY)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(10)
add_rich(p, "Department of Computer Science & Engineering", size=12, color=GREY)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(2)
add_rich(p, "LAB REPORT", size=20, bold=True, color=NAVY)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(8)
add_rich(p, "CSE 3206 — Software Engineering Sessional", size=11)

_bottom_border(p, "1F3864", 12)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_before = Pt(14)
p.paragraph_format.space_after = Pt(2)
add_rich(p, "STOCKPILOT", size=26, bold=True, color=NAVY)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(2)
add_rich(p, "Inventory & Billing for a Small Shop", size=13, italic=True)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(18)
add_rich(p, "A full-SDLC prototype with design patterns, automated tests, and a Git/GitHub workflow",
         size=9.5, color=GREY)

cover = doc.add_table(rows=1, cols=2)
cover.alignment = WD_TABLE_ALIGNMENT.CENTER
cover.autofit = False
_no_borders(cover)
_cell_margins(cover, top=20, bottom=20, left=40, right=40)
left, right = cover.rows[0].cells
left.width = Inches(3.15)
right.width = Inches(3.15)
for cell, heading, lines in (
    (left, "Submitted by", ["**Redoan Ahmed**", "Roll: 2203092", "Section: B", "Series: 2022", "Group: 01"]),
    (right, "Submitted to", ["**Emrana Kabir Hashi**", "Assistant Professor", "Department of CSE", "RUET, Rajshahi"]),
):
    p = cell.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(2)
    add_rich(p, heading, size=10, bold=True, color=NAVY)
    for line in lines:
        p = cell.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.0
        add_rich(p, line, size=10)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_before = Pt(20)
p.paragraph_format.space_after = Pt(0)
add_rich(p, "Date of Submission: 5 December 2026", size=10.5)

doc.add_page_break()


# --------------------------------------------------------------------------- #
# Table of contents
# --------------------------------------------------------------------------- #
p = doc.add_paragraph()
p.paragraph_format.space_after = Pt(10)
add_rich(p, "Table of Contents", size=16, bold=True, color=NAVY)

for level, title in TOC_ENTRIES:
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_after = Pt(3 if level == 1 else 1.5)
    pf.line_spacing = 1.0
    pf.tab_stops.add_tab_stop(Inches(CONTENT_WIDTH), WD_TAB_ALIGNMENT.RIGHT,
                              WD_TAB_LEADER.DOTS)
    if level == 2:
        pf.left_indent = Inches(0.3)
    page = str(TOC_PAGES.get(title, "00"))
    add_rich(p, title, size=10.5 if level == 1 else 9.8,
             bold=level == 1, color=NAVY if level == 1 else None)
    run = p.add_run("\t" + page)
    _set_font(run, 10 if level == 1 else 9.5, bold=level == 1,
              color=NAVY if level == 1 else None)

p = doc.add_paragraph()
p.paragraph_format.space_before = Pt(14)
add_rich(p, "List of Figures", size=13, bold=True, color=NAVY)
for line in [
    "Figure 1.1  Dashboard with KPIs, revenue trend and low-stock alerts",
    "Figure 2.1  Login and product catalogue",
    "Figure 2.2  Inventory management and new sale with a 10% discount",
    "Figure 2.3  Invoice detail and reports",
    "Figure 2.4  OpenAPI / Swagger UI",
    "Figure 3.1  Incremental delivery plan",
    "Figure 4.1  Layered architecture",
    "Figure 4.2  Entity-relationship diagram",
    "Figure 4.3  UML class diagram",
    "Figure 4.4  Sequence diagram: creating an invoice",
    "Figure 4.5  Invoice lifecycle",
    "Figure 4.6  Observer flow for low-stock notifications",
    "Figure 6.1  Accepted review on PR #10",
    "Figure 6.2  Rejected/revised review on PR #8",
    "Figure 6.3  Merge-conflict resolution note on PR #14",
    "Figure 6.4  GitHub releases v1.0.0 and v1.0.1",
    "Figure 8.1  Green CI run on main",
]:
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(1)
    p.paragraph_format.left_indent = Inches(0.2)
    add_rich(p, line, size=9.5)

doc.add_page_break()


# --------------------------------------------------------------------------- #
# 1. Introduction
# --------------------------------------------------------------------------- #
h1("1. Introduction")

h2("1.1 Background and Project Context")
para(
    "A neighbourhood shop in Bangladesh usually tracks stock in a paper ledger and bills "
    "customers on handwritten slips. The approach is familiar, but it produces four recurring "
    "problems: nobody knows the real stock quantity until a physical count; discounts and VAT "
    "are calculated by hand and applied inconsistently; there is no reliable history of what was "
    "sold, to whom, or by whom; and the owner cannot answer basic questions such as \"what sells "
    "best?\" or \"what should I reorder?\"."
)
para(
    "**StockPilot** is a server-rendered web application that replaces that ledger with a small, "
    "coherent inventory and billing system. A shopkeeper can maintain a product catalogue, receive "
    "stock from suppliers, record stock adjustments, invoice walk-in or registered customers, apply "
    "a discount, charge VAT, mark invoices paid or void, and review simple sales reports. The system "
    "supports two roles (Admin and Staff) and stores everything in a persistent SQLite database."
)
para(
    "The application is deliberately small enough to demonstrate engineering discipline rather than "
    "feature volume. It is built as a full Software Development Lifecycle (SDLC) exercise: requirements, "
    "process model, architecture, design patterns, test-driven implementation, continuous integration, "
    "configuration management, and a documented API. Money is stored as integer cents, and stock changes "
    "only through recorded movements, so the two business invariants of the domain stay true."
)
figure(SHOTS / "02-dashboard.png",
       "Figure 1.1: StockPilot dashboard showing revenue, invoice counts, low-stock alerts and recent sales.",
       width=6.15)

h2("1.2 Project Objectives")
for item in [
    "Replace the paper ledger with persistent, queryable records that survive an application restart.",
    "Keep stock accurate through every sale, delivery, adjustment and void, with a complete audit trail.",
    "Bill correctly and reproducibly using integer-cent money, discount strategies and a configurable VAT rate.",
    "Enforce Admin and Staff capabilities on the server, not only in the user interface.",
    "Give the owner basic insight through a dashboard and reports (revenue, best sellers, category mix, low stock).",
    "Build the system so it can grow: a layered codebase, five design patterns, a documented JSON API and automated tests.",
    "Practise the full SDLC and the required Git/GitHub collaboration workflow, including reviews and a merge conflict.",
]:
    bullet(item)

h2("1.3 Scope")
para(
    "The prototype targets a **single small shop**. It includes authentication and user management, "
    "the product/category/supplier catalogue, inventory receiving and adjustment, customer records, "
    "sales and invoicing, and dashboard/reporting. It also exposes a read/write JSON API so the same "
    "domain logic can serve a future mobile client."
)
table(
    ["In scope", "Explicitly out of scope"],
    [
        ["Admin/Staff login, sessions and role checks", "Multi-branch or multi-tenant operation"],
        ["Product, category and supplier management", "Payment-gateway integration"],
        ["Stock receive, adjust and movement history", "Barcode hardware and a mobile app"],
        ["Customer records and search", "Accounting-grade double-entry ledger"],
        ["Invoices with discounts, VAT, paid and void", "Payroll, purchasing and full ERP workflows"],
        ["Dashboard, reports and low-stock notifications", "Email/SMS delivery (the observer seam is ready)"],
        ["OpenAPI/Swagger documentation", "Asynchronous event processing"],
    ],
    widths=[3.1, 3.17],
    font_size=9,
)
para("", space_after=4)
para(
    "Naming the non-goals up front keeps the design honest: this is a defensible coursework prototype, "
    "not a commercial ERP. It also explains why some integrations are represented by a deliberate seam "
    "rather than a finished feature.",
    size=10,
)


# --------------------------------------------------------------------------- #
# 2. Requirements Analysis
# --------------------------------------------------------------------------- #
h1("2. Requirements Analysis")

h2("2.1 Stakeholders and Users")
para(
    "The **shop owner/administrator** is the primary stakeholder. The owner manages users, products, "
    "suppliers and settings, and needs reports that answer commercial questions. The **staff member or "
    "cashier** performs day-to-day stock receiving and billing but must not reach administrative pages. "
    "**Customers** are represented as records on invoices; they do not log in to this version. The "
    "**developer/marker** is a secondary stakeholder: the system must be runnable, testable, documented "
    "and explainable in a viva."
)

h2("2.2 Functional Requirements")
fr_rows = [
    ["FR-01", "Users can log in and out; passwords are hashed with bcrypt.", "Auth"],
    ["FR-02", "Admin can create users and change roles or active state.", "Auth"],
    ["FR-03", "Staff cannot reach admin-only pages (server returns 403).", "Auth"],
    ["FR-04", "CRUD products with unique SKU, price, cost, stock and reorder level.", "Products"],
    ["FR-05", "Manage categories and suppliers.", "Products"],
    ["FR-06", "Receive stock against a supplier.", "Inventory"],
    ["FR-07", "Adjust stock manually with a reason.", "Inventory"],
    ["FR-08", "Record every stock change as an auditable movement.", "Inventory"],
    ["FR-09", "CRUD customers with name/phone/email search.", "Customers"],
    ["FR-10", "Create an invoice from a cart of products.", "Sales"],
    ["FR-11", "Reject a sale if stock is insufficient; roll back the transaction.", "Sales"],
    ["FR-12", "Apply none, percentage, flat or seasonal discounts.", "Sales"],
    ["FR-13", "Apply a configurable VAT rate (default 5%).", "Sales"],
    ["FR-14", "Mark invoices paid or void; void restores stock.", "Sales"],
    ["FR-15", "Dashboard KPIs and recent activity.", "Reports"],
    ["FR-16", "Revenue over time, top products, sales by category, low stock.", "Reports"],
    ["FR-17", "Low-stock notifications generated from domain events.", "Reports/Events"],
    ["FR-18", "Documented JSON API with interactive OpenAPI documentation.", "API"],
]
table(["ID", "Requirement", "Module"], fr_rows, widths=[0.6, 4.55, 1.12],
      font_size=8.5, align_center_cols={0})

h2("2.3 Non-Functional Requirements")
nfr_rows = [
    ["NFR-1", "Correctness of money", "Integer cents everywhere; half-up rounding via Decimal."],
    ["NFR-2", "Security", "bcrypt hashes; signed HttpOnly session cookie; server-side role checks."],
    ["NFR-3", "Testability", "Layered services; repository fakes; in-memory SQLite fixture."],
    ["NFR-4", "Extensibility", "Strategy for discounts; Factory for documents; Repository for queries."],
    ["NFR-5", "Usability", "Responsive Tailwind UI with inline validation and clear feedback."],
    ["NFR-6", "Maintainability", "ruff-clean, typed code, single-responsibility modules."],
    ["NFR-7", "Portability", "Pure Python and SQLite; runs on Windows, macOS and Linux."],
    ["NFR-8", "Observability", "Domain events plus a stock-movement audit trail."],
]
table(["ID", "Quality attribute", "How the design meets it"], nfr_rows,
      widths=[0.6, 1.5, 4.17], font_size=8.5, align_center_cols={0})

h2("2.4 User Stories")
for item in [
    "*As a shopkeeper,* I want to add a product with a price and stock so that I can sell it.",
    "*As a shopkeeper,* I want to be warned when stock is low so that I can reorder in time.",
    "*As a cashier,* I want to build an invoice and apply a discount so that billing is fast and consistent.",
    "*As an owner,* I want daily revenue and best sellers so that I know what to stock.",
    "*As an administrator,* I want to disable a staff account so that access can be revoked immediately.",
    "*As a developer,* I want a documented API so that another client can reuse the same business rules.",
]:
    bullet(item)

h2("2.5 Use Cases")

para("**UC-01: Log in**", space_after=2)
para(
    "**Primary actor:** Admin or Staff. **Preconditions:** the application is running and an account exists. "
    "**Main flow:** (1) the user opens `/login`; (2) enters email and password; (3) the system verifies the "
    "bcrypt hash and active state; (4) on success it starts a signed session and redirects to the dashboard. "
    "**Alternative flow:** invalid credentials return HTTP 401 and the login page again; no session is "
    "created. **Postcondition:** protected pages are reachable only after successful validation. This "
    "behaviour is pinned by `test_bad_login_does_not_start_a_session`."
)

para("**UC-02: Create an invoice**", space_after=2)
para(
    "**Primary actor:** Staff or Admin. **Preconditions:** the user is logged in and at least one product "
    "has stock. **Main flow:** (1) the cashier selects products and quantities; (2) optionally chooses a "
    "customer and a discount; (3) the server re-reads prices, validates stock, prices each line through the "
    "Factory, asks the Strategy for the discount, computes 5% VAT and persists the invoice, items and stock "
    "movements in one transaction; (4) the invoice detail page is shown. **Alternative flow:** insufficient "
    "stock raises a domain error; nothing is written and the cashier sees a clear message. **Postcondition:** "
    "stock is reduced, the invoice is stored and `sale.completed` / `stock.low` events are published."
)

para("**UC-03: Receive stock**", space_after=2)
para(
    "**Primary actor:** Staff or Admin. **Preconditions:** the product and supplier exist. **Main flow:** "
    "(1) the user opens Inventory; (2) enters a quantity and optional note; (3) the system increases stock and "
    "writes a `receive` movement with the user and supplier. **Postcondition:** the stock level and audit "
    "history agree, and a low-stock notification can be resolved on the next refresh."
)

h2("2.6 Prototype and Interface Design")
para(
    "The interface is a server-rendered Jinja2 application styled with Tailwind CSS. A persistent sidebar "
    "groups the six modules; the dashboard summarises the shop at a glance. Forms are ordinary HTML forms, "
    "so the application works without a JavaScript framework. The only substantial client-side script is "
    "the sale cart, and it is a **preview**: the server remains the source of truth for prices, stock, "
    "discounts and tax."
)
figure_grid([
    (SHOTS / "01-login.png", "Figure 2.1a: Login page with demo accounts."),
    (SHOTS / "03-products.png", "Figure 2.1b: Product catalogue with stock badges and categories."),
    (SHOTS / "04-inventory.png", "Figure 2.2a: Inventory receiving, adjustment and movement log."),
    (SHOTS / "05-sale-new.png", "Figure 2.2b: New sale with a 10% discount applied."),
    (SHOTS / "06-sale-detail.png", "Figure 2.3a: Invoice totals (subtotal, discount, VAT, total)."),
    (SHOTS / "07-reports.png", "Figure 2.3b: Revenue, best sellers and category mix."),
    (SHOTS / "08-swagger.png", "Figure 2.4: OpenAPI/Swagger UI at /docs."),
])


# --------------------------------------------------------------------------- #
# 3. Development Process Model
# --------------------------------------------------------------------------- #
h1("3. Development Process Model")

h2("3.1 Selected Model: Incremental Delivery with Short Agile Iterations")
para(
    "I chose **incremental development organised as short (one-to-two-day) iterations**, with a thin "
    "vertical slice delivered each time. Each increment produced a demoable system: authentication and the "
    "shell first, then the catalogue, inventory, sales, customers/reports/API, and finally hardening. "
    "Requirements were only partly knowable at the start — the exact discount model, the VAT default and "
    "the role boundaries all changed after the first design — so pretending that a frozen specification "
    "existed would have been dishonest."
)

h2("3.2 Planned Increments")
table(
    ["Increment", "Main deliverables", "Evidence"],
    [
        ["1", "Project setup, database, authentication, sessions, base layout (walking skeleton).", "PR #1, #2"],
        ["2", "Products, categories, suppliers and search.", "PR #3"],
        ["3", "Stock receiving, adjustment, movements and low-stock events.", "PR #4, #5"],
        ["4", "Customers, cart, discounts, VAT, invoice paid/void and stock rollback.", "PR #6, #7"],
        ["5", "Dashboard, reports, JSON API and OpenAPI/Swagger.", "PR #8, #9"],
        ["6", "Application wiring, tests, CI, documentation, screenshots and releases.", "PR #10–#17"],
    ],
    widths=[0.7, 4.55, 1.02],
    font_size=9,
    align_center_cols={0},
)
para("", space_after=3)
figure(FIGS / "increments.png", "Figure 3.1: Incremental delivery plan with feedback from hardening.", width=6.2)

h2("3.3 Why This Model Was Suitable")
para(
    "Incremental delivery guaranteed a working demonstration after every iteration instead of a risky "
    "big-bang integration at the end. It also supported test-driven development: the service layer "
    "stabilised before the UI was built on top, and each slice could be verified independently. Finally, "
    "the feature-branch Git workflow mapped naturally onto iterations, which produced the required pull "
    "requests, reviews and conflict evidence."
)
para(
    "**Rejected alternative: Waterfall.** Waterfall assumes stable, fully specified requirements and "
    "delivers value only at the end. For a solo, time-boxed coursework prototype with evolving requirements, "
    "a late integration failure would leave nothing demoable and would produce weak evidence of iterative "
    "review. **Rejected alternative: ad-hoc big-bang coding.** It is fastest to start, but it leaves no "
    "traceable design, no review gate and no safe way to add the required patterns; it would fail the "
    "\"extensible\" and \"at least three patterns\" criteria."
)


# --------------------------------------------------------------------------- #
# 4. System Design and Architecture
# --------------------------------------------------------------------------- #
h1("4. System Design and Architecture")

h2("4.1 Technology Stack")
table(
    ["Technology", "Purpose"],
    [
        ["Python 3.13", "Implementation language for the application, tests and scripts."],
        ["FastAPI 0.115.6", "HTTP routing, dependency injection and automatic OpenAPI generation."],
        ["Jinja2", "Server-rendered HTML templates with a shared layout."],
        ["SQLAlchemy 2.0", "ORM models, sessions and transactional persistence."],
        ["SQLite", "Single-file relational database for local and demo use."],
        ["Pydantic 2", "Typed request/response schemas for forms and the JSON API."],
        ["pytest + pytest-cov", "Test-driven unit, service, API and web tests with coverage."],
        ["Selenium", "Headless-browser end-to-end smoke test of the real UI."],
        ["ruff + mypy", "Linting, formatting checks and static type checking."],
        ["GitHub Actions", "Continuous integration for every push and pull request."],
        ["OpenAPI 3 / Swagger UI", "The new tool: an interactive, generated API contract."],
    ],
    widths=[1.55, 4.72],
    font_size=9,
)

h2("4.2 High-Level Architecture")
para(
    "The application uses a layered architecture: **routers → services → repositories → SQLAlchemy → SQLite**. "
    "Routers never write SQL and never compute money; they translate HTTP into service calls and render "
    "templates. Services own business rules and raise domain errors. Repositories own all queries and return "
    "ORM objects. Cross-cutting reactions travel through an `EventBus` instead of direct imports."
)
figure(FIGS / "architecture.png", "Figure 4.1: Layered architecture and event flow.", width=6.2)
para("The rules that keep the layers clean are:", space_after=2)
for item in [
    "Routers never write SQL and never compute totals; they validate input and call services.",
    "Services never import routers or templates; they raise domain errors that the web layer maps to responses.",
    "Repositories encapsulate every query, so a test can substitute a fake without a database.",
    "Domain events (`sale.completed`, `stock.low`) are published through the bus and handled by observers.",
    "Money is formatted only at the presentation boundary; services exchange integer cents.",
]:
    bullet(item)

h2("4.3 Database Design")
para(
    "SQLite stores the data in a single file, which keeps the demo portable. The schema has ten tables: "
    "`user`, `category`, `supplier`, `product`, `customer`, `invoice`, `invoice_item`, `stock_movement`, "
    "`notification` and `setting`. Foreign keys connect products to categories and suppliers, invoices to "
    "customers/users, invoice items to invoices/products, and movements to products/users. Unique constraints "
    "protect the SKU and the invoice number. The entity-relationship diagram is shown below."
)
figure(FIGS / "er.png", "Figure 4.2: Entity-relationship diagram of the StockPilot database.", width=6.25)
para("The design enforces seven invariants:", space_after=2)
for item in [
    "**Money is integer cents** (`price_cents`, `total_cents`, …); formatting to ৳ happens only in the view layer.",
    "**Line total = unit price × quantity**, enforced by `DocumentFactory.make_line_item`.",
    "**Total = subtotal − discount + tax**, enforced in `SalesService.create_invoice`.",
    "**Stock never goes negative through a sale**; the transaction rolls back on `InsufficientStock`.",
    "**Every stock change is auditable** through a `StockMovement` row (sale, receive, adjust, void).",
    "**Void restores stock** and writes reversal movements instead of deleting history.",
    "**Discount is capped at the subtotal**, so the taxable amount cannot become negative.",
]:
    bullet(item)
para(
    "The most important decision is the first one. Storing decimals invites order-dependent rounding errors: "
    "two items at ৳199.99 with a percentage discount and 5% VAT produced totals that differed by one cent "
    "depending on operation order. Integer cents plus `Decimal(ROUND_HALF_UP)` made every result reproducible."
)

h2("4.4 Design Patterns")
para(
    "The brief requires at least three patterns from at least two categories, each with the problem it solves "
    "and one rejected alternative. StockPilot implements **five patterns across three categories**. Each one "
    "was added where change was already painful, not to satisfy a count."
)

h3("4.4.1 Singleton — Creational")
para(
    "**Where:** `app/db.py` (`Database.instance()`) and `app/events.py` (`EventBus.instance()`)."
)
para(
    "**Problem:** creating an engine per request would exhaust connections and break SQLite's threading "
    "guarantees; creating multiple event buses would split subscribers, so some notifications would silently "
    "never fire. The process needs exactly one engine and one bus."
)
para(
    "**Solution:** a lazily initialised, thread-safe singleton guarded by a lock, with `configure()` for tests "
    "and `reset()` for teardown. Services receive sessions from the singleton factory and never build engines."
)
para(
    "**Rejected alternative: global module variables initialised at import time.** Simpler, but hard to "
    "override in tests, impossible to reset between tests, and it eagerly opens connections for scripts that "
    "do not need them. The locked accessor is explicit and test-friendly. The trade-off is hidden global "
    "state, which is mitigated by injecting the `EventBus` into services."
)

h3("4.4.2 Factory — Creational")
para("**Where:** `app/patterns/factory.py` (`DocumentFactory`).")
para(
    "**Problem:** invoices, invoice items and stock movements have construction rules (positive quantity, "
    "non-negative price, line total = price × quantity, consistent movement metadata). If every route and "
    "service builds them inline, those rules drift."
)
para(
    "**Solution:** `DocumentFactory` exposes `make_line_item`, `make_invoice` and `make_stock_movement`. "
    "`make_line_item` returns an immutable `LineItemDraft` after validation, so pricing errors are caught "
    "before persistence."
)
para(
    "**Rejected alternative: constructors with validation inside the ORM models.** This couples construction "
    "rules to the persistence layer and makes the models heavier. The factory keeps validation explicit and "
    "the ORM models declarative."
)

h3("4.4.3 Repository — Structural")
para("**Where:** `app/patterns/repositories.py`.")
para(
    "**Problem:** services should express business rules, not SQL. Embedding queries in services makes them "
    "hard to unit-test and duplicates query logic across routes."
)
para(
    "**Solution:** a generic `BaseRepository[T]` with `get/add/list/count`, plus specialised repositories "
    "(`ProductRepository.search`, `InvoiceRepository.next_number`, `NotificationRepository.mark_all_read`, "
    "and others). Services depend on repositories, so a test can substitute a fake."
)
para(
    "**Rejected alternative: Active Record (models save themselves).** Convenient, but it spreads query "
    "knowledge across the domain and makes business logic impossible to test without a database. The "
    "repository boundary keeps SQL in one place."
)

h3("4.4.4 Observer — Behavioural")
para("**Where:** `app/events.py` and `app/observers.py`.")
para(
    "**Problem:** when a sale completes or stock drops low, several independent things should happen: log it, "
    "create a notification, and later perhaps send an email. If `SalesService` calls each of these directly, "
    "every new reaction edits core sales code and violates the Open/Closed Principle."
)
para(
    "**Solution:** services publish domain events (`sale.completed`, `stock.low`). Concrete observers subscribe "
    "at startup: `build_low_stock_handler` persists a `Notification`, and `build_sale_logger` writes a "
    "structured log line. Adding a new reaction means adding a subscriber, not touching sales logic."
)
para(
    "**Rejected alternative: direct method calls inside the service.** Simplest to trace, but it couples the "
    "sales transaction to notification persistence and logging, makes failures cascade, and forces edits for "
    "every new listener. The trade-off is that synchronous events can slow a request and can fail after "
    "commit; an asynchronous queue is documented as future work rather than pretended to exist."
)

h3("4.4.5 Strategy — Behavioural")
para("**Where:** `app/patterns/strategies.py`.")
para(
    "**Problem:** discounts come in several forms: none, percentage, flat amount and seasonal percentage. A "
    "naive `if kind == ...` chain in the sales service grows with every promotion and mixes policy with pricing."
)
para(
    "**Solution:** a `DiscountStrategy` interface with `NoDiscount`, `PercentageDiscount`, `FlatDiscount` and "
    "`SeasonalDiscount` (a subclass of percentage). `get_discount_strategy` maps the stored kind to an object. "
    "The sales service asks the strategy for a discount in cents and caps it at the subtotal."
)
para(
    "**Rejected alternative: a single function with a long `if/elif` chain.** It works initially, but it "
    "violates Open/Closed, duplicates rounding logic and is harder to test per rule. Strategy makes each rule "
    "a small, independently testable unit."
)

h3("4.4.6 Pattern Summary")
table(
    ["Pattern", "Category", "File", "Key benefit"],
    [
        ["Singleton", "Creational", "db.py, events.py", "One engine and one event bus per process."],
        ["Factory", "Creational", "patterns/factory.py", "Validated document construction."],
        ["Repository", "Structural", "patterns/repositories.py", "SQL isolated; services testable."],
        ["Observer", "Behavioural", "events.py, observers.py", "Decoupled reactions to domain events."],
        ["Strategy", "Behavioural", "patterns/strategies.py", "Extensible discount policy."],
    ],
    widths=[1.05, 1.05, 1.95, 2.22],
    font_size=8.8,
)

h2("4.5 UML Class Diagram")
para(
    "The class diagram shows the singleton accessors, the factory, the repository hierarchy, the discount "
    "strategy hierarchy and the services that coordinate them. The domain entities are kept declarative; "
    "the behaviour lives in services and patterns."
)
figure(FIGS / "uml.png", "Figure 4.3: UML class diagram of the main classes and relationships.", width=6.25)

h2("4.6 Key Interactions")
para(
    "Creating an invoice is the most important interaction because it touches stock, money, persistence and "
    "events in one request. The sequence diagram below shows the order: validate, price, discount, tax, "
    "persist, then publish events."
)
figure(FIGS / "sequence-invoice.png", "Figure 4.4: Sequence diagram for creating an invoice.", width=6.15)
para(
    "An invoice moves through a small lifecycle. A draft becomes `paid` when payment is recorded, or `void` "
    "when it is reversed. Voiding restores stock and writes reversal movements; nothing is deleted."
)
figure(FIGS / "invoice-state.png", "Figure 4.5: Invoice lifecycle (paid / unpaid / void).", width=5.4)
para(
    "Low-stock notifications are an observer concern. The inventory or sales service publishes `stock.low`; "
    "the subscriber persists a notification. The sales transaction does not know that notifications exist."
)
figure(FIGS / "sequence-low-stock.png", "Figure 4.6: Observer flow for low-stock notifications.", width=6.0)
para(
    "The observer design has a real cost. Because the bus is synchronous, the notification is written "
    "inside the same request that completes the sale, so a failure in the observer can surface after the "
    "business transaction has committed. I accepted that trade-off for a single-process prototype because "
    "it keeps the flow easy to trace, but it is exactly the seam where an asynchronous queue and an outbox "
    "would be added in a production system. Naming the cost is more honest than claiming the pattern is "
    "free."
)


# --------------------------------------------------------------------------- #
# 5. Implementation and Testing
# --------------------------------------------------------------------------- #
h1("5. Implementation and Testing")

h2("5.1 Implementation Overview")
para(
    "The application is organised into six functional modules plus a supporting JSON API. Each module has "
    "its own router, templates and service, and all modules share the repository and pattern infrastructure."
)
table(
    ["Module", "Main capabilities", "Key routes"],
    [
        ["1. Authentication & users", "Login/logout, bcrypt, sessions, roles, user administration.", "/login, /users"],
        ["2. Catalogue", "Products, categories, suppliers, search and stock badges.", "/products, /categories"],
        ["3. Inventory", "Receive, adjust, movement history, low-stock alerts.", "/inventory"],
        ["4. Customers", "Customer records and search.", "/customers"],
        ["5. Sales & invoicing", "Cart, discounts, VAT, paid/void, invoice detail.", "/sales, /sales/new"],
        ["6. Dashboard & reports", "KPIs, revenue trend, best sellers, category mix.", "/, /reports"],
        ["Supporting API", "JSON endpoints generated from the same services.", "/api/*, /docs"],
    ],
    widths=[1.55, 3.55, 1.17],
    font_size=8.8,
)
para("", space_after=3)
para(
    "Notable implementation decisions: the cart is **server-authoritative** (the browser posts only product "
    "IDs and quantities); invoice + items + stock movements commit atomically; voiding is a reversal rather "
    "than a delete; and low-stock notifications are an observer concern. These decisions keep money and stock "
    "rules in one place."
)

h2("5.2 Test-Driven Development")
para(
    "The service layer was written test-first using the Red–Green–Refactor cycle. For each rule — stock "
    "validation, discount math, VAT, void restoration, invoice numbering — a failing test was written before "
    "the implementation, then the minimum code was added to pass it, and finally the code was cleaned up while "
    "the suite stayed green. The most valuable example was the **insufficient-stock** test: writing it first "
    "exposed a missing transaction boundary that could leave a half-written invoice behind. The corrected "
    "design validates before mutation and commits once."
)

h2("5.3 Unit Tests and Mocks")
table(
    ["Test layer", "Files", "Purpose"],
    [
        ["Unit", "test_money_strategies.py, test_patterns.py", "Money parsing, strategies, factory, event bus."],
        ["Service/integration", "test_auth.py, test_catalog.py, test_inventory_sales.py, test_reports.py", "Business rules against in-memory SQLite."],
        ["API/contract", "test_api.py", "JSON endpoints and the OpenAPI schema."],
        ["Web/UI flow", "test_web.py", "Real HTML forms, sessions, roles and redirects."],
        ["End-to-end", "scripts/e2e_smoke.py", "Real browser: login → product → sale → logout."],
    ],
    widths=[1.15, 2.9, 2.22],
    font_size=8.5,
)
para("", space_after=3)
para(
    "`tests/conftest.py` provides a fresh in-memory SQLite database per test via "
    "`Database.configure(\"sqlite://\")`, seeds the default admin and settings, resets the `EventBus`, and "
    "overrides the `get_db` dependency. External boundaries are mocked or injected rather than hit for real: "
    "services accept a `bus=` parameter so tests can subscribe fakes; repository objects can be replaced by "
    "fakes; and Selenium is isolated in a separate script and CI job so the fast suite never depends on a "
    "browser. There is no real email or payment integration, by design."
)

h2("5.4 Test Results and Coverage")
para(
    "The final suite contains **140 automated tests in eight test modules**, all passing. Coverage is measured "
    "by `pytest-cov` and gated in CI at 85% statement coverage."
)
table(
    ["Metric", "Result", "Target"],
    [
        ["Automated tests", "140 passed", "—"],
        ["Statement coverage", "94% (1,350 of 1,431 statements)", "≥ 85%"],
        ["Branch coverage", "92% (178 of 194 branches)", "≥ 70%"],
        ["Lint", "ruff: all checks passed", "clean"],
        ["Static types", "mypy: no issues in 36 source files", "clean"],
        ["End-to-end smoke", "Selenium: PASSED", "passes"],
    ],
    widths=[1.55, 3.55, 1.17],
    font_size=9,
)
para("", space_after=2)
para("Recorded coverage summary:", space_after=2)
code_block(
    "Name                                   Stmts   Miss Branch BrPart  Cover\n"
    "-----------------------------------------------------------------------\n"
    "TOTAL                                   1431     81    194     16    94%"
)
para(
    "The highest-coverage areas are the services (catalog and inventory 100%, sales 97%), the strategies and "
    "factory (100%), the JSON API (100%) and the domain models. The lowest modules are UI routers whose error "
    "branches are difficult to trigger through valid forms; their core paths are covered by `test_web.py`. "
    "Coverage is presented as evidence with boundaries, not as proof of correctness: real payment settlement, "
    "Tailwind CDN availability and load behaviour are deliberately not tested."
)

h2("5.5 GUI / End-to-End Testing")
para(
    "A Selenium smoke test drives a real headless Chrome against a throw-away seeded database. It performs "
    "login → dashboard → add product → create an invoice → verify the invoice page → logout, and it runs as a "
    "separate CI job. It is deliberately a smoke test rather than a full regression suite: its job is to prove "
    "that the whole stack works through a browser."
)
para(
    "The test initially failed with unhelpful stack traces. The cause was a test-design bug: the selector "
    "`button[type=submit]` matched the **sidebar logout button** (the first submit button in the DOM) instead "
    "of the product form. Scoping the selector to `form[action='/products']` fixed the failure. That lesson — "
    "a \"browser bug\" that is really a test-design bug — is recorded in the learning log."
)

h2("5.6 Build and Code Quality Checks")
para(
    "The project is pure Python, so there is no separate production build. Quality is enforced by `ruff` "
    "(lint and import order), `mypy` (static types) and the coverage gate, all executed locally and in CI. "
    "The final local run reported ruff clean, mypy clean across 36 source files, and 140 passing tests. "
    "GitHub Actions repeats the same checks on every push and pull request, plus the separate Selenium job."
)


# --------------------------------------------------------------------------- #
# 6. Configuration Management and Git Workflow
# --------------------------------------------------------------------------- #
h1("6. Configuration Management and Git Workflow")

h2("6.1 Repository")
para(
    "The project is maintained in a public GitHub repository: "
    "**https://github.com/redoanahmed99/stockpilot**. It contains the application, tests, scripts, diagrams, "
    "screenshots and documentation. The default branch is `main`; integration happens on `develop`; features "
    "are developed on short-lived branches. Two annotated application releases are published, `v1.0.0` and "
    "`v1.0.1`; this report itself ships in the documentation release `v1.0.2`."
)

h2("6.2 Branching and Pull Requests")
para(
    "Branch names follow a consistent convention: `feature/<scope>`, `docs/<scope>` and `chore/<scope>`. "
    "Commit messages follow Conventional Commits (`feat:`, `fix:`, `test:`, `docs:`, `ci:`, `merge:`). Every "
    "change reached `develop` through a pull request with a description, test evidence and a review thread. "
    "There are 17 merged project pull requests, plus the `docs/lab-report` pull request that delivers this "
    "report; representative PRs are listed below and the project index is in the appendix."
)
table(
    ["PR", "Title", "Branch"],
    [
        ["#1", "feat(data): ORM model and repository layer", "feature/data-model"],
        ["#2", "feat(auth): sessions and role-based access", "feature/auth-sessions"],
        ["#4", "feat(patterns): factory, strategy and observer infrastructure", "feature/patterns-events"],
        ["#5", "feat(inventory): stock movements and low-stock alerts", "feature/inventory"],
        ["#7", "feat(sales): invoicing with discounts, VAT and stock rollback", "feature/sales-invoicing"],
        ["#8", "feat(reports): dashboard and sales reporting", "feature/reports-dashboard"],
        ["#10", "feat(app): wire the application and add end-to-end web tests", "feature/app-wiring"],
        ["#11", "ci: lint, coverage gate and Selenium smoke test", "chore/ci-tooling"],
        ["#14", "docs: reword tagline (B) — merge conflict resolved", "docs/tagline-b"],
    ],
    widths=[0.5, 4.05, 1.72],
    font_size=8.3,
    align_center_cols={0},
)
para("", space_after=2)
para(
    "CI must be green before a release PR is merged into `main`. Feature PRs were merged into `develop` using "
    "squash or merge commits; the two release PRs (#15 and #17) used merge commits so the integration history "
    "is preserved."
)

h2("6.3 Accepted Review: PR #10")
para(
    "On **PR #10** (*feat(app): wire the application and add end-to-end web tests*), the reviewer noted that "
    "the login route correctly returned HTTP 401 on bad credentials, but that nothing proved a failed attempt "
    "left the user unauthenticated. The reviewer asked for an explicit assertion that the dashboard still "
    "redirects to `/login` after a wrong password."
)
para(
    "The suggestion was accepted. I added `test_bad_login_does_not_start_a_session` in `tests/test_web.py`, "
    "which re-requests `/` after a wrong password and asserts a 303 redirect to `/login`. The test was run "
    "locally (`pytest tests/test_web.py -k bad_login`), the change was committed as `2418342`, the author "
    "replied with the evidence, and the thread was resolved before the PR was merged. The review is recorded "
    "as a GitHub `COMMENTED` review because GitHub does not allow an author to formally approve their own PR "
    "(see §6.8)."
)
figure(SHOTS / "10a-pr10-accepted.png",
       "Figure 6.1: Accepted review on PR #10 — reviewer request, author response and resolution.", width=6.0)

h2("6.4 Rejected / Revised Review: PR #8")
para(
    "On **PR #8** (*feat(reports): dashboard and sales reporting*), the reviewer suggested computing revenue "
    "in the template with JavaScript from raw invoices. The proposal would have removed a service class and "
    "made the route thinner."
)
para(
    "I rejected the suggestion with a technical reason: the brief requires server-side business logic and "
    "testable reporting. Moving aggregation into the template would make it untestable, duplicate the revenue "
    "rules, and prevent the JSON API from reusing the same calculations. The discussion ended with a revised "
    "change rather than a code rewrite: I added a boundary docstring to `ReportService` explaining why "
    "aggregation belongs on the server (commit `f60d318`), and the PR was merged as-is. This is recorded as a "
    "rejected/revised review because the reviewer's proposal was not adopted, but the code was clarified in "
    "response to the discussion."
)
figure(SHOTS / "10b-pr8-rejected.png",
       "Figure 6.2: Rejected/revised review on PR #8 — the suggestion and the author's reasoning.", width=6.0)

h2("6.5 Merge Conflict Demonstration and Resolution")
para(
    "A **real merge conflict** occurred on PR #14. Two documentation branches changed the same tagline line in "
    "`README.md`: `docs/tagline-a` used *\"made simple\"* and `docs/tagline-b` used *\"for small shops\"*. When "
    "the second branch was merged, Git reported a content conflict in `README.md`."
)
para(
    "The conflict was resolved locally by combining both intents into one sentence: *\"Inventory & billing for "
    "small shops, made simple\"*. The resolved file was staged and committed as merge commit **`803feee`**, "
    "with an explicit message: *\"merge: resolve README tagline conflict (keep combined wording)\"*. PR #14 "
    "was then merged into `develop` as **`936a327`**. The conflict, the resolution commit and the final wording "
    "are all inspectable in the repository history."
)
figure(SHOTS / "11-merge-conflict.png",
       "Figure 6.3: Merge-conflict resolution note on PR #14.", width=6.0)

h2("6.6 Meaningful Commits")
para(
    "The history uses descriptive, scoped commit messages so each change is understandable without opening the "
    "diff. Examples include `feat(sales): invoicing with discounts, VAT and stock rollback`, "
    "`test(web): pin failed-login session behaviour`, `docs(reports): document the aggregation boundary`, and "
    "`ci: lint, coverage gate and Selenium smoke test`. Merge and release commits are also explicit "
    "(`merge: resolve README tagline conflict`, `release: StockPilot v1.0.0`). The history on `main` "
    "includes both release merges and remains readable as a sequence of scoped changes."
)

h2("6.7 Releases")
para(
    "Two annotated releases are published. **v1.0.0** promotes the completed, CI-green `develop` branch to "
    "`main` and describes the modules, patterns, coverage, OpenAPI tool and Git evidence. **v1.0.1** adds the "
    "eight captured application screenshots and the reproducible capture script. Both releases have detailed "
    "notes and point to the same verified `main` history. A third release, **v1.0.2**, packages this report, "
    "the rendered diagrams and the GitHub evidence captures."
)
figure(SHOTS / "12-releases.png",
       "Figure 6.4: GitHub releases v1.0.1 and v1.0.0.", width=6.0)

h2("6.8 Peer Review Limitation and Disclosure")
callout(
    "**Honest limitation.** No second student account was available to perform an independent review. GitHub "
    "does not allow an author to formally approve their own pull request, so the two review threads are "
    "recorded as `COMMENTED` reviews from the repository owner, with author replies and explicit resolution "
    "notes. They are real GitHub objects and can be inspected, but they are self-review, not independent peer "
    "review. If the course requires a second identity, a classmate must add formal `APPROVED` / "
    "`CHANGES_REQUESTED` reviews."
)
para(
    "At the student's explicit request, the final Git workflow — branching, commits, pull requests, the two "
    "review threads, the merge-conflict resolution and the releases — was executed with AI assistance. The "
    "student chose the workflow and the review scenarios and must be able to walk through the branch graph, "
    "PR #8/#10 and commit `803feee` in the viva. This disclosure is kept so the submission is not "
    "misrepresented as unaided work. If the course requires the Git evidence to be typed personally, the steps "
    "in `docs/GIT_WORKFLOW.md` can be re-run from a fork."
)


# --------------------------------------------------------------------------- #
# 7. New tool
# --------------------------------------------------------------------------- #
h1("7. Additional Tool / Technique: OpenAPI and Swagger UI")

h2("7.1 Reason for Selection")
para(
    "**OpenAPI 3 with Swagger UI** was selected as the new tool because it is distinct from the techniques "
    "practised in the sessional (Selenium, CI and Git). It is an API description standard with an interactive "
    "client, not a testing library or a version-control system. A machine-readable contract makes endpoints, "
    "request bodies and response schemas easier to inspect, and it keeps the documentation aligned with the "
    "implementation because FastAPI generates it from the same route signatures and Pydantic models."
)

h2("7.2 Alternative Considered")
para(
    "The alternative was to document the endpoints only in ordinary text or code comments. That is simple, "
    "but it becomes inconsistent as the API changes and cannot be executed. OpenAPI provides a structured "
    "specification that Swagger UI renders as an interactive page, and the raw document remains available for "
    "tooling. The trade-off is a small amount of schema maintenance, which is largely removed by generating "
    "the document from typed models."
)

h2("7.3 Actual Use")
para(
    "The application serves `/docs` (Swagger UI), `/redoc` (ReDoc) and `/openapi.json` (the raw contract). "
    "The JSON endpoints reuse the browser session, so an authenticated user can click **Try it out** and "
    "execute calls live. `test_api.py::TestApi::test_openapi_document` asserts the schema title and that "
    "`/api/products` and `/api/invoices` appear in `paths`. The Settings page links to all three documentation "
    "URLs."
)
table(
    ["Method", "Endpoint", "Purpose"],
    [
        ["GET", "/api/health", "Service health check."],
        ["GET", "/api/products", "List the product catalogue."],
        ["GET", "/api/products/{id}", "Fetch one product."],
        ["GET", "/api/customers", "List customers."],
        ["GET", "/api/invoices", "List invoices."],
        ["GET", "/api/invoices/{id}", "Fetch one invoice with totals and lines."],
        ["POST", "/api/invoices", "Create an invoice through the same service layer."],
        ["GET", "/api/reports/summary", "Dashboard totals."],
        ["GET", "/api/reports/top-products", "Best-selling products."],
    ],
    widths=[0.72, 2.1, 3.45],
    font_size=8.8,
    align_center_cols={0},
)
para("", space_after=3)
figure(SHOTS / "08-swagger.png",
       "Figure 7.1: OpenAPI 3 contract rendered by Swagger UI at /docs.", width=6.05)
para(
    "The generated document is not decoration: it is produced from the same Pydantic models that validate "
    "requests, so a schema change appears in `/openapi.json` immediately. This is why the contract can be "
    "trusted as documentation, unlike a hand-written endpoint list that drifts from the code."
)
para(
    "**Limitation.** The document describes endpoints, payloads and response codes, but it does not express "
    "the role rules that protect the HTML pages; those remain enforced in the session dependency and are "
    "tested separately. The Settings page links to `/docs`, `/redoc` and `/openapi.json`, so the marker can "
    "inspect the contract during the viva without reading the source."
)


# --------------------------------------------------------------------------- #
# 8. CI
# --------------------------------------------------------------------------- #
h1("8. Continuous Integration")

para(
    "GitHub Actions is configured in `.github/workflows/ci.yml` to run on every push and pull request. The "
    "workflow has two parallel jobs. The **quality** job installs the pinned dependencies, runs `ruff`, runs "
    "`mypy`, executes the 140-test suite with coverage, and enforces the 85% statement-coverage gate. The "
    "**Selenium** job installs Chrome and runs the browser smoke test against a throw-away SQLite database."
)
para(
    "The pipeline is green on `main` for the v1.0.1 release commit (`0720554`). The two jobs typically take "
    "about two minutes (quality) and one minute (Selenium). The CI run is shown below; the two job names are "
    "`Lint, type-check and unit tests` and `Selenium smoke test`."
)
figure(SHOTS / "09-ci.png", "Figure 8.1: Green CI run on main, with both jobs successful.", width=6.0)
para(
    "Continuous integration is part of the deliverable rather than an afterthought: it makes the test evidence "
    "reproducible and prevents a change from reaching `develop` or `main` while the suite is red."
)


# --------------------------------------------------------------------------- #
# 9. AI statement
# --------------------------------------------------------------------------- #
h1("9. AI Tool Usage Statement")

para(
    "AI tools were used as supporting resources during the development of this project. I used an AI coding "
    "assistant to scaffold boilerplate, draft and improve documentation, suggest test cases, and help "
    "troubleshoot development issues. It was also used as a review aid to spot edge cases such as discount "
    "capping and void stock restoration."
)
para(
    "AI-generated suggestions were not accepted without verification. Every generated file was read, run and "
    "edited; the test suite was executed locally; failures were diagnosed and fixed. Design decisions — two "
    "roles, integer-cent money, four discount strategies, paid/unpaid/void invoices, and SQLite for a "
    "single-shop prototype — were made deliberately and are documented with their rationale."
)
para(
    "**Git/GitHub execution disclosure.** At my explicit request, the final Git workflow (branching, commits, "
    "pull requests, the two review threads, the merge-conflict resolution and the v1.0.0/v1.0.1 releases) was "
    "executed with AI assistance. The workflow and review scenarios were chosen by me, and the history is "
    "real and inspectable. I am responsible for understanding and explaining the branch graph, the review "
    "decisions and the conflict resolution during the viva. If the course requires the Git evidence to be "
    "typed personally, the documented steps in `docs/GIT_WORKFLOW.md` can be re-run from a fork."
)
para(
    "**Integrity note.** AI was not used to fabricate commit history. Every commit, branch, pull request, "
    "review thread and merge in the repository is an actual GitHub object. Where the work is self-reviewed or "
    "AI-assisted, the report says so explicitly rather than presenting it as unaided peer work."
)


# --------------------------------------------------------------------------- #
# 10. Learning log
# --------------------------------------------------------------------------- #
h1("10. Learning Log")

table(
    ["Week", "Activity", "What I learned"],
    [
        ["1", "Requirements, scope and process", "Naming non-goals prevented scope creep. Writing requirements revealed enough unknowns to reject Waterfall."],
        ["2", "Architecture and money", "Integer cents plus Decimal rounding removed a class of billing bugs. Moving SQL into repositories made service tests readable."],
        ["3", "Design patterns", "Patterns earn their place only where change already hurts. Observer was the most interesting and the most dangerous trade-off."],
        ["4", "TDD and invariants", "Writing the insufficient-stock test first exposed a missing transaction boundary. Voiding became a reversal, not a delete."],
        ["5", "UI, API and OpenAPI", "The cart must be server-authoritative. Typed schemas keep the OpenAPI contract honest."],
        ["6", "Selenium and CI", "A \"browser bug\" was a test-design bug: the selector matched the sidebar logout button. Coverage is evidence with boundaries."],
        ["7", "Documentation and viva", "Explaining the design exposed weak spots. If I cannot explain a piece, it is not finished."],
    ],
    widths=[0.45, 1.7, 4.12],
    font_size=8.6,
    align_center_cols={0},
)
para("", space_after=4)
para("**Skills gained through the project:**", space_after=2)
for item in [
    "Designing layered Python web applications with FastAPI, SQLAlchemy and Jinja2.",
    "Modelling money safely and enforcing business invariants in one place.",
    "Applying and, more importantly, justifying design patterns with rejected alternatives.",
    "Writing test-first service code with fixtures, fakes, mocks and measured coverage.",
    "Automating a real browser flow with Selenium and wiring it into CI.",
    "Creating feature branches, pull requests, reviews, a real merge conflict and releases.",
    "Documenting and defending an API with OpenAPI/Swagger and a design document.",
]:
    bullet(item)

para("**What I would do differently.** Add an asynchronous event queue from day one, use a migration tool "
     "(Alembic) instead of `create_all`, write the Selenium test alongside the first UI slice, add pagination "
     "before the data grows, and obtain an independent reviewer for the pull requests.", size=10.5)


# --------------------------------------------------------------------------- #
# 11. Reflection
# --------------------------------------------------------------------------- #
h1("11. Reflection Essay")

para(
    "Before this project, I thought of \"finishing\" software as the moment the features ran. StockPilot "
    "changed that definition. The app was usable within the first iteration — I could log in, add a product, "
    "and make a sale — yet almost every real lesson came afterwards, while making the system defensible. This "
    "essay reflects on that shift from working code to engineered code."
)
para(
    "The first turning point was money. My instinct was to store prices as decimals, because that is how "
    "shopkeepers speak. Writing the discount and VAT tests first forced me to confront rounding: two items at "
    "৳199.99 with a percentage discount and 5% VAT produced cents that disagreed depending on operation order. "
    "Moving all money to integer cents and rounding with `Decimal(ROUND_HALF_UP)` removed an entire category "
    "of bugs, and it taught me that the data model is a design decision, not a storage detail. Once cents were "
    "the truth, the templates and API became simple views over a reliable core."
)
para(
    "The second lesson was about invariants. Stock is the heart of this domain, and a sale is not \"create an "
    "invoice\" — it is a transaction that must validate stock, price lines, apply a discount, compute tax, "
    "persist, and move stock atomically. Writing the insufficient-stock test before the implementation exposed "
    "how easy it is to leave a half-written invoice behind. That single test changed the shape of the service: "
    "one commit boundary, validation before mutation, and a clear rollback path. Voiding follows the same "
    "philosophy — it restores stock and writes reversal movements instead of deleting history. I stopped asking "
    "\"does it save?\" and started asking \"what must always be true?\"."
)
para(
    "Design patterns were the third turning point, but not for the reason I expected. I did not add patterns "
    "to satisfy the brief; I added them where change was already painful. Discounts began as an `if/elif` chain "
    "and grew every time I imagined a promotion, so the Strategy pattern gave each rule a name and a test. "
    "Document construction was duplicated between the service and the seed script until the Factory centralised "
    "validation. Queries were leaking into services until repositories gave SQL a home. The Observer pattern "
    "was the most intellectually interesting: publishing `stock.low` let notifications attach without the sales "
    "code knowing they exist, but it also revealed a trade-off — synchronous events can slow a request and fail "
    "after commit. Documenting that trade-off honestly felt more mature than pretending the pattern had no cost."
)
para(
    "Two smaller moments mattered just as much. The first was the Selenium smoke test. It failed repeatedly, "
    "and the stack traces were unhelpful, until I realised the script was clicking the sidebar's logout button "
    "because it was the first submit button in the DOM. Scoping the selector to the form fixed the \"browser "
    "bug\" that was really a test-design bug. The second was coverage. Seeing 94% was satisfying, but the "
    "coverage report also showed which UI error paths were still dark. I learned to present coverage as "
    "evidence with boundaries, not as proof of quality."
)
para(
    "Using an AI assistant accelerated scaffolding and documentation, but it also raised the bar for "
    "understanding. I had to read, run, and edit every generated line, and I deliberately kept decisions I "
    "could defend: two roles, integer cents, four discount strategies, paid/unpaid/void invoices, and SQLite "
    "for a single-shop prototype. The disclosure matters because the viva is not about who typed the "
    "characters; it is about whether I can explain why they are there."
)
para(
    "If I rebuilt StockPilot, I would start with the event bus asynchronous from day one, add a proper "
    "migration tool instead of `create_all`, and write the Selenium test alongside the first UI slice rather "
    "than at the end. But I would keep the core lesson unchanged: good software is not the code that runs "
    "today; it is the code whose invariants, seams, and trade-offs you can explain tomorrow."
)
para("(Word count: approximately 650 words.)", size=9, italic=True, color=GREY,
     align=WD_ALIGN_PARAGRAPH.RIGHT)


# --------------------------------------------------------------------------- #
# 12. Conclusion
# --------------------------------------------------------------------------- #
h1("12. Conclusion and Future Improvements")

para(
    "StockPilot meets the brief. It covers the full SDLC, implements six functional modules with persistent "
    "storage, uses five design patterns across three categories (each with a problem statement and a rejected "
    "alternative), is developed test-first with mocked external boundaries and measured coverage, uses a real "
    "feature-branch/pull-request/review/conflict Git workflow, and introduces OpenAPI/Swagger as a new tool. "
    "The most valuable outcome is not the feature list but the discipline: money and stock invariants are "
    "enforced in one place, change is absorbed by seams (Strategy, Repository, Observer), and the system can "
    "be demonstrated and defended end to end."
)
para(
    "Future improvements are clear. Add an asynchronous event queue and an outbox so notifications cannot be "
    "lost after commit. Replace `create_all` with Alembic migrations. Add pagination and filtering to product "
    "and invoice lists. Extend role-based access control and add audit logging for administrative changes. "
    "Broaden the test suite, especially UI error branches and concurrency, and obtain an independent reviewer "
    "for pull requests. Finally, introduce real payment and email integrations behind the seams that already "
    "exist, rather than scattering them through the domain."
)


# --------------------------------------------------------------------------- #
# 13. References
# --------------------------------------------------------------------------- #
h1("13. References")
references = [
    "Gamma, E., Helm, R., Johnson, R., & Vlissides, J. (1994). *Design Patterns: Elements of Reusable "
    "Object-Oriented Software*. Addison-Wesley.",
    "Fowler, M. (2002). *Patterns of Enterprise Application Architecture*. Addison-Wesley.",
    "Beck, K. (2002). *Test-Driven Development: By Example*. Addison-Wesley.",
    "Sommerville, I. (2016). *Software Engineering* (10th ed.). Pearson.",
    "FastAPI documentation. https://fastapi.tiangolo.com/",
    "SQLAlchemy 2.0 documentation. https://docs.sqlalchemy.org/",
    "OpenAPI Specification 3.1. https://spec.openapis.org/oas/latest.html",
    "pytest documentation. https://docs.pytest.org/",
    "Selenium documentation. https://www.selenium.dev/documentation/",
    "Git documentation. https://git-scm.com/doc",
    "GitHub Actions documentation. https://docs.github.com/actions",
    "Conventional Commits. https://www.conventionalcommits.org/",
]
for idx, ref in enumerate(references, 1):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Inches(0.3)
    p.paragraph_format.first_line_indent = Inches(-0.3)
    p.paragraph_format.space_after = Pt(4)
    add_rich(p, f"[{idx}]  {ref}", size=9.5)


# --------------------------------------------------------------------------- #
# 14. Appendix
# --------------------------------------------------------------------------- #
h1("14. Appendix: Evidence Checklist and Quick Reference")

h2("14.1 Submission Evidence Checklist")
for item in [
    "Public repository with a clear README: https://github.com/redoanahmed99/stockpilot",
    "Consistent branch naming: feature/*, docs/* and chore/* (short-lived branches).",
    "17 project pull requests, each with a description and test evidence.",
    "Accepted review: PR #10 (failed-login session test), commit 2418342.",
    "Rejected/revised review: PR #8 (server-side reporting kept), commit f60d318.",
    "Real merge conflict and resolution: PR #14, merge commit 803feee.",
    "Meaningful Conventional Commits and annotated releases (v1.0.0, v1.0.1, documentation release v1.0.2).",
    "140 passing tests; 94% statement / 92% branch coverage; ruff and mypy clean.",
    "Green GitHub Actions run on main (quality + Selenium jobs): Figure 8.1.",
    "OpenAPI/Swagger documentation at /docs, /redoc and /openapi.json.",
    "Application screenshots in docs/screenshots and diagrams in docs/figures.",
    "Report, learning log, reflection essay and viva pack included in docs/.",
    "AI use and Git-execution assistance disclosed in §9 and in the README.",
]:
    bullet(item, size=10)
para(
    "**Manual items still recommended before submission:** capture the repository's own Actions/PR pages if "
    "the marker requires fresh screenshots (the committed ones are real captures), rehearse the live demo, and "
    "have an answer ready for every design decision in the viva.",
    size=10,
)

h2("14.2 Demo Accounts and How to Run")
code_block(
    "cd stockpilot\n"
    ".\\\\.venv\\\\Scripts\\\\Activate.ps1\n"
    "python seed.py --reset\n"
    "python run.py\n\n"
    "Admin: admin@stockpilot.local / Admin@123\n"
    "Staff: staff@stockpilot.local / Staff@123"
)
para(
    "The application then runs at http://127.0.0.1:8000, with interactive API documentation at "
    "http://127.0.0.1:8000/docs. The test suite and the screenshot scripts are documented in the README.",
    size=10,
)

h2("14.3 Project Pull-Request Index")
pr_rows = [
    ["#1", "feat(data): ORM model and repository layer", "feature/data-model", "69b8b03"],
    ["#2", "feat(auth): sessions and role-based access", "feature/auth-sessions", "434b6c8"],
    ["#3", "feat(catalog): products and categories", "feature/catalog", "a7f21af"],
    ["#4", "feat(patterns): factory, strategy and observer infrastructure", "feature/patterns-events", "d35fffe"],
    ["#5", "feat(inventory): stock movements and low-stock alerts", "feature/inventory", "c604eef"],
    ["#6", "feat(customers): customer records", "feature/customers", "71ee892"],
    ["#7", "feat(sales): invoicing with discounts, VAT and stock rollback", "feature/sales-invoicing", "04cb262"],
    ["#8", "feat(reports): dashboard and sales reporting", "feature/reports-dashboard", "007842a"],
    ["#9", "feat(api): documented JSON API via OpenAPI", "feature/openapi-api", "9d9714a"],
    ["#10", "feat(app): wire the application and add end-to-end web tests", "feature/app-wiring", "db363d7"],
    ["#11", "ci: lint, coverage gate and Selenium smoke test", "chore/ci-tooling", "fd14220"],
    ["#12", "docs: submission report, reflection, viva pack and README", "docs/submission", "508bbc9"],
    ["#13", "docs: reword tagline (A)", "docs/tagline-a", "bbacd11"],
    ["#14", "docs: reword tagline (B) — conflict resolved in 803feee", "docs/tagline-b", "936a327"],
    ["#15", "release: StockPilot v1.0.0", "develop → main", "2d14d9d"],
    ["#16", "docs(screenshots): captured application screens and capture script", "docs/screenshots", "d70df4f"],
    ["#17", "release: StockPilot v1.0.1 (screenshots)", "develop → main", "0720554"],
]
table(["PR", "Title", "Branch", "Merge"], pr_rows, widths=[0.45, 3.65, 1.65, 0.52],
      font_size=7.8, align_center_cols={0, 3})
para(
    "PR #1–#17 delivered the application through v1.0.1. This report, its diagrams and the GitHub evidence "
    "captures are added in the `docs/lab-report` pull request and published as v1.0.2; that final docs PR is "
    "not part of the application-delivery index above.",
    size=9,
)

h2("14.4 Viva Quick Reference")
table(
    ["Pattern", "Problem it solves", "Rejected alternative"],
    [
        ["Singleton", "One database engine and one event bus per process; test hooks.", "Import-time global variables."],
        ["Factory", "Validated construction of invoices, lines and movements.", "Validation inside ORM constructors."],
        ["Repository", "Keeps SQL out of services; makes business logic testable.", "Active Record models."],
        ["Observer", "Decouples notifications/logging from the sales transaction.", "Direct calls from SalesService."],
        ["Strategy", "Extensible discount policy without an if/elif chain.", "A single long if/elif function."],
    ],
    widths=[0.95, 3.2, 2.12],
    font_size=8.3,
)
para("", space_after=4)
para(
    "**Repository:** https://github.com/redoanahmed99/stockpilot  \n"
    "**Releases:** https://github.com/redoanahmed99/stockpilot/releases  \n"
    "**Pull requests:** https://github.com/redoanahmed99/stockpilot/pulls?q=is%3Apr",
    size=9.5,
)

expected = [title for _, title in TOC_ENTRIES]
if HEADINGS != expected:
    missing = [h for h in HEADINGS if h not in expected]
    extra = [h for h in expected if h not in HEADINGS]
    raise SystemExit(f"TOC out of sync. missing={missing} extra={extra}")
missing_pages = [t for t in expected if t not in TOC_PAGES]
if missing_pages:
    print(f"[report] {len(missing_pages)} TOC page(s) unresolved (pass 1)")

out_docx = OUT / "StockPilot_Lab_Report.docx"
doc.save(out_docx)
print(f"[report] wrote {out_docx}")
