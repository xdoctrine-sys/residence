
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
- Cloudflare R2 for persistent media uploads in production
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
- Local dev keeps media files on disk unless `R2_ENABLED=True`.

## Railway Production Storage

To avoid losing uploads or the database on Railway redeploy:

1. Use Railway PostgreSQL and set `DATABASE_URL`
2. Use Cloudflare R2 for media uploads with these variables:

```env
R2_ENABLED=True
R2_ACCOUNT_ID=your-cloudflare-account-id
R2_BUCKET_NAME=your-bucket-name
R2_ACCESS_KEY_ID=your-r2-access-key
R2_SECRET_ACCESS_KEY=your-r2-secret-key
R2_PUBLIC_BASE_URL=https://pub-your-public-domain.r2.dev
```

Notes:

- `R2_PUBLIC_BASE_URL` should be the public bucket domain or custom domain
- Uploaded media will be stored under the `media/` prefix inside the bucket
- If `R2_ENABLED` is false or the credentials are incomplete, Django falls back to local filesystem storage

### Migrate existing local uploads to R2

After configuring R2, you can push the current local `media/` files into the configured storage:

```bash
python manage.py sync_media_to_storage --skip-existing
```

You can also sync only part of the media tree:

```bash
python manage.py sync_media_to_storage --prefix home/slides --skip-existing
```
