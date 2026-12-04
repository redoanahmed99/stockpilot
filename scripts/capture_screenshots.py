"""Capture submission screenshots from a throw-away, seeded StockPilot instance.

Usage:
    python scripts/capture_screenshots.py

The script boots Uvicorn against a temporary SQLite file, seeds the demo data,
drives headless Chrome through the main flows and writes PNGs to
``docs/screenshots/``. It never touches your local ``stockpilot.db``.
"""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "screenshots"


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _wait_for_server(base_url: str, timeout: float = 40.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"{base_url}/api/health", timeout=1) as resp:
                if resp.status == 200:
                    return
        except Exception:  # noqa: BLE001 - server may not be up yet
            time.sleep(0.4)
    raise RuntimeError("Server did not become healthy in time")


def _build_driver():
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.chrome.service import Service

    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--hide-scrollbars")
    options.add_argument("--window-size=1440,1200")
    return __import__("selenium.webdriver", fromlist=["Chrome"]).Chrome(
        options=options, service=Service()
    )


def _start_server(port: int, database_url: str) -> subprocess.Popen:
    env = os.environ.copy()
    env["STOCKPILOT_DATABASE_URL"] = database_url
    env["STOCKPILOT_SECRET"] = "screenshot-secret"
    command = [
        sys.executable,
        "-m",
        "uvicorn",
        "app.main:app",
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
        "--log-level",
        "warning",
    ]
    return subprocess.Popen(command, cwd=str(ROOT), env=env)


def _seed(database_url: str) -> None:
    env = os.environ.copy()
    env["STOCKPILOT_DATABASE_URL"] = database_url
    env["STOCKPILOT_SECRET"] = "screenshot-secret"
    subprocess.run(
        [sys.executable, "seed.py"],
        cwd=str(ROOT),
        env=env,
        check=True,
        timeout=120,
    )


def run() -> None:
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.webdriver.support.ui import Select, WebDriverWait

    sys.path.insert(0, str(ROOT))
    from app.config import DEFAULT_ADMIN_EMAIL, DEFAULT_ADMIN_PASSWORD

    OUT.mkdir(parents=True, exist_ok=True)
    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"
    tmp_db = Path(tempfile.mkdtemp(prefix="stockpilot-shots-")) / "shots.db"
    database_url = f"sqlite:///{tmp_db.as_posix()}"

    server = _start_server(port, database_url)
    driver = None
    try:
        _wait_for_server(base_url)
        _seed(database_url)

        driver = _build_driver()
        wait = WebDriverWait(driver, 20)

        def snap(name: str, height: int = 1400) -> None:
            driver.set_window_size(1440, height)
            driver.save_screenshot(str(OUT / name))
            print(f"[shots] wrote {name}")

        # 01 - login
        driver.get(f"{base_url}/login")
        wait.until(EC.presence_of_element_located((By.ID, "email")))
        snap("01-login.png", height=1000)

        # Log in as the admin.
        driver.find_element(By.ID, "email").send_keys(DEFAULT_ADMIN_EMAIL)
        driver.find_element(By.ID, "password").send_keys(DEFAULT_ADMIN_PASSWORD)
        driver.find_element(
            By.CSS_SELECTOR, "form[action='/login'] button[type=submit]"
        ).click()
        wait.until(EC.url_to_be(f"{base_url}/"))
        wait.until(EC.presence_of_element_located((By.XPATH, "//*[contains(text(),'Dashboard')]")))

        # 02 - dashboard
        snap("02-dashboard.png", height=1500)

        # 03 - products
        driver.get(f"{base_url}/products")
        wait.until(EC.presence_of_element_located((By.XPATH, "//h1[contains(text(),'Products')]")))
        snap("03-products.png", height=1500)

        # 04 - inventory
        driver.get(f"{base_url}/inventory")
        wait.until(
            EC.presence_of_element_located((By.XPATH, "//h1[contains(text(),'Inventory')]"))
        )
        snap("04-inventory.png", height=1500)

        # 05 - new sale with a percentage discount applied
        driver.get(f"{base_url}/sales/new")
        product_select = Select(driver.find_element(By.ID, "product-select"))
        wait.until(lambda d: len(product_select.options) > 1)
        product_select.select_by_index(1)
        quantity = driver.find_element(By.ID, "quantity")
        quantity.clear()
        quantity.send_keys("2")
        driver.find_element(By.ID, "add-item").click()
        wait.until(lambda d: len(d.find_elements(By.CSS_SELECTOR, "#cart-body tr")) > 0)

        driver.execute_script(
            """
            const kind = document.getElementById('discount_kind');
            kind.value = 'percentage';
            kind.dispatchEvent(new Event('change', {bubbles: true}));
            const value = document.getElementById('discount_value');
            value.value = '10';
            value.dispatchEvent(new Event('input', {bubbles: true}));
            value.dispatchEvent(new Event('change', {bubbles: true}));
            """
        )
        time.sleep(0.5)
        snap("05-sale-new.png", height=1300)

        # 06 - invoice detail after creating the sale
        driver.find_element(By.ID, "create-invoice").click()
        wait.until(EC.presence_of_element_located((By.XPATH, "//*[contains(text(),'Invoice created')]")))
        snap("06-sale-detail.png", height=1300)

        # 07 - reports
        driver.get(f"{base_url}/reports")
        wait.until(EC.presence_of_element_located((By.XPATH, "//h1[contains(text(),'Reports')]")))
        time.sleep(0.4)
        snap("07-reports.png", height=1500)

        # 08 - Swagger UI
        driver.get(f"{base_url}/docs")
        try:
            wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, ".swagger-ui .opblock")))
        except Exception:  # noqa: BLE001 - CDN may be slow/offline; still capture the page
            time.sleep(4)
        snap("08-swagger.png", height=1400)

        print("\nSCREENSHOTS CAPTURED")
    finally:
        if driver is not None:
            driver.quit()
        server.terminate()
        try:
            server.wait(timeout=10)
        except subprocess.TimeoutExpired:
            server.kill()


if __name__ == "__main__":
    import traceback

    try:
        run()
    except Exception as exc:  # noqa: BLE001 - clean failure message
        traceback.print_exc()
        print(f"\nSCREENSHOT CAPTURE FAILED: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
