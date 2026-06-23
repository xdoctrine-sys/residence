import os
import threading
import time
import traceback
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


BASE_URL = "http://127.0.0.1:8015"
ARTIFACTS_DIR = Path("artifacts") / "mobile-dashboard-verify"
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

    user, _ = user_model.objects.get_or_create(
        username="verifyuser",
        defaults={"email": "verifyuser@example.com"},
    )
    user.is_staff = False
    user.is_superuser = False
    user.set_password("testpass123")
    user.save()


@contextmanager
def run_server():
    app = StaticFilesHandler(WSGIHandler())
    server = make_server("127.0.0.1", 8015, app)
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


def get_style(page, selector):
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


def login(page, username, password):
    page.goto(f"{BASE_URL}/dashboard/login/", wait_until="networkidle")
    page.fill('input[name="username"]', username)
    page.fill('input[name="password"]', password)
    page.click('button[type="submit"]')
    page.wait_for_load_state("networkidle")


def main():
    ensure_users()
    with run_server():
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True, executable_path=get_chromium_executable())
            try:
                print("STEP anon")
                anon_page = browser.new_page(viewport={"width": 390, "height": 844})
                anon_page.goto(f"{BASE_URL}/dashboard/", wait_until="networkidle")
                print("ANON_URL", anon_page.url)
                anon_page.goto(f"{BASE_URL}/dashboard/login/", wait_until="networkidle")
                screenshot(anon_page, "login-390-anon.png")

                print("STEP normal")
                normal_page = browser.new_page(viewport={"width": 390, "height": 844})
                login(normal_page, "verifyuser", "testpass123")
                print("NORMAL_URL", normal_page.url)
                print("NORMAL_HAS_403", "403" in normal_page.content())

                print("STEP mobile")
                mobile = browser.new_page(viewport={"width": 390, "height": 844})
                login(mobile, "admin", "Admin123!")
                mobile.goto(f"{BASE_URL}/dashboard/", wait_until="networkidle")
                mobile.click("#dashboard-mobile-menu-toggle")
                mobile.wait_for_timeout(300)
                print("MOBILE_DRAWER_OPEN", mobile.locator("#dashboard-mobile-sidebar").evaluate("el => el.classList.contains('is-open')"))
                screenshot(mobile, "home-390-drawer.png")
                mobile.click('[data-dashboard-nav-link][href="/dashboard/calendar/"]')
                mobile.wait_for_load_state("networkidle")
                print("MOBILE_DRAWER_CLOSED_AFTER_LINK", mobile.locator("#dashboard-mobile-sidebar").evaluate("el => !el.classList.contains('is-open')"))
                screenshot(mobile, "calendar-390.png")
                mobile.goto(f"{BASE_URL}/dashboard/bookings/", wait_until="networkidle")
                screenshot(mobile, "bookings-390.png")
                mobile.goto(f"{BASE_URL}/dashboard/slides/", wait_until="networkidle")
                screenshot(mobile, "slides-390.png")
                mobile.goto(f"{BASE_URL}/dashboard/settings/", wait_until="networkidle")
                screenshot(mobile, "settings-390.png")
                print("STYLE settings.input", get_style(mobile, 'input[name="residence_name"]'))
                print("STEP tablet")
                tablet = browser.new_page(viewport={"width": 768, "height": 1024})
                login(tablet, "admin", "Admin123!")
                tablet.goto(f"{BASE_URL}/dashboard/", wait_until="networkidle")
                screenshot(tablet, "home-768.png")
                tablet.goto(f"{BASE_URL}/dashboard/calendar/", wait_until="networkidle")
                screenshot(tablet, "calendar-768.png")

                print("STEP desktop")
                desktop = browser.new_page(viewport={"width": 1280, "height": 900})
                login(desktop, "admin", "Admin123!")
                desktop.goto(f"{BASE_URL}/dashboard/", wait_until="networkidle")
                screenshot(desktop, "home-1280.png")

                print("STEP public")
                public_page = browser.new_page(viewport={"width": 390, "height": 844})
                public_page.goto(f"{BASE_URL}/", wait_until="networkidle")
                screenshot(public_page, "public-home-390.png")
                print("STYLE public.body", get_style(public_page, "body"))
            except Exception:
                print("TRACEBACK_START")
                print(traceback.format_exc())
                print("TRACEBACK_END")
            finally:
                browser.close()


if __name__ == "__main__":
    main()
