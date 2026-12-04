"""End-to-end smoke test for StockPilot (Selenium + headless Chrome).

This is deliberately a *smoke* test, not a full regression suite: it proves the
whole stack works together through a real browser:

    login -> dashboard -> add product -> create sale -> see invoice -> logout

Run it locally with:

    python scripts/e2e_smoke.py

Environment variables:
    E2E_BROWSER   "chrome" (default) or "firefox"
    E2E_PORT      port for the temporary server (default 8010)
    E2E_HEADLESS  "0" to watch the browser (default headless)

The script boots the real Uvicorn server against a throw-away SQLite file, then
tears everything down afterwards, so it never touches your demo database.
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


def _free_port() -> int:
    preferred = int(os.getenv("E2E_PORT", "8010"))
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        try:
            sock.bind(("127.0.0.1", preferred))
            return preferred
        except OSError:
            sock.bind(("127.0.0.1", 0))
            return int(sock.getsockname()[1])


def _wait_for_server(base_url: str, timeout: float = 30.0) -> None:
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
    browser = os.getenv("E2E_BROWSER", "chrome").lower()
    headless = os.getenv("E2E_HEADLESS", "1") != "0"

    if browser == "firefox":
        from selenium.webdriver.firefox.options import Options
        from selenium.webdriver.firefox.service import Service

        options = Options()
        if headless:
            options.add_argument("-headless")
        return __import__("selenium.webdriver", fromlist=["Firefox"]).Firefox(
            options=options, service=Service()
        )

    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.chrome.service import Service

    options = Options()
    if headless:
        options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1280,900")
    return __import__("selenium.webdriver", fromlist=["Chrome"]).Chrome(
        options=options, service=Service()
    )


def _start_server(port: int, database_url: str) -> subprocess.Popen:
    env = os.environ.copy()
    env["STOCKPILOT_DATABASE_URL"] = database_url
    env["STOCKPILOT_SECRET"] = "e2e-secret"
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


def run() -> None:
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.webdriver.support.ui import Select, WebDriverWait

    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"
    tmp_db = Path(tempfile.mkdtemp(prefix="stockpilot-e2e-")) / "e2e.db"
    database_url = f"sqlite:///{tmp_db.as_posix()}"

    server = _start_server(port, database_url)
    driver = None
    try:
        _wait_for_server(base_url)
        driver = _build_driver()
        wait = WebDriverWait(driver, 15)

        # 1. Login -------------------------------------------------------
        driver.get(f"{base_url}/login")
        driver.find_element(By.ID, "email").send_keys("admin@stockpilot.local")
        driver.find_element(By.ID, "password").send_keys("Admin@123")
        driver.find_element(By.CSS_SELECTOR, "form[action='/login'] button[type=submit]").click()
        wait.until(EC.url_to_be(f"{base_url}/"))
        wait.until(EC.presence_of_element_located((By.XPATH, "//*[contains(text(),'Dashboard')]")))
        print("[e2e] login + dashboard OK")

        # 2. Add a product ----------------------------------------------
        driver.get(f"{base_url}/products/new")

        def set_field(field_name: str, value: str) -> None:
            element = driver.find_element(By.NAME, field_name)
            driver.execute_script("arguments[0].value = arguments[1];", element, value)

        set_field("sku", "E2E-001")
        set_field("name", "E2E Test Widget")
        set_field("price", "250.00")
        set_field("cost", "150.00")
        set_field("stock_qty", "20")
        set_field("reorder_level", "5")
        driver.find_element(By.CSS_SELECTOR, "form[action='/products'] button[type=submit]").click()
        wait.until(EC.presence_of_element_located((By.XPATH, "//*[contains(text(),'E2E Test Widget')]")))
        print("[e2e] add product OK")

        # 3. Create a sale ----------------------------------------------
        driver.get(f"{base_url}/sales/new")
        product_select = Select(driver.find_element(By.ID, "product-select"))
        wait.until(lambda d: len(product_select.options) > 1)
        # Choose the E2E product by its visible label.
        for option in product_select.options:
            if "E2E Test Widget" in option.text:
                product_select.select_by_visible_text(option.text)
                break
        driver.find_element(By.ID, "quantity").clear()
        driver.find_element(By.ID, "quantity").send_keys("2")
        driver.find_element(By.ID, "add-item").click()
        wait.until(EC.presence_of_element_located((By.XPATH, "//td[contains(text(),'E2E Test Widget')]")))
        driver.find_element(By.ID, "create-invoice").click()
        wait.until(EC.presence_of_element_located((By.XPATH, "//*[contains(text(),'Invoice created')]")))
        print("[e2e] create sale OK")

        # 4. Invoice list shows the generated invoice -------------------
        driver.get(f"{base_url}/sales")
        wait.until(EC.presence_of_element_located((By.XPATH, "//*[contains(text(),'INV-')]")))
        print("[e2e] invoice listed OK")

        # 5. Logout ------------------------------------------------------
        driver.find_element(By.CSS_SELECTOR, "form[action='/logout'] button").click()
        wait.until(EC.url_contains("/login"))
        print("[e2e] logout OK")

        print("\nE2E SMOKE PASSED")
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
    except Exception as exc:  # noqa: BLE001 - want a clean CI failure message
        traceback.print_exc()
        print(f"\nE2E SMOKE FAILED: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
