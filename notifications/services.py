
import json
import logging

from django.conf import settings

from notifications.models import AdminNotificationToken, NotificationPreference, WebPushSubscription

logger = logging.getLogger(__name__)

try:
    from pywebpush import WebPushException, webpush
except Exception:
    WebPushException = Exception
    webpush = None


def save_subscription(user, subscription_data):
    keys = subscription_data.get('keys', {})
    sub, _ = WebPushSubscription.objects.update_or_create(
        endpoint=subscription_data.get('endpoint', ''),
        defaults={
            'user': user,
            'p256dh': keys.get('p256dh', ''),
            'auth': keys.get('auth', ''),
        },
    )
    return sub


def save_admin_notification_token(user, token, provider=AdminNotificationToken.Provider.FIREBASE_FCM):
    notification_token, _ = AdminNotificationToken.objects.update_or_create(
        token=token,
        defaults={
            'user': user,
            'provider': provider,
        },
    )
    return notification_token


def send_webpush_notification(booking):
    if not webpush:
        logger.warning('pywebpush is not installed; notification skipped.')
        return False
    if not (settings.WEBPUSH_VAPID_PUBLIC_KEY and settings.WEBPUSH_VAPID_PRIVATE_KEY and settings.WEBPUSH_VAPID_ADMIN_EMAIL):
        logger.warning('Web Push VAPID settings are missing; notification skipped.')
        return False

    payload = json.dumps({
        'title': 'New Booking Request',
        'body': f'Rooms: {booking.rooms_count} - Dates: {booking.check_in:%d %b} to {booking.check_out:%d %b}',
        'url': f'/dashboard/bookings/{booking.pk}/',
    })

    for subscription in WebPushSubscription.objects.select_related('user'):
        info = {
            'endpoint': subscription.endpoint,
            'keys': {'p256dh': subscription.p256dh, 'auth': subscription.auth},
        }
        try:
            webpush(
                subscription_info=info,
                data=payload,
                vapid_private_key=settings.WEBPUSH_VAPID_PRIVATE_KEY,
                vapid_claims={'sub': f'mailto:{settings.WEBPUSH_VAPID_ADMIN_EMAIL}'},
            )
        except WebPushException as exc:
            logger.warning('Web Push failed: %s', exc)
    return True


def send_new_booking_notification(booking):
    preferences = NotificationPreference.load()
    provider = preferences.effective_notification_provider

    if provider == NotificationPreference.Provider.NONE:
        return False

    if provider == NotificationPreference.Provider.FIREBASE_FCM:
        if not preferences.firebase_is_configured:
            logger.warning('Firebase FCM selected but not configured; notification skipped.')
            return False
        logger.warning('Firebase FCM delivery is not configured server-side yet; dashboard polling fallback remains active.')
        return False

    return send_webpush_notification(booking)
