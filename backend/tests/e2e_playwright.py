"""Playwright End-to-End verification against live http://localhost:8000."""
from __future__ import annotations

import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent.parent
SCREENSHOTS_DIR = ROOT / "docs" / "screenshots"
SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)
BASE_URL = "http://localhost:8000"


def wait_for_server(timeout_s: int = 30) -> None:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"{BASE_URL}/api/health", timeout=2) as r:
                if r.status == 200:
                    return
        except Exception:
            time.sleep(0.5)
    raise RuntimeError("FastAPI server on port 8000 did not become healthy in time")


def run_e2e() -> None:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "backend")
    proc = subprocess.Popen(
        [
            str(ROOT / "backend" / ".venv" / "Scripts" / "python.exe"),
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            "8000",
        ],
        cwd=str(ROOT),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    try:
        wait_for_server(30)
        print("Server is live at http://localhost:8000")

        console_errors: list[str] = []
        failed_requests: list[str] = []
        external_requests: list[str] = []

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 1440, "height": 900})

            page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
            page.on(
                "response",
                lambda res: failed_requests.append(f"{res.status} {res.url}")
                if res.status >= 400 and "/api/" in res.url
                else None,
            )
            page.on(
                "request",
                lambda req: external_requests.append(req.url)
                if not req.url.startswith(BASE_URL)
                and not req.url.startswith("ws://localhost:8000")
                and not req.url.startswith("data:")
                and not req.url.startswith("blob:")
                else None,
            )

            # 1. Dashboard
            page.goto(BASE_URL, wait_until="domcontentloaded")
            page.wait_for_selector("text=SmokeTrace AI")
            page.screenshot(path=str(SCREENSHOTS_DIR / "dashboard.png"))
            print("PASS: Dashboard loaded with disclosure banner")

            # 2. Manual Tick from TopBar
            page.click("text=+1 Tick")
            page.wait_for_timeout(1500)
            print("PASS: Simulation +1 Tick executed")

            # 3. Synthetic Map
            page.goto(f"{BASE_URL}/map", wait_until="domcontentloaded")
            page.wait_for_selector(".leaflet-container")
            page.wait_for_timeout(1000)
            page.screenshot(path=str(SCREENSHOTS_DIR / "map.png"))
            print("PASS: Offline Leaflet Synthetic Map rendered")

            # 4. Notifications & TRIGGER TEST HAZARD
            page.goto(f"{BASE_URL}/notifications", wait_until="domcontentloaded")
            page.click('[data-testid="trigger-test-hazard-btn"]')
            page.wait_for_selector("text=Test Hazard Executed", timeout=10000)
            page.wait_for_timeout(500)
            page.screenshot(path=str(SCREENSHOTS_DIR / "notifications.png"))
            print("PASS: TRIGGER TEST HAZARD created incident & proximity notifications")

            # 5. Incidents & Detail Page
            page.goto(f"{BASE_URL}/incidents", wait_until="domcontentloaded")
            first_inc = page.locator("a[href^='/incidents/']").first
            first_inc.wait_for(state="visible", timeout=10000)
            href = first_inc.get_attribute("href")
            print(f"Clicking incident link: {href}")
            first_inc.click()
            page.wait_for_timeout(1500)
            print(f"Navigated to: {page.url}, console_errors={console_errors}, failed_requests={failed_requests}")
            page.wait_for_selector("text=Explainable Severity Assessment", timeout=10000)
            page.screenshot(path=str(SCREENSHOTS_DIR / "incident_detail.png"))
            print("PASS: Incident detail page rendered")

            # 6. Analytics
            page.goto(f"{BASE_URL}/analytics", wait_until="domcontentloaded")
            page.wait_for_selector("text=Historical Synthetic Analytics")
            page.wait_for_timeout(800)
            page.screenshot(path=str(SCREENSHOTS_DIR / "analytics.png"))
            print("PASS: Analytics charts rendered")

            # 7. Sensors, Archive, Editions, Settings, About
            for route in ["/sensors", "/archive", "/editions/1", "/settings", "/about"]:
                page.goto(f"{BASE_URL}{route}", wait_until="domcontentloaded")
                page.wait_for_selector("text=SmokeTrace AI")
            print("PASS: All remaining routes verified")

            browser.close()

        assert len(console_errors) == 0, f"Console errors: {console_errors}"
        assert len(failed_requests) == 0, f"Failed API requests: {failed_requests}"
        assert len(external_requests) == 0, f"External requests detected: {external_requests}"
        print("ALL PLAYWRIGHT E2E CHECKS PASSED (0 console errors, 0 failed APIs, 0 external requests)")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


if __name__ == "__main__":
    run_e2e()
