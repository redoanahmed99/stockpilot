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
CONTENT_WIDTH = 6.47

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


def para(text: str = "", size: float = 10.5, align=None, space_after: float = 4,
         space_before: float = 0, first_line: float | None = None,
         color: RGBColor | None = None, bold: bool = False,
         italic: bool = False, keep_next: bool = False) -> object:
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_after = Pt(space_after)
    pf.space_before = Pt(space_before)
    pf.line_spacing = 1.08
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


def h1(text: str, new_page: bool = False) -> None:
    HEADINGS.append(text)
    p = doc.add_heading(text, level=1)
    p.paragraph_format.page_break_before = new_page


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


def table(headers, rows, widths, font_size: float = 8.2, header_fill: str = "1F3864",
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


def figure(path: Path, caption: str, width: float = 5.4) -> None:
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
                caption_size: float = 8.0, cols: int = 2) -> None:
    rows = (len(items) + cols - 1) // cols
    t = doc.add_table(rows=rows, cols=cols)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    _no_borders(t)
    _cell_margins(t, top=20, bottom=20, left=30, right=30)
    for row in t.rows:
        tr_pr = row._tr.get_or_add_trPr()
        tr_pr.append(OxmlElement("w:cantSplit"))
    for idx, (path, caption) in enumerate(items):
        cell = t.cell(idx // cols, idx % cols)
        cell.width = Inches(CONTENT_WIDTH / cols - 0.08)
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
section.left_margin = Inches(0.9)
section.right_margin = Inches(0.9)
section.top_margin = Inches(0.8)
section.bottom_margin = Inches(0.75)
section.header_distance = Inches(0.4)
section.footer_distance = Inches(0.35)
section.different_first_page_header_footer = True

normal = doc.styles["Normal"]
normal.font.name = BODY_FONT
normal._element.rPr.rFonts.set(qn("w:eastAsia"), BODY_FONT)
normal.font.size = Pt(10.5)
normal.paragraph_format.space_after = Pt(4)

heading_specs = {
    "Heading 1": (13, NAVY, 14, 6),
    "Heading 2": (11, ACCENT, 9, 3),
    "Heading 3": (10.5, NAVY, 6, 2),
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
add_rich(p, "Table of Contents", size=15, bold=True, color=NAVY)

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

doc.add_page_break()


# --------------------------------------------------------------------------- #
# 1. Introduction
# --------------------------------------------------------------------------- #
h1("1. Introduction")

para(
    "A neighbourhood shop usually tracks stock in a paper ledger and bills customers on handwritten "
    "slips. The approach is familiar but produces four recurring problems: nobody knows the real stock "
    "quantity, discounts and VAT are computed by hand, there is no reliable sales history, and the owner "
    "cannot see what sells best or what to reorder."
)
para(
    "**StockPilot** replaces that ledger with a small inventory and billing system for one shop. It is a "
    "server-rendered FastAPI application with SQLAlchemy and SQLite, two roles (Admin and Staff), six "
    "functional modules, integer-cent money and a documented JSON API. Everything persists across restarts."
)

para("**Objectives**", space_after=2)
for item in [
    "Replace paper records with persistent, queryable data.",
    "Keep stock accurate through sales, deliveries, adjustments and voids, with an audit trail.",
    "Bill reproducibly with integer cents, discount strategies and a configurable 5% VAT.",
    "Enforce Admin/Staff rights on the server and give the owner simple sales reports.",
    "Practise the full SDLC, five design patterns, automated tests and a real Git/GitHub workflow.",
]:
    bullet(item)

para("**Scope.** The prototype covers authentication, catalogue, inventory, customers, invoicing and "
     "reporting for a single shop. Multi-branch operation, payment gateways, barcode hardware and a mobile "
     "app are explicitly out of scope; the JSON API is the seam for a future client.", space_before=6)


# --------------------------------------------------------------------------- #
# 2. Requirements Analysis
# --------------------------------------------------------------------------- #
h1("2. Requirements Analysis")

h2("2.1 Functional Requirements")
para(
    "Requirements are grouped by module. Every row is covered by a test, a screenshot or both."
)
table(
    ["ID", "Requirement", "Module"],
    [
        ["FR-01", "Log in/out; passwords hashed with bcrypt; signed session cookie.", "Auth"],
        ["FR-02", "Admin creates users and changes roles or active state.", "Auth"],
        ["FR-03", "Staff cannot reach admin pages; the server returns 403.", "Auth"],
        ["FR-04", "Product CRUD with unique SKU, price, cost, stock and reorder level.", "Catalogue"],
        ["FR-05", "Manage categories and suppliers; search products.", "Catalogue"],
        ["FR-06", "Receive stock against a supplier with an audit movement.", "Inventory"],
        ["FR-07", "Adjust stock with a reason; reject a sale if stock is insufficient.", "Inventory"],
        ["FR-08", "Customer CRUD with name/phone/email search.", "Customers"],
        ["FR-09", "Create an invoice from a cart; commit invoice, lines and movements atomically.", "Sales"],
        ["FR-10", "Apply none, percentage, flat or seasonal discounts plus 5% VAT.", "Sales"],
        ["FR-11", "Mark invoices paid or void; void restores stock with reversal movements.", "Sales"],
        ["FR-12", "Dashboard, revenue trend, best sellers, category mix and low-stock alerts.", "Reports"],
        ["FR-13", "Documented JSON API generated from the same services (OpenAPI).", "API"],
    ],
    widths=[0.55, 4.8, 1.12],
    font_size=8.2,
    align_center_cols={0},
)

h2("2.2 Non-Functional Requirements")
table(
    ["ID", "Attribute", "Design response"],
    [
        ["NFR-1", "Correctness of money", "Integer cents everywhere; half-up rounding via Decimal."],
        ["NFR-2", "Security", "bcrypt hashes; HttpOnly signed cookie; server-side role checks."],
        ["NFR-3", "Testability", "Layered services; repository fakes; in-memory SQLite fixture."],
        ["NFR-4", "Extensibility", "Strategy for discounts; Factory for documents; Repository for queries."],
        ["NFR-5", "Maintainability", "ruff-clean, typed code; single-responsibility modules."],
        ["NFR-6", "Portability", "Pure Python and SQLite; runs on Windows, macOS and Linux."],
    ],
    widths=[0.55, 1.5, 4.42],
    font_size=8.2,
    align_center_cols={0},
)

h2("2.3 Use Cases and Interface")
para(
    "**UC-01 Log in.** A user submits email and password; the system verifies the bcrypt hash and active "
    "state, starts a signed session and opens the dashboard. Invalid credentials return 401 with no session. "
    "This is pinned by `test_bad_login_does_not_start_a_session`."
)
para(
    "**UC-02 Create an invoice.** The cashier selects products and quantities, optionally a customer and a "
    "discount. The server re-reads prices, validates stock, prices lines through the Factory, applies the "
    "Strategy, adds 5% VAT and commits the invoice, items and movements in one transaction. Insufficient "
    "stock rolls the transaction back with a clear message."
)
table(
    ["ID", "Use case", "Actor", "Outcome"],
    [
        ["UC-01", "Log in / log out", "Admin, Staff", "Signed session or 401; no session on failure."],
        ["UC-02", "Create an invoice", "Staff", "Atomic invoice, lines, movements; stock reduced."],
        ["UC-03", "Receive stock", "Staff", "Stock rises; a receive movement records supplier and user."],
        ["UC-04", "Adjust stock", "Admin, Staff", "Quantity corrected with a reason and an audit row."],
        ["UC-05", "Void an invoice", "Admin", "Stock restored by reversal movements; history kept."],
        ["UC-06", "Read reports", "Admin, Staff", "KPIs served by the same services as the JSON API."],
    ],
    widths=[0.55, 1.55, 1.05, 3.32],
    font_size=8.0,
    align_center_cols={0},
)
para(
    "The interface is server-rendered Jinja2 with Tailwind; forms work without a JavaScript framework, and "
    "the sale cart is only a preview because the server remains authoritative."
)
figure_grid([
    (SHOTS / "01-login.png", "Figure 2.1a: Login page."),
    (SHOTS / "05-sale-new.png", "Figure 2.1b: New sale with a 10% discount."),
    (SHOTS / "07-reports.png", "Figure 2.1c: Revenue and best sellers."),
], width=2.0, caption_size=7.5, cols=3)


# --------------------------------------------------------------------------- #
# 3. Development Process Model
# --------------------------------------------------------------------------- #
h1("3. Development Process Model")

para(
    "I used **incremental delivery in short iterations**, each producing a demoable vertical slice: "
    "authentication first, then catalogue, inventory, sales, reporting and finally hardening. Requirements "
    "were only partly knowable at the start, so a frozen specification would have been dishonest."
)
table(
    ["#", "Increment", "Evidence"],
    [
        ["1", "Database, authentication, sessions, base layout (walking skeleton).", "PR #1, #2"],
        ["2", "Products, categories, suppliers and search.", "PR #3"],
        ["3", "Stock receiving, movements and low-stock events.", "PR #4, #5"],
        ["4", "Customers, cart, discounts, VAT, paid/void and stock rollback.", "PR #6, #7"],
        ["5", "Dashboard, reports, JSON API and OpenAPI documentation.", "PR #8, #9"],
        ["6", "Application wiring, tests, CI, docs, screenshots and releases.", "PR #10-#17"],
    ],
    widths=[0.5, 4.75, 1.22],
    font_size=8.2,
    align_center_cols={0},
)
para(
    "**Rejected: Waterfall.** It assumes stable requirements and delivers value only at the end; for a solo, "
    "time-boxed prototype a late integration failure would leave nothing demoable. **Rejected: ad-hoc "
    "big-bang coding.** It starts fastest but leaves no traceable design or review gate."
)
table(
    ["Risk", "Mitigation in this project"],
    [
        ["Scope creep", "Six modules fixed up front; multi-branch, payments and mobile declared out of scope."],
        ["Money rounding", "Integer cents and half-up `Decimal` rounding, pinned by unit tests."],
        ["Half-written sale", "One transaction for invoice, lines and movements; rollback on any failure."],
        ["Late integration", "A demoable vertical slice every iteration, plus CI on every push and PR."],
    ],
    widths=[1.5, 4.97],
    font_size=8.2,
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
        ["Jinja2 + Tailwind", "Server-rendered HTML and a responsive layout."],
        ["SQLAlchemy 2.0 + SQLite", "ORM models, transactions and a single-file database."],
        ["Pydantic 2", "Typed schemas for forms and the JSON API."],
        ["pytest + pytest-cov", "Unit, service, API and web tests with a coverage gate."],
        ["Selenium", "Headless-browser end-to-end smoke test."],
        ["ruff + mypy + GitHub Actions", "Lint, static types and continuous integration."],
    ],
    widths=[1.7, 4.77],
    font_size=8.2,
)

h2("4.2 Architecture")
para(
    "The code is layered: **routers → services → repositories → SQLAlchemy → SQLite**. Routers never write "
    "SQL or compute money; services own business rules and raise domain errors; repositories own queries; "
    "domain events (`sale.completed`, `stock.low`) travel through an `EventBus`."
)
figure(FIGS / "architecture.png", "Figure 4.1: Layered architecture and event flow.", width=6.1)
for item in [
    "Routers validate input and call services; services never import routers or templates.",
    "Repositories encapsulate every query, so tests can substitute a fake without a database.",
    "Money is formatted only at the presentation boundary; services exchange integer cents.",
]:
    bullet(item)
code_block(
    "app/\n"
    "  main.py          routers, app factory, /docs\n"
    "  services/        auth, catalog, inventory, sales, reports\n"
    "  patterns/        factory.py, repositories.py, strategies.py\n"
    "  events.py        EventBus singleton + domain events\n"
    "  observers.py     low-stock notifier, sale logger\n"
    "  models.py        ten SQLAlchemy tables\n"
    "  templates/       Jinja2 pages (Tailwind CDN)\n"
    "tests/             unit, service, API and web tests\n"
    "scripts/           seed, e2e smoke, report builder"
)

h2("4.3 Data and Invariants")
para(
    "The schema has ten tables: `user`, `category`, `supplier`, `product`, `customer`, `invoice`, "
    "`invoice_item`, `stock_movement`, `notification` and `setting`. Foreign keys connect products to "
    "categories/suppliers, invoices to customers/users, and movements to products/users; unique constraints "
    "protect the SKU and invoice number."
)
figure(FIGS / "er.png", "Figure 4.2: Entity-relationship diagram.", width=4.5)
for item in [
    "**Money is integer cents**; formatting to ৳ happens only in the view layer.",
    "**Total = subtotal − discount + tax**, with the discount capped at the subtotal.",
    "**Stock never goes negative through a sale**; the transaction rolls back on `InsufficientStock`.",
    "**Every stock change is auditable** through a `StockMovement` row (sale, receive, adjust, void).",
    "**Void restores stock** with reversal movements instead of deleting history.",
]:
    bullet(item)

h2("4.4 Design Patterns")
para(
    "Five patterns from three categories are used, each where change was already painful. The table states "
    "the problem each pattern solves and the alternative that was rejected."
)
table(
    ["Pattern", "Category", "Problem it solves", "Rejected alternative", "Where"],
    [
        ["Singleton", "Creational", "One database engine and one event bus per process; test hooks.", "Import-time global variables (untestable, eager).", "db.py, events.py"],
        ["Factory", "Creational", "Validated construction of invoices, lines and movements.", "Validation inside ORM constructors.", "patterns/factory.py"],
        ["Repository", "Structural", "SQL stays out of services; logic testable with fakes.", "Active Record models that save themselves.", "patterns/repositories.py"],
        ["Observer", "Behavioural", "Decouple notifications/logging from the sales transaction.", "Direct calls from SalesService.", "events.py, observers.py"],
        ["Strategy", "Behavioural", "Extensible discounts without an if/elif chain.", "One long if/elif function.", "patterns/strategies.py"],
    ],
    widths=[0.8, 0.8, 2.05, 1.85, 0.97],
    font_size=7.6,
)

h2("4.5 UML Class Diagram")
para(
    "The diagram shows the singleton accessors, factory, repository hierarchy, discount strategies and the "
    "services that coordinate them; domain entities stay declarative."
)
figure(FIGS / "uml.png", "Figure 4.3: UML class diagram.", width=4.3)

h2("4.6 Key Interactions")
para(
    "Creating an invoice touches stock, money, persistence and events in one request: validate, price, "
    "discount, tax, persist, then publish. Voiding reverses the sale and restores stock rather than deleting it."
)
figure(FIGS / "sequence-invoice.png", "Figure 4.4: Sequence diagram for creating an invoice.", width=4.8)


# --------------------------------------------------------------------------- #
# 5. Implementation and Testing
# --------------------------------------------------------------------------- #
h1("5. Implementation and Testing")

h2("5.1 Functional Modules")
table(
    ["Module", "Capabilities", "Routes"],
    [
        ["1. Authentication", "Login/logout, bcrypt, sessions, roles, user administration.", "/login, /users"],
        ["2. Catalogue", "Products, categories, suppliers, search and stock badges.", "/products, /categories"],
        ["3. Inventory", "Receive, adjust, movement history, low-stock alerts.", "/inventory"],
        ["4. Customers", "Customer records and search.", "/customers"],
        ["5. Sales", "Cart, discounts, VAT, paid/void, invoice detail.", "/sales, /sales/new"],
        ["6. Reports", "KPIs, revenue trend, best sellers, category mix.", "/, /reports"],
        ["API", "JSON endpoints generated from the same services.", "/api/*, /docs"],
    ],
    widths=[1.35, 3.65, 1.47],
    font_size=8.2,
)
para(
    "The cart is **server-authoritative** (the browser posts only IDs and quantities), invoice + items + "
    "movements commit atomically, and low-stock notifications are an observer concern."
)

h2("5.2 TDD and Test Layers")
para(
    "The service layer was written test-first. For each rule — stock validation, discount math, VAT, void "
    "restoration, invoice numbering — a failing test came first, then the minimum implementation. The most "
    "valuable case was **insufficient stock**: writing it first exposed a missing transaction boundary that "
    "could leave a half-written invoice behind."
)
table(
    ["Layer", "Files", "Purpose"],
    [
        ["Unit", "test_money_strategies, test_patterns", "Money parsing, strategies, factory, event bus."],
        ["Service", "test_auth, test_catalog, test_inventory_sales, test_reports", "Business rules on in-memory SQLite."],
        ["API", "test_api", "JSON endpoints and the OpenAPI schema."],
        ["Web", "test_web", "Real HTML forms, sessions, roles and redirects."],
        ["E2E", "scripts/e2e_smoke.py", "Browser: login → product → sale → logout."],
    ],
    widths=[0.8, 3.1, 2.57],
    font_size=8.2,
)
para(
    "`tests/conftest.py` gives every test a fresh in-memory database, seeds the admin and settings, resets "
    "the `EventBus` and overrides `get_db`. External boundaries are injected: services accept a `bus=` "
    "parameter for fake subscribers, repositories can be replaced by fakes, and Selenium runs separately."
)
table(
    ["Rule written first", "Representative test", "What it guards"],
    [
        ["Stock cannot go negative", "test_insufficient_stock_rolls_back", "Rollback leaves no invoice or movement."],
        ["Discount is capped", "test_flat_discount_never_exceeds_subtotal", "Total never becomes negative."],
        ["VAT uses half-up cents", "test_rounds_half_up", "No drifting paisa across lines."],
        ["Void restores stock", "test_void_restores_stock", "History kept; balances correct."],
        ["Bad login starts no session", "test_bad_login_does_not_start_a_session", "No authenticated cookie on 401."],
        ["Staff blocked from admin", "test_staff_cannot_access_admin_pages", "Server returns 403, not a hidden link."],
    ],
    widths=[1.85, 2.85, 1.77],
    font_size=7.8,
)

h2("5.3 Coverage and Quality")
table(
    ["Metric", "Result", "Target"],
    [
        ["Automated tests", "140 passed in eight modules", "—"],
        ["Statement coverage", "94% (1,350 of 1,431)", "≥ 85%"],
        ["Branch coverage", "92% (178 of 194)", "≥ 70%"],
        ["Lint", "ruff: all checks passed", "clean"],
        ["Static types", "mypy: no issues in 36 source files", "clean"],
        ["End-to-end", "Selenium: passed", "passes"],
    ],
    widths=[1.5, 3.47, 1.5],
    font_size=8.2,
)
para(
    "Services and patterns are the best-covered areas (catalogue/inventory 100%, sales 97%, strategies and "
    "factory 100%). UI error branches are the weakest; their core paths are covered by `test_web.py`. "
    "Coverage is evidence with boundaries, not proof of correctness."
)

h2("5.4 End-to-End and CI")
para(
    "The Selenium smoke test drives headless Chrome through login → dashboard → add product → invoice → "
    "logout. It first failed because `button[type=submit]` matched the sidebar logout button; scoping the "
    "selector to `form[action='/products']` fixed the test-design bug."
)
para(
    "GitHub Actions runs two parallel jobs on every push and PR: **quality** (ruff, mypy, 140 tests, 85% "
    "coverage gate) and **Selenium**. The pipeline is green on `main` for the v1.0.1 commit `0720554`."
)
figure(SHOTS / "09-ci.png", "Figure 5.1: Green CI run with both jobs successful.", width=4.2)

h2("5.5 System Walkthrough")
para(
    "The screens below are real captures of the seeded prototype: the dashboard after a day of sales, the "
    "catalogue with stock badges, the movement history and an invoice with its computed totals."
)
figure_grid([
    (SHOTS / "02-dashboard.png", "Figure 5.2: Dashboard KPIs and low-stock feed."),
    (SHOTS / "03-products.png", "Figure 5.3: Catalogue with SKU, price and stock badge."),
    (SHOTS / "04-inventory.png", "Figure 5.4: Movement history with type, change and reason."),
    (SHOTS / "06-sale-detail.png", "Figure 5.5: Invoice with discount, 5% VAT and total."),
], width=3.0, caption_size=7.5, cols=2)


# --------------------------------------------------------------------------- #
# 6. Git Workflow
# --------------------------------------------------------------------------- #
h1("6. Configuration Management and Git Workflow")

h2("6.1 Repository and Branches")
para(
    "The public repository is **https://github.com/redoanahmed99/stockpilot**. `main` holds releases, "
    "`develop` integrates work, and changes arrive through short-lived `feature/*`, `docs/*` and `chore/*` "
    "branches with Conventional Commits (`feat:`, `fix:`, `test:`, `docs:`, `ci:`, `merge:`)."
)
table(
    ["PR", "Title", "Branch"],
    [
        ["#1", "feat(data): ORM model and repository layer", "feature/data-model"],
        ["#2", "feat(auth): sessions and role-based access", "feature/auth-sessions"],
        ["#4", "feat(patterns): factory, strategy and observer", "feature/patterns-events"],
        ["#7", "feat(sales): invoicing with discounts, VAT and rollback", "feature/sales-invoicing"],
        ["#8", "feat(reports): dashboard and sales reporting", "feature/reports-dashboard"],
        ["#10", "feat(app): wire the application and add web tests", "feature/app-wiring"],
        ["#11", "ci: lint, coverage gate and Selenium smoke test", "chore/ci-tooling"],
        ["#14", "docs: reword tagline (B) — conflict resolved", "docs/tagline-b"],
    ],
    widths=[0.45, 4.1, 1.92],
    font_size=8.0,
    align_center_cols={0},
)

h2("6.2 Accepted Review: PR #10")
para(
    "On PR #10 the reviewer noted that failed logins returned 401 but nothing proved the user stayed "
    "unauthenticated. I accepted and added `test_bad_login_does_not_start_a_session`, which re-requests `/` "
    "and asserts a 303 redirect to `/login` (commit `2418342`). The thread was resolved before merge."
)

h2("6.3 Rejected / Revised Review: PR #8")
para(
    "On PR #8 the reviewer suggested computing revenue in the template with JavaScript. I rejected it because "
    "the brief requires testable server-side logic and the JSON API must reuse the same rules. I added a "
    "boundary docstring to `ReportService` (commit `f60d318`) and merged without moving aggregation to the view."
)

h2("6.4 Merge Conflict: PR #14")
para(
    "Two documentation branches changed the same `README.md` tagline. Git reported a content conflict; I "
    "combined both wordings into *\"Inventory & billing for small shops, made simple\"*, staged it and "
    "committed the resolution as merge commit `803feee` before PR #14 merged as `936a327`."
)

h2("6.5 Releases and Disclosure")
para(
    "**v1.0.0** promotes CI-green `develop` to `main`; **v1.0.1** adds the application screenshots and capture "
    "script; **v1.0.2** packages this report, the diagrams and the GitHub captures. Reviews are recorded as "
    "GitHub `COMMENTED` reviews because GitHub blocks self-approval."
)
callout(
    "**Honest limitation.** No second student account was available, so the two review threads are "
    "self-review with author replies and resolution notes. At my explicit request the Git workflow was "
    "executed with AI assistance; every branch, PR, review and merge is a real GitHub object. I must be able "
    "to explain PR #8/#10, the conflict and the branch graph in the viva."
)
figure_grid([
    (SHOTS / "10a-pr10-accepted.png", "Figure 6.1: Accepted review on PR #10."),
    (SHOTS / "10b-pr8-rejected.png", "Figure 6.2: Rejected/revised review on PR #8."),
    (SHOTS / "11-merge-conflict.png", "Figure 6.3: Conflict resolution on PR #14."),
    (SHOTS / "12-releases.png", "Figure 6.4: Releases v1.0.0 and v1.0.1."),
], width=3.0, caption_size=7.5, cols=2)


# --------------------------------------------------------------------------- #
# 7. New tool
# --------------------------------------------------------------------------- #
h1("7. Additional Tool: OpenAPI and Swagger UI")

h2("7.1 Reason and Alternative")
para(
    "**OpenAPI 3 with Swagger UI** was chosen because it is distinct from Selenium, CI and Git. It is a "
    "machine-readable API contract with an interactive client, generated by FastAPI from the same routes and "
    "Pydantic models, so it cannot silently drift from the implementation."
)
para(
    "The alternative was documenting endpoints in prose or comments. That is easy but becomes stale and "
    "cannot be executed; OpenAPI exposes `/openapi.json` for tooling and `/docs` for people."
)

h2("7.2 Actual Use")
para(
    "The application serves `/docs` (Swagger UI), `/redoc` and `/openapi.json`. Because the JSON endpoints "
    "reuse the browser session, an authenticated user can click **Try it out**. `test_api.py` asserts the "
    "schema title and that `/api/products` and `/api/invoices` appear in `paths`."
)
table(
    ["Method", "Endpoint", "Purpose"],
    [
        ["GET", "/api/health", "Service health check."],
        ["GET", "/api/products", "List the catalogue."],
        ["GET", "/api/invoices/{id}", "Fetch one invoice with lines and totals."],
        ["POST", "/api/invoices", "Create an invoice through the service layer."],
        ["GET", "/api/reports/summary", "Dashboard totals."],
        ["GET", "/api/reports/top-products", "Best-selling products."],
    ],
    widths=[0.7, 2.15, 3.62],
    font_size=8.2,
    align_center_cols={0},
)
figure(SHOTS / "08-swagger.png", "Figure 7.1: OpenAPI 3 contract in Swagger UI at /docs.", width=4.2)
para(
    "**Limitation.** The contract describes payloads and status codes but not the role rules protecting HTML "
    "pages, which remain in the session dependency and are tested separately.",
    size=9,
)


# --------------------------------------------------------------------------- #
# 8. AI statement
# --------------------------------------------------------------------------- #
h1("8. AI Tool Usage Statement")

para(
    "AI tools supported the project: an assistant helped scaffold boilerplate, draft documentation, suggest "
    "test cases and review edge cases such as discount capping and void restoration. Every suggestion was "
    "read, run and edited; the test suite was executed locally and design decisions were made deliberately."
)
para(
    "**Git/GitHub execution.** At my explicit request, branching, commits, pull requests, the two review "
    "threads, the conflict resolution and the releases were executed with AI assistance. The workflow and "
    "review scenarios were chosen by me, the history is real and inspectable, and I am responsible for "
    "explaining it. No commit, branch, PR or review was fabricated."
)


# --------------------------------------------------------------------------- #
# 9. Learning log
# --------------------------------------------------------------------------- #
h1("9. Learning Log")

table(
    ["Week", "Activity", "What I learned"],
    [
        ["1", "Requirements and scope", "Naming non-goals prevented scope creep and ruled out Waterfall."],
        ["2", "Architecture and money", "Integer cents plus Decimal rounding removed a class of billing bugs."],
        ["3", "Design patterns", "Patterns earn their place only where change already hurts; Observer has a real cost."],
        ["4", "TDD and invariants", "Writing the stock test first exposed a missing transaction boundary."],
        ["5", "UI, API and OpenAPI", "The cart must be server-authoritative; typed schemas keep the contract honest."],
        ["6", "Selenium and CI", "A \"browser bug\" was a test-design bug; coverage is evidence with boundaries."],
        ["7", "Docs and viva", "If I cannot explain a piece, it is not finished."],
    ],
    widths=[0.45, 1.7, 4.32],
    font_size=8.2,
    align_center_cols={0},
)
para("**Skills gained:** layered FastAPI/SQLAlchemy design, safe money modelling, justified design patterns, "
     "test-first service code with fakes and coverage, Selenium in CI, feature branches/PRs/reviews/conflicts, "
     "and OpenAPI documentation.", size=9.5)


# --------------------------------------------------------------------------- #
# 10. Reflection
# --------------------------------------------------------------------------- #
h1("10. Reflection Essay")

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
# 11. Conclusion
# --------------------------------------------------------------------------- #
h1("11. Conclusion and Future Improvements")

para(
    "StockPilot meets the brief: full SDLC, six modules with persistent data, five patterns across three "
    "categories (each with a problem and rejected alternative), test-first development with mocks and measured "
    "coverage, a real feature-branch/review/conflict Git workflow, and OpenAPI as the new tool. The durable "
    "outcome is the discipline: money and stock invariants live in one place, and change is absorbed by seams."
)
para("**Future work:**", space_after=2)
for item in [
    "Asynchronous events with an outbox so notifications cannot be lost after commit.",
    "Alembic migrations instead of `create_all`; pagination and filtering on list pages.",
    "Broader UI/concurrency tests and an independent reviewer for pull requests.",
    "Real payment and email integrations behind the existing seams.",
]:
    bullet(item)


# --------------------------------------------------------------------------- #
# 12. References
# --------------------------------------------------------------------------- #
h1("12. References")
references = [
    "Gamma, E., Helm, R., Johnson, R., & Vlissides, J. (1994). *Design Patterns*. Addison-Wesley.",
    "Fowler, M. (2002). *Patterns of Enterprise Application Architecture*. Addison-Wesley.",
    "Beck, K. (2002). *Test-Driven Development: By Example*. Addison-Wesley.",
    "Sommerville, I. (2016). *Software Engineering* (10th ed.). Pearson.",
    "FastAPI documentation. https://fastapi.tiangolo.com/",
    "SQLAlchemy 2.0 documentation. https://docs.sqlalchemy.org/",
    "OpenAPI Specification 3.1. https://spec.openapis.org/oas/latest.html",
    "GitHub Actions documentation. https://docs.github.com/actions",
]
for idx, ref in enumerate(references, 1):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Inches(0.3)
    p.paragraph_format.first_line_indent = Inches(-0.3)
    p.paragraph_format.space_after = Pt(2)
    add_rich(p, f"[{idx}]  {ref}", size=9)


# --------------------------------------------------------------------------- #
# 13. Appendix
# --------------------------------------------------------------------------- #
h1("13. Appendix: Evidence Checklist and Quick Reference")

h2("13.1 Evidence Checklist")
for item in [
    "Public repository with a clear README: https://github.com/redoanahmed99/stockpilot",
    "Consistent branch naming: feature/*, docs/* and chore/* with Conventional Commits.",
    "17 project pull requests plus the docs PR, each with description and test evidence.",
    "Accepted review: PR #10, commit 2418342. Rejected/revised review: PR #8, commit f60d318.",
    "Real merge conflict and resolution: PR #14, merge commit 803feee.",
    "140 passing tests; 94% statement / 92% branch coverage; ruff and mypy clean.",
    "Green GitHub Actions run on main (quality + Selenium): Figure 5.1.",
    "OpenAPI/Swagger at /docs, /redoc and /openapi.json; screenshots in docs/screenshots.",
    "Report, learning log, reflection essay and viva pack in docs/.",
    "AI use and Git-execution assistance disclosed in section 8 and the README.",
]:
    bullet(item, size=9.5)

h2("13.2 Demo Accounts and Run")
code_block(
    "cd stockpilot\n"
    ".\\.venv\\Scripts\\Activate.ps1\n"
    "python seed.py --reset\n"
    "python run.py\n\n"
    "Admin: admin@stockpilot.local / Admin@123\n"
    "Staff: staff@stockpilot.local / Staff@123\n"
    "Docs:  http://127.0.0.1:8000/docs"
)

h2("13.3 Project Pull-Request Index")
pr_rows = [
    ["#1", "feat(data): ORM model and repository layer", "feature/data-model", "69b8b03"],
    ["#2", "feat(auth): sessions and role-based access", "feature/auth-sessions", "434b6c8"],
    ["#3", "feat(catalog): products and categories", "feature/catalog", "a7f21af"],
    ["#4", "feat(patterns): factory, strategy and observer", "feature/patterns-events", "d35fffe"],
    ["#5", "feat(inventory): stock movements and low-stock alerts", "feature/inventory", "c604eef"],
    ["#6", "feat(customers): customer records", "feature/customers", "71ee892"],
    ["#7", "feat(sales): invoicing with discounts, VAT and rollback", "feature/sales-invoicing", "04cb262"],
    ["#8", "feat(reports): dashboard and sales reporting", "feature/reports-dashboard", "007842a"],
    ["#9", "feat(api): documented JSON API via OpenAPI", "feature/openapi-api", "9d9714a"],
    ["#10", "feat(app): wire the application and add web tests", "feature/app-wiring", "db363d7"],
    ["#11", "ci: lint, coverage gate and Selenium smoke test", "chore/ci-tooling", "fd14220"],
    ["#12", "docs: report, reflection, viva pack and README", "docs/submission", "508bbc9"],
    ["#13", "docs: reword tagline (A)", "docs/tagline-a", "bbacd11"],
    ["#14", "docs: reword tagline (B) — resolved in 803feee", "docs/tagline-b", "936a327"],
    ["#15", "release: StockPilot v1.0.0", "develop → main", "2d14d9d"],
    ["#16", "docs(screenshots): application screens and script", "docs/screenshots", "d70df4f"],
    ["#17", "release: StockPilot v1.0.1", "develop → main", "0720554"],
]
table(["PR", "Title", "Branch", "Merge"], pr_rows, widths=[0.45, 3.9, 1.5, 0.62],
      font_size=7.2, align_center_cols={0, 3})
para(
    "PR #1-#17 delivered the application through v1.0.1. This report, its diagrams and the captures ship in "
    "the `docs/lab-report` PR as v1.0.2. Repository: https://github.com/redoanahmed99/stockpilot  ·  "
    "Releases: https://github.com/redoanahmed99/stockpilot/releases",
    size=8.5,
)

h2("13.4 Viva Quick Reference")
table(
    ["Question", "Short answer"],
    [
        ["Why integer cents?", "Binary floats cannot represent 0.10; cents make totals exact and rounding explicit."],
        ["Why five patterns?", "Each removes a change that already hurt: construction, queries, discounts, events, one engine."],
        ["Is Observer free?", "No: handlers are synchronous, so a slow handler delays the request after commit."],
        ["Why reject JS aggregation?", "It would duplicate money rules in the browser and make them untestable server-side."],
        ["What did the conflict teach?", "Two branches editing one line need a human decision, not a forced overwrite."],
        ["Weakest coverage?", "UI error branches; the main paths are covered by test_web.py, but edge pages are thin."],
    ],
    widths=[1.75, 4.72],
    font_size=8.2,
)


# --------------------------------------------------------------------------- #
# Save
# --------------------------------------------------------------------------- #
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
