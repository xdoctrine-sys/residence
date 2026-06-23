import os
import threading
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

from bookings.models import Booking
from media_gallery.models import HomeSlide


BASE_URL = "http://127.0.0.1:8011"
ARTIFACTS_DIR = Path("artifacts") / "frontend-audit"
ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)


def get_chromium_executable():
    base = Path.home() / "AppData" / "Local" / "ms-playwright"
    candidates = sorted(base.glob("chromium-*/chrome-win64/chrome.exe"))
    if not candidates:
        raise FileNotFoundError("Playwright chromium executable not found.")
    return str(candidates[-1])


def build_test_image():
    image = Image.new("RGB", (1600, 900), color=(8, 15, 34))
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, 1600, 170), fill=(163, 230, 53))
    draw.rectangle((0, 730, 1600, 900), fill=(245, 158, 11))
    draw.rounded_rectangle((120, 220, 1480, 680), radius=48, fill=(30, 41, 59), outline=(255, 255, 255), width=10)
    draw.ellipse((1080, 280, 1360, 560), fill=(59, 130, 246))
    draw.text((170, 310), "QA Visual Slide", fill=(255, 255, 255))
    draw.text((170, 390), "Uploaded media should be visible on home", fill=(226, 232, 240))
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def ensure_admin():
    user_model = get_user_model()
    if not user_model.objects.filter(username="admin").exists():
        user_model.objects.create_superuser("admin", "admin@example.com", "Admin123!")


def create_temp_slide():
    upload = SimpleUploadedFile("frontend-audit-slide.png", build_test_image(), content_type="image/png")
    return HomeSlide.objects.create(
        title="QA Visual Slide",
        subtitle="Audit slide",
        sort_order=0,
        is_active=True,
        image=upload,
    )


def create_temp_booking():
    return Booking.objects.create(
        full_name="QA Pending Booking",
        phone="+212600000000",
        email="qa@example.com",
        rooms_count=2,
        guests_count=3,
        check_in="2026-07-10",
        check_out="2026-07-12",
        nights_count=2,
        price_per_night_snapshot="1500.00",
        total_price="6000.00",
        status=Booking.Status.PENDING,
        customer_message="Frontend audit booking",
    )


@contextmanager
def run_server():
    app = StaticFilesHandler(WSGIHandler())
    server = make_server("127.0.0.1", 8011, app)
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


def log_style(page, selector, label):
    style = page.locator(selector).evaluate(
        """(el) => {
            const css = window.getComputedStyle(el);
            return {
              backgroundColor: css.backgroundColor,
              color: css.color,
              borderColor: css.borderColor,
            };
        }"""
    )
    print(f"STYLE {label} {style}")


def main():
    ensure_admin()
    # Clean older QA objects first.
    Booking.objects.filter(full_name="QA Pending Booking").delete()
    HomeSlide.objects.filter(title="QA Visual Slide").delete()

    temp_slide = create_temp_slide()
    temp_booking = create_temp_booking()
    responses = []
    failures = []
    console_errors = []

    try:
        with run_server():
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(headless=True, executable_path=get_chromium_executable())
                page = browser.new_page(viewport={"width": 1440, "height": 1200})

                page.on("response", lambda response: responses.append((response.status, response.url)))
                page.on("requestfailed", lambda request: failures.append((request.url, request.failure)))
                page.on("console", lambda message: console_errors.append((message.type, message.text)) if message.type == "error" else None)

                response = page.goto(f"{BASE_URL}/dashboard/login/", wait_until="networkidle")
                print("SOURCE_HAS_DASHBOARD_MARKER", "DASHBOARD_BASE_VERSION_2026_06_FIX" in response.text())
                screenshot(page, "dashboard-login.png")
                log_style(page, 'input[name="username"]', "login.username")

                page.fill('input[name="username"]', "admin")
                page.fill('input[name="password"]', "Admin123!")
                page.click('button[type="submit"]')
                page.wait_for_url(f"{BASE_URL}/dashboard/")

                response = page.goto(f"{BASE_URL}/dashboard/settings/", wait_until="networkidle")
                print("SETTINGS_SOURCE_HAS_MARKER", "DASHBOARD_BASE_VERSION_2026_06_FIX" in response.text())
                screenshot(page, "dashboard-settings.png")
                log_style(page, 'input[name="residence_name"]', "settings.residence_name")
                log_style(page, 'select[name="booking_mode"]', "settings.booking_mode")
                log_style(page, 'textarea[name="seo_meta_description"]', "settings.seo_meta_description")

                page.goto(f"{BASE_URL}/dashboard/slides/add/", wait_until="networkidle")
                screenshot(page, "dashboard-slides-add.png")
                log_style(page, 'input[name="title"]', "slides_add.title")
                log_style(page, 'input[name="image"]', "slides_add.image")

                page.goto(f"{BASE_URL}/dashboard/slides/{temp_slide.pk}/edit/", wait_until="networkidle")
                screenshot(page, "dashboard-slides-edit.png")

                page.goto(f"{BASE_URL}/dashboard/calendar/", wait_until="networkidle")
                screenshot(page, "dashboard-calendar.png")
                log_style(page, 'input[name="start_date"]', "calendar.start_date")

                page.goto(f"{BASE_URL}/dashboard/slides/", wait_until="networkidle")
                screenshot(page, "dashboard-slides-list.png")
                slide_src = page.locator('img[alt="QA Visual Slide"]').first.get_attribute("src")
                print("SLIDES_LIST_QA_SRC", slide_src)

                page.goto(f"{BASE_URL}/dashboard/", wait_until="networkidle")
                page.click("#enable-sound-alerts")
                page.wait_for_timeout(1100)
                badge_text = page.locator("[data-notification-count]").first.inner_text()
                screenshot(page, "dashboard-notification-active.png")
                print("NOTIFICATION_BADGE", badge_text)
                print("NOTIFICATION_PANEL_VISIBLE", page.locator("#dashboard-notification-panel").evaluate("el => !el.hidden"))
                page.click("#notification-stop-sound")
                page.wait_for_timeout(300)
                screenshot(page, "dashboard-notification-stopped.png")
                print("NOTIFICATION_STATE_AFTER_STOP", page.locator("#notification-sound-state").inner_text())
                page.click("#notification-acknowledge")
                page.wait_for_timeout(500)
                print("NOTIFICATION_PANEL_HIDDEN_AFTER_ACK", page.locator("#dashboard-notification-panel").evaluate("el => el.hidden"))

                page.goto(f"{BASE_URL}/", wait_until="networkidle")
                screenshot(page, "public-home-slide.png")
                hero_src = page.locator(".js-hero-slide img").first.get_attribute("src")
                print("HOME_QA_HERO_SRC", hero_src)

                interesting = [
                    (status, url)
                    for status, url in responses
                    if any(
                        token in url
                        for token in [
                            "cdn.tailwindcss.com",
                            "preline",
                            "fullcalendar",
                            "/static/dashboard/dashboard.css",
                            "/static/css/app.css",
                            "/dashboard/api/notifications/pending-bookings/",
                            "/media/",
                        ]
                    )
                ]
                for status, url in interesting:
                    print(f"NETWORK {status} {url}")

                print("REQUESTED_INVALID_FULLCALENDAR_CSS", any("fullcalendar@6.1.15/main.min.css" in url for _, url in responses))
                print("FAILED_REQUESTS", failures)
                print("CONSOLE_ERRORS", console_errors)
                browser.close()
    finally:
        temp_booking.delete()
        temp_slide.delete()


if __name__ == "__main__":
    main()
