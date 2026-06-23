import os
import threading
import time
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path
from wsgiref.simple_server import make_server

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
os.environ.setdefault("DEBUG", "True")

import django

django.setup()

from django.contrib.staticfiles.handlers import StaticFilesHandler
from django.core.handlers.wsgi import WSGIHandler
from playwright.sync_api import sync_playwright

from bookings.models import Booking, SpecialPrice
from core.models import SiteSettings


BASE_URL = "http://127.0.0.1:8018"
ARTIFACTS_DIR = Path(__file__).resolve().parent / "artifacts" / "booking-modal-mobile-verify"
ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)


def get_chromium_executable():
    base = Path.home() / "AppData" / "Local" / "ms-playwright"
    candidates = sorted(base.glob("chromium-*/chrome-win64/chrome.exe"))
    if not candidates:
        raise FileNotFoundError("Playwright chromium executable not found.")
    return str(candidates[-1])


def prepare_data():
    settings = SiteSettings.load()
    settings.price_per_night = "15.00"
    settings.currency = "OMR"
    settings.total_rooms = 20
    settings.booking_mode = SiteSettings.BookingMode.REQUEST_ONLY
    settings.pending_blocks_public = False
    settings.save()

    SpecialPrice.objects.filter(name="Summer season mobile verify").delete()

    Booking.objects.filter(full_name__startswith="Viewport Verify").delete()
    busy_day = date(2026, 7, 10)
    Booking.objects.filter(full_name="Mobile Availability Probe").delete()
    Booking.objects.create(
        full_name="Mobile Availability Probe",
        phone="+96890000001",
        email="",
        rooms_count=18,
        guests_count=18,
        check_in=busy_day,
        check_out=busy_day + timedelta(days=1),
        nights_count=1,
        price_per_night_snapshot="15.00",
        price_breakdown_snapshot=[],
        total_price="270.00",
        payment_method=Booking.PaymentMethod.CASH,
        payment_status=Booking.PaymentStatus.UNPAID,
        status=Booking.Status.CONFIRMED,
    )


@contextmanager
def run_server():
    app = StaticFilesHandler(WSGIHandler())
    server = make_server("127.0.0.1", 8018, app)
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
    print(f"SCREENSHOT {path}", flush=True)


def click_date(page, date_str):
    if page.locator(f'#booking-calendar .fc-daygrid-day[data-date="{date_str}"]').count() == 0:
        page.click('#booking-calendar .fc-next-button')
        page.wait_for_timeout(250)
    page.locator(f'#booking-calendar .fc-daygrid-day[data-date="{date_str}"] .fc-daygrid-day-number').click()


def verify_viewport(page, width, height, suffix):
    page.goto(f"{BASE_URL}/", wait_until="networkidle")
    page.click(".js-open-booking")
    page.wait_for_timeout(400)

    page.click('[data-stepper-button][data-stepper-target="rooms_count"][data-stepper-delta="1"]')
    page.click('[data-stepper-button][data-stepper-target="guests_count"][data-stepper-delta="1"]')
    page.click("#booking-next-button")
    page.wait_for_timeout(500)

    row_count = page.locator(".booking-date-summary-row").evaluate(
        "(el) => window.getComputedStyle(el).gridTemplateColumns.split(' ').length"
    )
    print(f"DATE_ROW_COLUMNS_{suffix} {row_count}", flush=True)

    click_date(page, "2026-07-01")
    page.wait_for_timeout(250)
    click_date(page, "2026-07-04")
    page.wait_for_timeout(500)

    footer_probe = page.locator("#booking-modal").evaluate(
        """(el) => {
            const panel = el.querySelector('.booking-panel');
            const content = el.querySelector('.booking-content');
            const footer = el.querySelector('.booking-footer');
            const rooms = el.querySelector('[name="rooms_count"]');
            const guests = el.querySelector('[name="guests_count"]');
            return {
              bodyLocked: document.body.classList.contains('booking-modal-open'),
              panelHeight: panel.clientHeight,
              contentOverflowY: window.getComputedStyle(content).overflowY,
              footerPosition: window.getComputedStyle(footer).position,
              roomsFontSize: window.getComputedStyle(rooms).fontSize,
              guestsFontSize: window.getComputedStyle(guests).fontSize,
              checkIn: document.getElementById('booking-check-in-display').textContent,
              checkOut: document.getElementById('booking-check-out-display').textContent,
            };
        }"""
    )
    print(f"FOOTER_PROBE_{suffix} {footer_probe}", flush=True)

    screenshot(page, f"booking-modal-{suffix}-step2.png")

    page.click("#booking-next-button")
    page.wait_for_timeout(900)
    screenshot(page, f"booking-modal-{suffix}-step3.png")

    if width >= 768:
        layout_probe = page.locator("#booking-modal").evaluate(
            """(el) => {
                const panel = el.querySelector('.booking-panel');
                const content = el.querySelector('.booking-content');
                return {
                  panelOverflowY: window.getComputedStyle(panel).overflowY,
                  contentOverflowY: window.getComputedStyle(content).overflowY,
                  contentScrollHeight: content.scrollHeight,
                  contentClientHeight: content.clientHeight,
                };
            }"""
        )
        print(f"DESKTOP_PROBE_{suffix} {layout_probe}", flush=True)


def main():
    prepare_data()
    with run_server():
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True, executable_path=get_chromium_executable())
            for width, height, suffix in [
                (390, 844, "390"),
                (430, 932, "430"),
                (768, 1024, "768"),
                (1280, 900, "1280"),
            ]:
                page = browser.new_page(viewport={"width": width, "height": height})
                verify_viewport(page, width, height, suffix)
                page.close()
            browser.close()


if __name__ == "__main__":
    main()
