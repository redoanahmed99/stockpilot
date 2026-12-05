"""Set document metadata on the exported lab-report PDF.

Microsoft Word does not always carry the DOCX core properties into the PDF, so
this small post-processing step stamps the title, author, subject and keywords.
It rewrites the file atomically (temp file + replace).

Usage:
    python scripts/finalize_report_pdf.py docs/submission/StockPilot_Lab_Report.pdf
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pymupdf


def main(path: str) -> None:
    target = Path(path)
    tmp = target.with_suffix(".tmp.pdf")
    metadata = {
        "title": "StockPilot — Inventory & Billing for a Small Shop",
        "author": "Redoan Ahmed (2203092)",
        "subject": "CSE 3206 Software Engineering Sessional — CO4 Lab Report",
        "keywords": "software engineering, design patterns, FastAPI, OpenAPI, Git, TDD",
        "creator": "python-docx + Microsoft Word",
    }
    with pymupdf.open(target) as doc:
        doc.set_metadata(metadata)
        doc.save(tmp, garbage=3, deflate=True)
        pages = doc.page_count
    os.replace(tmp, target)
    print(f"[pdf] metadata set; pages={pages}; {target}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: finalize_report_pdf.py <report.pdf>")
    main(sys.argv[1])
