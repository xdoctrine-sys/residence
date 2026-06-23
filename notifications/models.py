
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import OperationalError, ProgrammingError
from django.db import models


class WebPushSubscription(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, related_name='webpush_subscriptions', on_delete=models.CASCADE)
    endpoint = models.TextField(unique=True)
    p256dh = models.TextField()
    auth = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'Subscription for {self.user}'


class NotificationPreference(models.Model):
    class Provider(models.TextChoices):
        NONE = 'none', 'None'
        WEB_PUSH = 'web_push', 'Web Push'
        FIREBASE_FCM = 'firebase_fcm', 'Firebase FCM'

    notification_provider = models.CharField(max_length=30, choices=Provider.choices, default=Provider.WEB_PUSH)
    enable_dashboard_sound_alerts = models.BooleanField(default=True)
    sound_alert_loop = models.BooleanField(default=True)
    sound_alert_volume = models.DecimalField(
        max_digits=3,
        decimal_places=2,
        default=1,
        validators=[MinValueValidator(0), MaxValueValidator(1)],
    )
    polling_interval_seconds = models.PositiveIntegerField(default=10, validators=[MinValueValidator(5)])
    firebase_api_key = models.CharField(max_length=255, blank=True)
    firebase_project_id = models.CharField(max_length=255, blank=True)
    firebase_messaging_sender_id = models.CharField(max_length=255, blank=True)
    firebase_app_id = models.CharField(max_length=255, blank=True)
    firebase_vapid_key = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Notification preference'
        verbose_name_plural = 'Notification preferences'

    @classmethod
    def load(cls):
        defaults = {
            'notification_provider': settings.NOTIFICATION_PROVIDER,
            'enable_dashboard_sound_alerts': settings.DASHBOARD_SOUND_ALERTS,
            'sound_alert_loop': settings.DASHBOARD_SOUND_LOOP,
            'sound_alert_volume': settings.DASHBOARD_SOUND_VOLUME,
            'polling_interval_seconds': settings.DASHBOARD_NOTIFICATION_POLL_SECONDS,
            'firebase_api_key': settings.FIREBASE_API_KEY,
            'firebase_project_id': settings.FIREBASE_PROJECT_ID,
            'firebase_messaging_sender_id': settings.FIREBASE_MESSAGING_SENDER_ID,
            'firebase_app_id': settings.FIREBASE_APP_ID,
            'firebase_vapid_key': settings.FIREBASE_VAPID_KEY,
        }
        try:
            obj, _ = cls.objects.get_or_create(pk=1, defaults=defaults)
            return obj
        except (OperationalError, ProgrammingError):
            return cls(pk=1, **defaults)

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @property
    def effective_notification_provider(self):
        return self.notification_provider or settings.NOTIFICATION_PROVIDER

    @property
    def firebase_is_configured(self):
        return bool(
            self.firebase_api_key
            and self.firebase_project_id
            and self.firebase_messaging_sender_id
            and self.firebase_app_id
            and self.firebase_vapid_key
        )

    @property
    def webpush_is_configured(self):
        return bool(settings.WEBPUSH_VAPID_PUBLIC_KEY and settings.WEBPUSH_VAPID_PRIVATE_KEY and settings.WEBPUSH_VAPID_ADMIN_EMAIL)


class AdminNotificationToken(models.Model):
    class Provider(models.TextChoices):
        FIREBASE_FCM = 'firebase_fcm', 'Firebase FCM'

    user = models.ForeignKey(settings.AUTH_USER_MODEL, related_name='notification_tokens', on_delete=models.CASCADE)
    provider = models.CharField(max_length=30, choices=Provider.choices, default=Provider.FIREBASE_FCM)
    token = models.TextField(unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f'{self.provider} token for {self.user}'
