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
        labels = {
            'notification_provider': 'مزود الإشعارات',
            'enable_dashboard_sound_alerts': 'تفعيل التنبيهات الصوتية داخل اللوحة',
            'sound_alert_loop': 'تكرار الصوت بشكل مستمر',
            'sound_alert_volume': 'مستوى الصوت',
            'polling_interval_seconds': 'فاصل التحقق بالثواني',
            'firebase_api_key': 'مفتاح API لـ Firebase',
            'firebase_project_id': 'معرف مشروع Firebase',
            'firebase_messaging_sender_id': 'معرف مرسل المراسلة في Firebase',
            'firebase_app_id': 'معرف تطبيق Firebase',
            'firebase_vapid_key': 'مفتاح VAPID لـ Firebase',
        }
        for field_name, label in labels.items():
            self.fields[field_name].label = label
        self.fields['sound_alert_volume'].help_text = 'من 0.00 إلى 1.00'
        self.fields['polling_interval_seconds'].help_text = 'الحد الأدنى المقترح: 10 ثوانٍ'
        apply_widget_classes(self)
