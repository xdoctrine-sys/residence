from __future__ import annotations

import os
from pathlib import Path
import sys

BASE_DIR = Path(__file__).resolve().parents[1]
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

import django

django.setup()

from django.contrib.auth import get_user_model
from media_gallery.models import HomeSlide
from playwright.sync_api import sync_playwright


BASE_URL = 'http://127.0.0.1:8000'


def get_chromium_executable() -> str:
    base = Path.home() / 'AppData' / 'Local' / 'ms-playwright'
    candidates = sorted(base.glob('chromium-*/chrome-win64/chrome.exe'))
    if not candidates:
        raise FileNotFoundError('Playwright chromium executable not found.')
    return str(candidates[-1])


def ensure_probe_user() -> tuple[str, str]:
    user_model = get_user_model()
    username = 'railway_admin_probe'
    password = 'Admin123456!'
    user, _created = user_model.objects.get_or_create(
        username=username,
        defaults={
            'email': 'railway-admin@example.com',
            'is_staff': True,
            'is_superuser': True,
        },
    )
    user.is_staff = True
    user.is_superuser = True
    user.set_password(password)
    user.save()
    return username, password


def first_media_path() -> str | None:
    slide = HomeSlide.objects.exclude(image='').exclude(image__isnull=True).order_by('id').first()
    if not slide or not slide.image:
        return None
    return slide.image.url


def assert_ok(response, label: str) -> None:
    if response is None or not response.ok:
        status = None if response is None else response.status
        raise RuntimeError(f'{label} failed with status {status}.')


def main() -> None:
    username, password = ensure_probe_user()
    media_path = first_media_path()

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, executable_path=get_chromium_executable())
        page = browser.new_page(viewport={'width': 1280, 'height': 900})

        assert_ok(page.goto(f'{BASE_URL}/', wait_until='networkidle'), 'Home page')
        page.click('.js-open-booking')
        page.wait_for_timeout(300)
        if page.locator('#booking-modal').count() != 1:
            raise RuntimeError('Booking modal did not render.')

        assert_ok(page.goto(f'{BASE_URL}/dashboard/login/', wait_until='networkidle'), 'Dashboard login')
        page.fill('input[name="username"]', username)
        page.fill('input[name="password"]', password)
        page.click('button[type="submit"]')
        page.wait_for_url(f'{BASE_URL}/dashboard/')

        for path in ['/dashboard/', '/dashboard/settings/', '/dashboard/slides/', '/dashboard/bookings/']:
            assert_ok(page.goto(f'{BASE_URL}{path}', wait_until='networkidle'), path)

        assert_ok(page.goto(f'{BASE_URL}/static/js/public.js', wait_until='networkidle'), 'Static asset')
        if media_path:
            assert_ok(page.goto(f'{BASE_URL}{media_path}', wait_until='networkidle'), 'Media asset')

        browser.close()
    print('Local smoke check completed successfully.')


if __name__ == '__main__':
    main()
