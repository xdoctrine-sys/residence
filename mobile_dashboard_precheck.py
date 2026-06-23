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


BASE_URL = "http://127.0.0.1:8014"
ARTIFACTS_DIR = Path("artifacts") / "mobile-dashboard-precheck"
ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)


def get_chromium_executable():
    base = Path.home() / "AppData" / "Local" / "ms-playwright"
    candidates = sorted(base.glob("chromium-*/chrome-win64/chrome.exe"))
    if not candidates:
        raise FileNotFoundError("Playwright chromium executable not found.")
    return str(candidates[-1])


def ensure_users():
    user_model = get_user_model()
    admin, _ = user_model.objects.get_or_create(
        username="admin",
        defaults={"email": "admin@example.com", "is_staff": True, "is_superuser": True},
    )
    admin.is_staff = True
    admin.is_superuser = True
    admin.set_password("Admin123!")
    admin.save()

    normal, _ = user_model.objects.get_or_create(
        username="mobileuser",
        defaults={"email": "mobileuser@example.com"},
    )
    normal.is_staff = False
    normal.is_superuser = False
    normal.set_password("testpass123")
    normal.save()


@contextmanager
def run_server():
    app = StaticFilesHandler(WSGIHandler())
    server = make_server("127.0.0.1", 8014, app)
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
    ensure_users()
    with run_server():
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True, executable_path=get_chromium_executable())

            anon = browser.new_context(viewport={"width": 390, "height": 844})
            anon_page = anon.new_page()
            anon_page.goto(f"{BASE_URL}/dashboard/", wait_until="networkidle")
            print("ANON_URL", anon_page.url)

            normal = browser.new_context(viewport={"width": 390, "height": 844})
            normal_page = normal.new_page()
            normal_page.goto(f"{BASE_URL}/dashboard/login/", wait_until="networkidle")
            normal_page.fill('input[name="username"]', "mobileuser")
            normal_page.fill('input[name="password"]', "testpass123")
            normal_page.click('button[type="submit"]')
            normal_page.wait_for_load_state("networkidle")
            print("NORMAL_URL", normal_page.url)
            print("NORMAL_HAS_403", "403" in normal_page.content())

            staff = browser.new_context(viewport={"width": 390, "height": 844})
            staff_page = staff.new_page()
            staff_page.goto(f"{BASE_URL}/dashboard/login/", wait_until="networkidle")
            staff_page.fill('input[name="username"]', "admin")
            staff_page.fill('input[name="password"]', "Admin123!")
            staff_page.click('button[type="submit"]')
            staff_page.wait_for_url(f"{BASE_URL}/dashboard/")

            for width, height, suffix in [(390, 844, "390"), (768, 1024, "768"), (1280, 900, "1280")]:
                page = browser.new_page(viewport={"width": width, "height": height}, storage_state=staff.storage_state())
                for route, label in [
                    ("/dashboard/", "home"),
                    ("/dashboard/bookings/", "bookings"),
                    ("/dashboard/calendar/", "calendar"),
                    ("/dashboard/slides/", "slides"),
                    ("/dashboard/settings/", "settings"),
                    ("/dashboard/login/", "login"),
                ]:
                    page.goto(f"{BASE_URL}{route}", wait_until="networkidle")
                    screenshot(page, f"{label}-{suffix}.png")
                page.close()

            public = browser.new_page(viewport={"width": 390, "height": 844})
            public.goto(f"{BASE_URL}/", wait_until="networkidle")
            screenshot(public, "public-home-390.png")

            browser.close()


if __name__ == "__main__":
    main()
