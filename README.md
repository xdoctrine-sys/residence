
# Luxury Residence Booking Platform

Premium Django reservation platform for a luxury residence with:

- immersive full-screen public homepage (onboarding-style)
- contact screen
- booking modal with FullCalendar and capacity-aware availability
- owner dashboard with booking, calendar, slide, and settings management
- PWA-ready dashboard shell
- optional Web Push notifications

## Stack

- Django
- Django templates
- Tailwind CSS via CDN
- Preline UI via CDN
- FullCalendar JS
- SQLite locally
- PostgreSQL via `DATABASE_URL` in production
- WhiteNoise for static files

## Local install

1. Create and activate a Python environment.
2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Copy environment file:

```bash
cp .env.example .env
```

4. Run migrations and seed demo data:

```bash
python manage.py makemigrations
python manage.py migrate
python manage.py seed_demo_data
```

5. Start server:

```bash
python manage.py runserver
```

## Demo access

- Dashboard URL: `/dashboard/`
- Username: `owner`
- Password: `Owner123!`

## Main URLs

- `/`
- `/contact/`
- `/api/availability/`
- `/api/price/`
- `/api/bookings/create/`
- `/dashboard/`

## Notes

- Web Push fails gracefully when `pywebpush` or VAPID keys are missing.
- Demo seed creates settings, 3 home slides, sample bookings, and blocked dates.
- PWA manifest and service worker are exposed under `/pwa/`.
