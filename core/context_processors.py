
from django.conf import settings

from core.middleware import app_commit_sha
from core.models import SiteSettings
from notifications.models import NotificationPreference


def site_settings(request):
    notification_settings = NotificationPreference.load()
    return {
        'site_settings': SiteSettings.load(),
        'notification_settings': notification_settings,
        'webpush_public_key': settings.WEBPUSH_VAPID_PUBLIC_KEY,
        'firebase_is_configured': notification_settings.firebase_is_configured,
        'webpush_is_configured': notification_settings.webpush_is_configured,
        'app_commit_sha': app_commit_sha(),
    }
