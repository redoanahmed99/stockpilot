"""Render the Mermaid diagrams from docs/REPORT.md to PNGs for the lab report.

Usage:
    python scripts/build_diagrams.py

Uses mermaid.ink (no local Node/Mermaid install needed) and writes high-resolution
PNGs into ``docs/figures/``.
"""

from __future__ import annotations

import base64
import re
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORT = ROOT / "docs" / "REPORT.md"
OUT = ROOT / "docs" / "figures"

NAMES = [
    "architecture",
    "er",
    "uml",
    "sequence-invoice",
    "sequence-low-stock",
    "invoice-state",
]

EXTRAS = {
    "architecture": """flowchart LR
    B[Browser] --> R[FastAPI Routers]
    R --> T[Jinja2 Templates]
    R --> A[JSON API / OpenAPI]
    R --> S[Service Layer]
    S --> P[Patterns<br/>Strategy / Factory]
    S --> RP[Repositories]
    RP --> ORM[SQLAlchemy ORM]
    ORM --> DB[(SQLite)]
    S -. publish .-> E[EventBus]
    E -. notify .-> O[Observers]
    O --> RP
""",
    "increments": """flowchart LR
    I1[1. Auth + shell] --> I2[2. Catalogue]
    I2 --> I3[3. Inventory]
    I3 --> I4[4. Sales]
    I4 --> I5[5. Customers,<br/>reports, API]
    I5 --> I6[6. Hardening:<br/>tests, CI, docs]
    I6 -. feedback .-> I2
""",
}


def _blocks() -> list[str]:
    text = REPORT.read_text(encoding="utf-8")
    return [m.strip() for m in re.findall(r"```mermaid\s+(.*?)```", text, re.S)]


def _render(source: str, width: int = 2800) -> bytes:
    encoded = base64.urlsafe_b64encode(source.encode("utf-8")).decode("ascii")
    url = f"https://mermaid.ink/img/{encoded}?type=png&width={width}"
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=90) as response:
        return response.read()


def run() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    blocks = _blocks()
    if len(blocks) < len(NAMES):
        raise SystemExit(f"Expected at least {len(NAMES)} mermaid blocks, found {len(blocks)}")
    for name, source in zip(NAMES, blocks, strict=False):
        data = _render(source)
        if not data.startswith(b"\x89PNG"):
            raise SystemExit(f"{name}: response was not a PNG")
        path = OUT / f"{name}.png"
        path.write_bytes(data)
        print(f"[diagrams] wrote {path.name} ({len(data) // 1024} KB)")

    for name, source in EXTRAS.items():
        data = _render(source, width=2200)
        if not data.startswith(b"\x89PNG"):
            raise SystemExit(f"{name}: response was not a PNG")
        path = OUT / f"{name}.png"
        path.write_bytes(data)
        print(f"[diagrams] wrote {path.name} ({len(data) // 1024} KB)")


if __name__ == "__main__":
    run()
