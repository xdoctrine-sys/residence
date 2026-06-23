
from django.contrib import admin

from notifications.models import AdminNotificationToken, NotificationPreference, WebPushSubscription


@admin.register(WebPushSubscription)
class WebPushSubscriptionAdmin(admin.ModelAdmin):
    list_display = ('user', 'created_at')


@admin.register(NotificationPreference)
class NotificationPreferenceAdmin(admin.ModelAdmin):
    list_display = ('notification_provider', 'enable_dashboard_sound_alerts', 'sound_alert_loop', 'polling_interval_seconds', 'updated_at')


@admin.register(AdminNotificationToken)
class AdminNotificationTokenAdmin(admin.ModelAdmin):
    list_display = ('user', 'provider', 'updated_at')
