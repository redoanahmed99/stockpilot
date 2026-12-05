"""Capture GitHub UI evidence (CI, reviews, conflict, releases) for the report.

Usage:
    python scripts/capture_github_screenshots.py

The repository is public, so this runs logged-out. It writes to
``docs/screenshots/`` and never needs credentials.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "screenshots"

RUN_URL = "https://github.com/redoanahmed99/stockpilot/actions/runs/47445387373"
REPO = "https://github.com/redoanahmed99/stockpilot"


def _driver():
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.chrome.service import Service

    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--hide-scrollbars")
    options.add_argument("--window-size=1440,1500")
    return webdriver.Chrome(options=options, service=Service())


def _hide_banners(driver) -> None:
    driver.execute_script(
        """
        const kill = (el) => el && el.remove();
        document.querySelectorAll('[data-testid="cookie-consent-banner"], .js-cookie-consent, .footer').forEach(kill);
        document.querySelectorAll('div').forEach((el) => {
          if (el.offsetHeight < 220 && /cookie|privacy/i.test(el.innerText || '')) kill(el);
        });
        """
    )


def _snap(driver, name: str, height: int = 1500) -> None:
    driver.set_window_size(1440, height)
    time.sleep(0.6)
    _hide_banners(driver)
    driver.save_screenshot(str(OUT / name))
    print(f"[github] wrote {name}")


def _scroll_to_text(driver, text: str, offset: int = -350) -> bool:
    script = """
    const needle = arguments[0], offset = arguments[1];
    const all = Array.from(document.querySelectorAll('div, p, span, h3, td'));
    const hits = all.filter((el) => (el.innerText || '').includes(needle) && el.offsetHeight > 0);
    if (!hits.length) return false;
    hits.sort((a, b) => (a.innerText || '').length - (b.innerText || '').length);
    const hit = hits[0];
    const y = hit.getBoundingClientRect().top + window.scrollY + offset;
    window.scrollTo(0, Math.max(0, y));
    return true;
    """
    for _ in range(20):
        if driver.execute_script(script, text, offset):
            time.sleep(0.8)
            return True
        time.sleep(0.5)
    return False


def run() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    driver = _driver()
    try:
        # 09 - CI run with both jobs green
        driver.get(RUN_URL)
        time.sleep(4)
        _hide_banners(driver)
        _scroll_to_text(driver, "Lint, type-check and unit tests", offset=-240)
        _snap(driver, "09-ci.png", 1200)

        # 10a - accepted review on PR #10
        driver.get(f"{REPO}/pull/10")
        time.sleep(4)
        _hide_banners(driver)
        if not _scroll_to_text(driver, "failed attempt leaves you unauthenticated"):
            _scroll_to_text(driver, "test_bad_login_does_not_start_a_session")
        _snap(driver, "10a-pr10-accepted.png", 1500)

        # 10b - rejected/revised review on PR #8
        driver.get(f"{REPO}/pull/8")
        time.sleep(4)
        _hide_banners(driver)
        if not _scroll_to_text(driver, "Why not compute revenue"):
            _scroll_to_text(driver, "ReportService")
        _snap(driver, "10b-pr8-rejected.png", 1500)

        # 11 - merge-conflict resolution note on PR #14
        driver.get(f"{REPO}/pull/14")
        time.sleep(4)
        _hide_banners(driver)
        _scroll_to_text(driver, "Conflict resolution note")
        _snap(driver, "11-merge-conflict.png", 1500)

        # 12 - releases page
        driver.get(f"{REPO}/releases")
        time.sleep(4)
        _hide_banners(driver)
        _scroll_to_text(driver, "v1.0.1", offset=-260)
        _snap(driver, "12-releases.png", 1500)

        print("\nGITHUB SCREENSHOTS CAPTURED")
    finally:
        driver.quit()


def _combine() -> None:
    from PIL import Image, ImageDraw, ImageFont

    a = Image.open(OUT / "10a-pr10-accepted.png").convert("RGB")
    b = Image.open(OUT / "10b-pr8-rejected.png").convert("RGB")
    try:
        font = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 30)
    except OSError:
        font = ImageFont.load_default()

    band = 56
    width = max(a.width, b.width)
    canvas = Image.new("RGB", (width, band + a.height + band + b.height), "white")
    draw = ImageDraw.Draw(canvas)
    draw.text((28, 12), "PR #10 - accepted review (failed-login session test)", fill="#0f172a", font=font)
    canvas.paste(a, (0, band))
    y = band + a.height
    draw.rectangle([0, y, width, y + band], fill="white")
    draw.text((28, y + 12), "PR #8 - rejected/revised review (server-side reporting kept)", fill="#0f172a", font=font)
    canvas.paste(b, (0, y + band))
    canvas.save(OUT / "10-pr-reviews.png")
    print("[github] wrote 10-pr-reviews.png")


if __name__ == "__main__":
    import traceback

    try:
        run()
        _combine()
    except Exception as exc:  # noqa: BLE001 - clean failure message
        traceback.print_exc()
        print(f"\nGITHUB SCREENSHOT CAPTURE FAILED: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
