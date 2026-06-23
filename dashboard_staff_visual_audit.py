import os
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from wsgiref.simple_server import make_server

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django

django.setup()

from django.contrib.auth import get_user_model
from django.contrib.staticfiles.handlers import StaticFilesHandler
from django.core.handlers.wsgi import WSGIHandler
from playwright.sync_api import sync_playwright


BASE_URL = "http://127.0.0.1:8013"
ARTIFACTS_DIR = Path("artifacts") / "dashboard-staff-visual"
ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)


def get_chromium_executable():
    base = Path.home() / "AppData" / "Local" / "ms-playwright"
    candidates = sorted(base.glob("chromium-*/chrome-win64/chrome.exe"))
    if not candidates:
        raise FileNotFoundError("Playwright chromium executable not found.")
    return str(candidates[-1])


def ensure_admin():
    user_model = get_user_model()
    user_model.objects.update_or_create(
        username="admin",
        defaults={"email": "admin@example.com", "is_staff": True, "is_superuser": True},
    )
    admin = user_model.objects.get(username="admin")
    admin.set_password("Admin123!")
    admin.save()


@contextmanager
def run_server():
    app = StaticFilesHandler(WSGIHandler())
    server = make_server("127.0.0.1", 8013, app)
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


def style(page, selector):
    return page.locator(selector).first.evaluate(
        """(el) => {
            const css = window.getComputedStyle(el);
            return {
              backgroundColor: css.backgroundColor,
              color: css.color,
              borderColor: css.borderColor
            };
        }"""
    )


def main():
    ensure_admin()
    with run_server():
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True, executable_path=get_chromium_executable())
            page = browser.new_page(viewport={"width": 1440, "height": 1200})
            page.goto(f"{BASE_URL}/dashboard/", wait_until="networkidle")
            page.fill('input[name="username"]', "admin")
            page.fill('input[name="password"]', "Admin123!")
            page.click('button[type="submit"]')
            page.wait_for_url(f"{BASE_URL}/dashboard/")

            page.goto(f"{BASE_URL}/dashboard/", wait_until="networkidle")
            screenshot(page, "dashboard-home.png")
            print("STYLE dashboard.body", style(page, "body"))
            print("STYLE dashboard.card", style(page, ".glass-card"))

            page.goto(f"{BASE_URL}/dashboard/settings/", wait_until="networkidle")
            screenshot(page, "dashboard-settings.png")
            print("STYLE settings.input", style(page, 'input[name="residence_name"]'))

            page.goto(f"{BASE_URL}/dashboard/slides/", wait_until="networkidle")
            screenshot(page, "dashboard-slides.png")

            page.goto(f"{BASE_URL}/dashboard/calendar/", wait_until="networkidle")
            screenshot(page, "dashboard-calendar.png")

            page.goto(f"{BASE_URL}/dashboard/login/", wait_until="networkidle")
            screenshot(page, "dashboard-login.png")

            public_page = browser.new_page(viewport={"width": 1440, "height": 1200})
            public_page.goto(f"{BASE_URL}/", wait_until="networkidle")
            screenshot(public_page, "public-home.png")
            print("STYLE public.body", style(public_page, "body"))

            browser.close()


if __name__ == "__main__":
    main()
