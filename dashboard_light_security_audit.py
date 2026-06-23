import os
import threading
import traceback
import time
from contextlib import contextmanager
from io import BytesIO
from pathlib import Path
from wsgiref.simple_server import make_server

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django

django.setup()

from django.contrib.auth import get_user_model
from django.contrib.staticfiles.handlers import StaticFilesHandler
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.handlers.wsgi import WSGIHandler
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

from media_gallery.models import HomeSlide


BASE_URL = "http://127.0.0.1:8012"
ARTIFACTS_DIR = Path("artifacts") / "dashboard-light-security"
ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)


def get_chromium_executable():
    base = Path.home() / "AppData" / "Local" / "ms-playwright"
    candidates = sorted(base.glob("chromium-*/chrome-win64/chrome.exe"))
    if not candidates:
        raise FileNotFoundError("Playwright chromium executable not found.")
    return str(candidates[-1])


def build_test_image():
    image = Image.new("RGB", (1400, 800), color=(8, 15, 34))
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, 1400, 180), fill=(37, 99, 235))
    draw.rectangle((0, 620, 1400, 800), fill=(245, 158, 11))
    draw.rounded_rectangle((110, 220, 1290, 580), radius=40, fill=(30, 41, 59), outline=(255, 255, 255), width=8)
    draw.text((180, 320), "Dashboard visual audit slide", fill=(255, 255, 255))
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def ensure_users():
    user_model = get_user_model()
    user_model.objects.update_or_create(
        username="admin",
        defaults={"email": "admin@example.com", "is_staff": True, "is_superuser": True},
    )
    admin = user_model.objects.get(username="admin")
    admin.set_password("Admin123!")
    admin.save()

    normal_user, _ = user_model.objects.update_or_create(
        username="normaluser",
        defaults={"email": "normal@example.com", "is_staff": False, "is_superuser": False},
    )
    normal_user.set_password("testpass123")
    normal_user.save()


def create_temp_slide():
    upload = SimpleUploadedFile("dashboard-audit-slide.png", build_test_image(), content_type="image/png")
    return HomeSlide.objects.create(
        title="Dashboard Audit Slide",
        subtitle="Used for list preview validation",
        sort_order=0,
        is_active=True,
        image=upload,
    )


@contextmanager
def run_server():
    app = StaticFilesHandler(WSGIHandler())
    server = make_server("127.0.0.1", 8012, app)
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


def login_from_protected(page, username, password):
    page.goto(f"{BASE_URL}/dashboard/", wait_until="networkidle")
    page.fill('input[name="username"]', username)
    page.fill('input[name="password"]', password)
    page.click('button[type="submit"]')
    page.wait_for_load_state("networkidle")


def main():
    ensure_users()
    HomeSlide.objects.filter(title="Dashboard Audit Slide").delete()
    temp_slide = create_temp_slide()

    try:
        with run_server():
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(headless=True, executable_path=get_chromium_executable())
                try:
                    anon_context = browser.new_context(viewport={"width": 1440, "height": 1200})
                    anon_page = anon_context.new_page()
                    anon_page.goto(f"{BASE_URL}/dashboard/", wait_until="networkidle")
                    print("ANON_DASHBOARD_FINAL_URL", anon_page.url)
                    screenshot(anon_page, "dashboard-login-anon.png")

                    normal_context = browser.new_context(viewport={"width": 1440, "height": 1200})
                    normal_page = normal_context.new_page()
                    login_from_protected(normal_page, "normaluser", "testpass123")
                    print("NORMAL_USER_FINAL_URL", normal_page.url)
                    print("NORMAL_USER_HAS_403_TEXT", "403" in normal_page.content() or "PermissionDenied" in normal_page.content())

                    staff_context = browser.new_context(viewport={"width": 1440, "height": 1200})
                    staff_page = staff_context.new_page()
                    login_from_protected(staff_page, "admin", "Admin123!")
                    print("STAFF_FINAL_URL", staff_page.url)

                    staff_page.goto(f"{BASE_URL}/dashboard/", wait_until="networkidle")
                    screenshot(staff_page, "dashboard-home.png")
                    print("STYLE dashboard.body", get_style(staff_page, "body"))
                    print("STYLE dashboard.first_card", get_style(staff_page, ".glass-card"))

                    staff_page.goto(f"{BASE_URL}/dashboard/settings/", wait_until="networkidle")
                    screenshot(staff_page, "dashboard-settings.png")
                    print("STYLE settings.input", get_style(staff_page, 'input[name="residence_name"]'))

                    staff_page.goto(f"{BASE_URL}/dashboard/calendar/", wait_until="networkidle")
                    screenshot(staff_page, "dashboard-calendar.png")

                    staff_page.goto(f"{BASE_URL}/dashboard/slides/", wait_until="networkidle")
                    screenshot(staff_page, "dashboard-slides.png")

                    public_page = browser.new_page(viewport={"width": 1440, "height": 1200})
                    public_page.goto(f"{BASE_URL}/", wait_until="networkidle")
                    screenshot(public_page, "public-home.png")
                    print("STYLE public.body", get_style(public_page, "body"))
                except Exception:
                    print("AUDIT_TRACEBACK_START")
                    print(traceback.format_exc())
                    print("AUDIT_TRACEBACK_END")
                finally:
                    browser.close()
    finally:
        temp_slide.delete()


if __name__ == "__main__":
    main()
