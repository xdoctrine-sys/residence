from django import forms

from dashboard.form_styles import apply_widget_classes
from notifications.models import NotificationPreference


class NotificationPreferenceForm(forms.ModelForm):
    class Meta:
        model = NotificationPreference
        fields = [
            'notification_provider',
            'enable_dashboard_sound_alerts',
            'sound_alert_loop',
            'sound_alert_volume',
            'polling_interval_seconds',
            'firebase_api_key',
            'firebase_project_id',
            'firebase_messaging_sender_id',
            'firebase_app_id',
            'firebase_vapid_key',
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        apply_widget_classes(self)
        self.fields['sound_alert_volume'].help_text = '0.00 to 1.00'
        self.fields['polling_interval_seconds'].help_text = 'Recommended minimum: 10 seconds'
