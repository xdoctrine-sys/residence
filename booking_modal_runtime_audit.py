import os
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from wsgiref.simple_server import make_server

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django

django.setup()

from django.contrib.staticfiles.handlers import StaticFilesHandler
from django.core.handlers.wsgi import WSGIHandler
from playwright.sync_api import sync_playwright


BASE_URL = "http://127.0.0.1:8016"
ARTIFACTS_DIR = Path("artifacts") / "booking-modal-runtime-audit"
ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)


def get_chromium_executable():
    base = Path.home() / "AppData" / "Local" / "ms-playwright"
    candidates = sorted(base.glob("chromium-*/chrome-win64/chrome.exe"))
    if not candidates:
        raise FileNotFoundError("Playwright chromium executable not found.")
    return str(candidates[-1])


@contextmanager
def run_server():
    app = StaticFilesHandler(WSGIHandler())
    server = make_server("127.0.0.1", 8016, app)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        time.sleep(1)
        yield
    finally:
        server.shutdown()
        thread.join(timeout=5)


def screenshot(page, name):
    path = ARTIFACTS_DIR / name
    page.screenshot(path=str(path), full_page=True)
    print(f"SCREENSHOT {path}")


def main():
    with run_server():
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True, executable_path=get_chromium_executable())
            for width, height, suffix in [(390, 844, "390"), (1280, 900, "1280")]:
                page = browser.new_page(viewport={"width": width, "height": height})
                page.goto(f"{BASE_URL}/", wait_until="networkidle")
                page.click(".js-open-booking")
                page.wait_for_timeout(1200)
                page.fill('#booking-form [name="rooms_count"]', "2")
                page.fill('#booking-form [name="guests_count"]', "3")
                page.wait_for_timeout(800)
                modal_probe = page.locator("#booking-modal").evaluate(
                    """(el) => ({
                      probe: el.dataset.bookingProbe || null,
                      panelOverflowY: window.getComputedStyle(el.querySelector('[data-booking-panel]')).overflowY,
                      panelClientHeight: el.querySelector('[data-booking-panel]').clientHeight,
                      panelScrollHeight: el.querySelector('[data-booking-panel]').scrollHeight
                    })"""
                )
                print(f"MODAL_PROBE_{suffix}", modal_probe)
                price_response = page.evaluate(
                    """async () => {
                      const response = await fetch('/api/price/?check_in=2026-07-01&check_out=2026-07-04&rooms_count=2');
                      return await response.json();
                    }"""
                )
                print(f"PRICE_API_{suffix}", price_response)
                availability_response = page.evaluate(
                    """async () => {
                      const response = await fetch('/api/availability/?rooms_count=3');
                      const data = await response.json();
                      return {
                        eventsCount: (data.events || []).length,
                        firstEvent: (data.events || [])[0] || null
                      };
                    }"""
                )
                print(f"AVAILABILITY_API_{suffix}", availability_response)
                screenshot(page, f"booking-modal-{suffix}.png")
                page.close()
            browser.close()


if __name__ == "__main__":
    main()
