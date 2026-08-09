
from pathlib import Path
from urllib.parse import urlparse

import dj_database_url
from decouple import config

BASE_DIR = Path(__file__).resolve().parent.parent

def env_list(name: str, default: str = '') -> list[str]:
    value = config(name, default=default)
    if not value:
        return []
    return [item.strip() for item in value.split(',') if item.strip()]


def extend_unique(target: list[str], values: list[str]) -> list[str]:
    for value in values:
        if value and value not in target:
            target.append(value)
    return target


def normalize_origin(value: str) -> str:
    parsed = urlparse(value)
    if parsed.scheme and parsed.netloc:
        return f'{parsed.scheme}://{parsed.netloc}'
    return value


def extract_host(value: str) -> str:
    parsed = urlparse(value)
    if parsed.hostname:
        return parsed.hostname
    return value.split(':', 1)[0].strip()


SECRET_KEY = config('SECRET_KEY', default='unsafe-dev-key-only')
DEBUG = config('DEBUG', default=False, cast=bool)
ALLOWED_HOSTS = env_list('ALLOWED_HOSTS', default='localhost,127.0.0.1')
# Always allow Django test client default host and diagnostic hosts.
if 'testserver' not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append('testserver')
CSRF_TRUSTED_ORIGINS = env_list('CSRF_TRUSTED_ORIGINS', default='')
SITE_URL = config('SITE_URL', default='http://127.0.0.1:8000')
RAILWAY_PUBLIC_DOMAIN = config('RAILWAY_PUBLIC_DOMAIN', default='')
R2_ENABLED = config('R2_ENABLED', default=False, cast=bool)
R2_ACCOUNT_ID = config('R2_ACCOUNT_ID', default='')
R2_BUCKET_NAME = config('R2_BUCKET_NAME', default='')
R2_ACCESS_KEY_ID = config('R2_ACCESS_KEY_ID', default='')
R2_SECRET_ACCESS_KEY = config('R2_SECRET_ACCESS_KEY', default='')
R2_PUBLIC_BASE_URL = config('R2_PUBLIC_BASE_URL', default='')

USE_R2_STORAGE = bool(
    R2_ENABLED
    and R2_ACCOUNT_ID
    and R2_BUCKET_NAME
    and R2_ACCESS_KEY_ID
    and R2_SECRET_ACCESS_KEY
)

derived_allowed_hosts: list[str] = []
derived_trusted_origins: list[str] = []

if SITE_URL:
    derived_allowed_hosts.append(extract_host(SITE_URL))
    derived_trusted_origins.append(normalize_origin(SITE_URL))

if RAILWAY_PUBLIC_DOMAIN:
    derived_allowed_hosts.append(RAILWAY_PUBLIC_DOMAIN)
    derived_trusted_origins.append(f'https://{RAILWAY_PUBLIC_DOMAIN}')

ALLOWED_HOSTS = extend_unique(ALLOWED_HOSTS, derived_allowed_hosts)
CSRF_TRUSTED_ORIGINS = extend_unique(CSRF_TRUSTED_ORIGINS, derived_trusted_origins)

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.sitemaps',
    'storages',
    'core',
    'accounts',
    'bookings',
    'media_gallery',
    'dashboard',
    'notifications',
    'pwa',
]

MIDDLEWARE = [
    'core.middleware.XAppCommitMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.template.context_processors.csrf',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'core.context_processors.site_settings',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'
ASGI_APPLICATION = 'config.asgi.application'

DATABASE_URL = config('DATABASE_URL', default='')
if DATABASE_URL:
    DATABASES = {
        'default': dj_database_url.parse(DATABASE_URL, conn_max_age=600)
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'fr-fr'
TIME_ZONE = 'Africa/Casablanca'
USE_I18N = True
USE_TZ = True

STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATICFILES_STORAGE = 'whitenoise.storage.CompressedManifestStaticFilesStorage'
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

if DEBUG:
    STORAGES = {
        'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
        'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
    }
else:
    STORAGES = {
        'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
        'staticfiles': {'BACKEND': 'whitenoise.storage.CompressedManifestStaticFilesStorage'},
    }

if USE_R2_STORAGE:
    AWS_ACCESS_KEY_ID = R2_ACCESS_KEY_ID
    AWS_SECRET_ACCESS_KEY = R2_SECRET_ACCESS_KEY
    AWS_STORAGE_BUCKET_NAME = R2_BUCKET_NAME
    AWS_S3_REGION_NAME = 'auto'
    AWS_S3_ENDPOINT_URL = f'https://{R2_ACCOUNT_ID}.r2.cloudflarestorage.com'
    AWS_S3_ADDRESSING_STYLE = 'path'
    AWS_DEFAULT_ACL = None
    AWS_QUERYSTRING_AUTH = False
    AWS_S3_FILE_OVERWRITE = False
    AWS_S3_SIGNATURE_VERSION = 's3v4'

    if R2_PUBLIC_BASE_URL:
        AWS_S3_CUSTOM_DOMAIN = R2_PUBLIC_BASE_URL.replace('https://', '').replace('http://', '').rstrip('/')
        MEDIA_URL = f'https://{AWS_S3_CUSTOM_DOMAIN}/media/'

    STORAGES['default'] = {
        'BACKEND': 'config.storage_backends.R2MediaStorage',
    }

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
AUTHENTICATION_BACKENDS = [
    'accounts.backends.CaseInsensitiveUsernameBackend',
]
LOGIN_URL = 'accounts:login'
LOGIN_REDIRECT_URL = 'dashboard:home'
LOGOUT_REDIRECT_URL = 'core:home'

SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
USE_X_FORWARDED_HOST = True
SESSION_COOKIE_SECURE = config('SESSION_COOKIE_SECURE', cast=bool, default=not DEBUG)
CSRF_COOKIE_SECURE = config('CSRF_COOKIE_SECURE', cast=bool, default=not DEBUG)

WEBPUSH_VAPID_PUBLIC_KEY = config('WEBPUSH_VAPID_PUBLIC_KEY', default='')
WEBPUSH_VAPID_PRIVATE_KEY = config('WEBPUSH_VAPID_PRIVATE_KEY', default='')
WEBPUSH_VAPID_ADMIN_EMAIL = config('WEBPUSH_VAPID_ADMIN_EMAIL', default='')
NOTIFICATION_PROVIDER = config('NOTIFICATION_PROVIDER', default='web_push')
DASHBOARD_SOUND_ALERTS = config('DASHBOARD_SOUND_ALERTS', cast=bool, default=True)
DASHBOARD_SOUND_LOOP = config('DASHBOARD_SOUND_LOOP', cast=bool, default=True)
DASHBOARD_SOUND_VOLUME = config('DASHBOARD_SOUND_VOLUME', cast=float, default=1.0)
DASHBOARD_NOTIFICATION_POLL_SECONDS = config('DASHBOARD_NOTIFICATION_POLL_SECONDS', cast=int, default=10)
FIREBASE_API_KEY = config('FIREBASE_API_KEY', default='')
FIREBASE_PROJECT_ID = config('FIREBASE_PROJECT_ID', default='')
FIREBASE_MESSAGING_SENDER_ID = config('FIREBASE_MESSAGING_SENDER_ID', default='')
FIREBASE_APP_ID = config('FIREBASE_APP_ID', default='')
FIREBASE_VAPID_KEY = config('FIREBASE_VAPID_KEY', default='')
