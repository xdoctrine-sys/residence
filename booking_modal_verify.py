import json
import os
import threading
import time
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path
from wsgiref.simple_server import make_server

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django

django.setup()

from django.contrib.auth import get_user_model
from django.contrib.staticfiles.handlers import StaticFilesHandler
from django.core.handlers.wsgi import WSGIHandler
from playwright.sync_api import sync_playwright

from bookings.models import Booking, SpecialPrice
from core.models import SiteSettings


BASE_URL = "http://127.0.0.1:8017"
ARTIFACTS_DIR = Path("artifacts") / "booking-modal-verify"
ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)


def get_chromium_executable():
    base = Path.home() / "AppData" / "Local" / "ms-playwright"
    candidates = sorted(base.glob("chromium-*/chrome-win64/chrome.exe"))
    if not candidates:
        raise FileNotFoundError("Playwright chromium executable not found.")
    return str(candidates[-1])


def prepare_data():
    settings = SiteSettings.load()
    settings.price_per_night = "1500.00"
    settings.currency = "OMR"
    settings.total_rooms = 20
    settings.booking_mode = SiteSettings.BookingMode.REQUEST_ONLY
    settings.pending_blocks_public = False
    settings.save()

    owner_model = get_user_model()
    owner, created = owner_model.objects.get_or_create(
        username="owner",
        defaults={"email": "owner@example.com", "is_staff": True, "is_superuser": True},
    )
    if created or not owner.is_staff or not owner.is_superuser:
        owner.is_staff = True
        owner.is_superuser = True
    owner.set_password("Owner123!")
    owner.save()

    SpecialPrice.objects.filter(name="Summer season").delete()
    SpecialPrice.objects.create(
        name="Summer season",
        start_date=date(2026, 7, 1),
        end_date=date(2026, 7, 5),
        price_per_night="2000.00",
        is_active=True,
        notes="Used by browser verification",
    )

    Booking.objects.filter(full_name__startswith="Browser Guest").delete()
    future_day = date(2026, 7, 10)
    Booking.objects.filter(full_name="Availability Probe").delete()
    Booking.objects.create(
        full_name="Availability Probe",
        phone="+212600000001",
        email="",
        rooms_count=18,
        guests_count=18,
        check_in=future_day,
        check_out=future_day + timedelta(days=1),
        nights_count=1,
        price_per_night_snapshot="1500.00",
        price_breakdown_snapshot=[],
        total_price="27000.00",
        payment_method=Booking.PaymentMethod.CASH,
        payment_status=Booking.PaymentStatus.UNPAID,
        status=Booking.Status.CONFIRMED,
    )


@contextmanager
def run_server():
    app = StaticFilesHandler(WSGIHandler())
    server = make_server("127.0.0.1", 8017, app)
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


def set_dates(page, check_in, check_out):
    page.evaluate(
        """([checkInValue, checkOutValue]) => {
            const checkIn = document.querySelector('#booking-form [name="check_in"]');
            const checkOut = document.querySelector('#booking-form [name="check_out"]');
            checkIn.value = checkInValue;
            checkOut.value = checkOutValue;
            document.getElementById('booking-check-in-display').textContent = checkInValue;
            document.getElementById('booking-check-out-display').textContent = checkOutValue;
            document.getElementById('booking-dates-help').textContent = 'Dates selected. Continue to review the price.';
        }""",
        [check_in, check_out],
    )


def capture_probe(page, suffix):
    probe = page.locator("#booking-modal").evaluate(
        """(el) => {
            const panel = el.querySelector('[data-booking-panel]');
            const content = el.querySelector('[data-booking-content]');
            return {
                bodyOverflow: window.getComputedStyle(document.body).overflow,
                panelOverflowY: window.getComputedStyle(panel).overflowY,
                panelClientHeight: panel.clientHeight,
                panelScrollHeight: panel.scrollHeight,
                contentOverflowY: window.getComputedStyle(content).overflowY,
                activeStep: Array.from(el.querySelectorAll('[data-booking-step]')).find((step) => !step.classList.contains('hidden'))?.dataset.bookingStep || null,
                priceTotal: document.getElementById('booking-price-total')?.textContent || null,
                successVisible: !document.querySelector('[data-booking-step="5"]').classList.contains('hidden'),
                hasWhatsappButton: el.innerText.includes('WhatsApp'),
                hasEmailField: !!el.querySelector('[name="email"]'),
                paymentText: document.getElementById('booking-success-payment')?.textContent || null,
            };
        }""",
    )
    print(f"MODAL_PROBE_{suffix} {json.dumps(probe)}")


def verify_public_flow(page, width, height, suffix, payment_method):
    page.goto(f"{BASE_URL}/", wait_until="networkidle")
    page.click(".js-open-booking")
    page.wait_for_timeout(500)

    assert page.locator('#booking-modal [name="email"]').count() == 0
    assert page.locator('#booking-modal text=WhatsApp').count() == 0

    page.click('[data-stepper-button][data-stepper-target="rooms_count"][data-stepper-delta="1"]')
    page.click('[data-stepper-button][data-stepper-target="rooms_count"][data-stepper-delta="-1"]')
    page.click('[data-stepper-button][data-stepper-target="guests_count"][data-stepper-delta="1"]')
    page.click('[data-stepper-button][data-stepper-target="guests_count"][data-stepper-delta="-1"]')
    page.fill('#booking-form [name="rooms_count"]', "2")
    page.fill('#booking-form [name="guests_count"]', "3")
    page.click("#booking-next-button")
    page.wait_for_timeout(300)

    set_dates(page, "2026-07-01", "2026-07-04")
    page.click("#booking-next-button")
    page.wait_for_timeout(900)
    assert "OMR" in (page.locator("#booking-price-total").text_content() or "")
    screenshot(page, f"booking-modal-{suffix}-step3.png")

    page.click("#booking-next-button")
    assert page.locator('#booking-form [name="email"]').count() == 0
    assert page.locator('[name="payment_method"]').count() == 2
    page.check(f'#booking-form input[name="payment_method"][value="{payment_method}"]')
    page.fill('#booking-form [name="full_name"]', f"Browser Guest {suffix}")
    page.fill('#booking-form [name="phone"]', "+96893333333")
    page.fill('#booking-form [name="customer_message"]', f"{payment_method} verification booking")
    page.click("#booking-submit-button")
    page.wait_for_timeout(900)

    page.wait_for_selector('[data-booking-step="5"]:not(.hidden)')
    success_text = page.locator('[data-booking-step="5"]').text_content() or ""
    if payment_method == "cash":
        assert "Cash payment" in success_text
    else:
        assert "Online payment" in success_text
        assert "not configured yet" in success_text

    screenshot(page, f"booking-modal-{suffix}-success.png")
    capture_probe(page, suffix)


def verify_dashboard(page):
    page.goto(f"{BASE_URL}/dashboard/login/", wait_until="networkidle")
    page.fill('input[name="username"]', "owner")
    page.fill('input[name="password"]', "Owner123!")
    page.click('button[type="submit"]')
    page.wait_for_url(f"{BASE_URL}/dashboard/")
    assert "OMR" in (page.text_content("body") or "")

    page.goto(f"{BASE_URL}/dashboard/bookings/", wait_until="networkidle")
    bookings_text = page.text_content("body") or ""
    assert "Cash payment" in bookings_text
    assert "Online payment" in bookings_text
    assert "Unpaid" in bookings_text
    assert "Pending" in bookings_text

    latest_online = Booking.objects.filter(full_name="Browser Guest 1280").latest("created_at")
    page.goto(f"{BASE_URL}/dashboard/bookings/{latest_online.pk}/", wait_until="networkidle")
    detail_text = page.text_content("body") or ""
    assert "Payment method" in detail_text
    assert "Payment status" in detail_text
    assert "Online payment" in detail_text
    assert "Pending" in detail_text


def main():
    prepare_data()
    with run_server():
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True, executable_path=get_chromium_executable())

            mobile_page = browser.new_page(viewport={"width": 390, "height": 844})
            verify_public_flow(mobile_page, 390, 844, "390", "cash")
            mobile_page.close()

            desktop_page = browser.new_page(viewport={"width": 1280, "height": 900})
            verify_public_flow(desktop_page, 1280, 900, "1280", "online")
            verify_dashboard(desktop_page)
            desktop_page.close()

            browser.close()


if __name__ == "__main__":
    main()
