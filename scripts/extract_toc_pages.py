"""Extract the page number of every report heading from a PDF.

Used by ``scripts/export_lab_report.ps1`` to build a static table of contents:
the report is exported once, the real page of each heading is measured here,
and the report is rebuilt with those numbers. The TOC entry list is imported
from the builder so the two can never drift apart.

Usage:
    python scripts/extract_toc_pages.py <report.pdf> <toc_pages.json>
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parent))
from report_toc import TOC_ENTRIES  # noqa: E402


def main(pdf_path: str, out_path: str) -> None:
    titles = [title for _, title in TOC_ENTRIES]
    pending = set(titles)
    pages: dict[str, int] = {}

    with pymupdf.open(pdf_path) as doc:
        for number, page in enumerate(doc, start=1):
            for raw in page.get_text().splitlines():
                line = raw.strip()
                if line in pending:
                    pages[line] = number
                    pending.discard(line)
            if not pending:
                break

    ordered = {title: pages[title] for title in titles if title in pages}
    Path(out_path).write_text(json.dumps(ordered, indent=2), encoding="utf-8")
    print(f"[toc] resolved {len(ordered)}/{len(titles)} headings")
    if pending:
        print("[toc] unresolved: " + ", ".join(sorted(pending)))
        raise SystemExit(1)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: extract_toc_pages.py <report.pdf> <toc_pages.json>")
    main(sys.argv[1], sys.argv[2])
