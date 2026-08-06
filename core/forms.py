
from django import forms

from dashboard.form_styles import apply_widget_classes
from core.models import SiteSettings


class SiteSettingsForm(forms.ModelForm):
    remove_logo = forms.BooleanField(required=False, label="حذف الشعار الحالي")
    remove_og_image = forms.BooleanField(required=False, label="حذف صورة Open Graph الحالية")
    remove_invoice_logo = forms.BooleanField(required=False, label="حذف شعار الفاتورة الحالي")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        labels = {
            'residence_name': 'اسم الإقامة',
            'logo': 'الشعار',
            'phone': 'رقم الهاتف',
            'whatsapp_number': 'رقم واتساب',
            'email': 'البريد الإلكتروني',
            'address': 'العنوان',
            'google_map_url': 'رابط خرائط Google',
            'currency': 'العملة',
            'price_per_night': 'سعر الليلة',
            'total_rooms': 'إجمالي الغرف',
            'booking_mode': 'وضع الحجز',
            'pending_blocks_public': 'اعتبار الحجوزات المعلقة حاجزة للتوفر العام',
            'dashboard_calendar_mode': 'وضع عرض التقويم',
            'hero_label': 'وسم الواجهة',
            'hero_title': 'عنوان الواجهة',
            'hero_subtitle': 'وصف الواجهة',
            'seo_meta_title': 'عنوان SEO',
            'seo_meta_description': 'وصف SEO',
            'og_image': 'صورة Open Graph',
            'public_base_url': 'الرابط الأساسي للموقع العام',
            'invoice_logo': 'شعار الفاتورة',
            'invoice_company_name': 'اسم الشركة في الفاتورة',
            'invoice_company_address': 'عنوان الشركة في الفاتورة',
            'invoice_company_phone': 'رقم هاتف الشركة في الفاتورة',
            'invoice_company_email': 'بريد الشركة في الفاتورة',
            'invoice_tax_number': 'الرقم الضريبي / السجل التجاري',
            'invoice_footer_note': 'ملاحظة أسفل الفاتورة',
            'invoice_prefix': 'بادئة رقم الفاتورة',
            'invoice_currency': 'عملة الفاتورة',
        }
        for field_name, label in labels.items():
            if field_name in self.fields:
                self.fields[field_name].label = label
        if 'dashboard_calendar_mode' in self.fields:
            self.fields['dashboard_calendar_mode'].initial = self.instance.dashboard_calendar_mode or 'full'
        apply_widget_classes(self)

    def clean_public_base_url(self):
        value = (self.cleaned_data.get('public_base_url') or '').strip()
        if value:
            value = value.rstrip('/')
        return value

    def clean_dashboard_calendar_mode(self):
        value = self.cleaned_data.get('dashboard_calendar_mode') or 'full'
        allowed = {choice[0] for choice in SiteSettings.DASHBOARD_CALENDAR_MODE_CHOICES}
        if value not in allowed:
            value = 'full'
        return value

    def save(self, commit=True):
        instance = super().save(commit=False)
        if self.cleaned_data.get('remove_logo') and instance.logo:
            try:
                instance.logo.delete(save=False)
            except Exception:
                pass
            instance.logo = None
        if self.cleaned_data.get('remove_og_image') and instance.og_image:
            try:
                instance.og_image.delete(save=False)
            except Exception:
                pass
            instance.og_image = None
        if self.cleaned_data.get('remove_invoice_logo') and instance.invoice_logo:
            try:
                instance.invoice_logo.delete(save=False)
            except Exception:
                pass
            instance.invoice_logo = None
        if commit:
            instance.save()
        return instance

    class Meta:
        model = SiteSettings
        fields = [
            'residence_name',
            'logo',
            'phone',
            'whatsapp_number',
            'email',
            'address',
            'google_map_url',
            'currency',
            'price_per_night',
            'total_rooms',
            'booking_mode',
            'pending_blocks_public',
            'dashboard_calendar_mode',
            'hero_label',
            'hero_title',
            'hero_subtitle',
            'seo_meta_title',
            'seo_meta_description',
            'og_image',
            'public_base_url',
            'invoice_logo',
            'invoice_company_name',
            'invoice_company_address',
            'invoice_company_phone',
            'invoice_company_email',
            'invoice_tax_number',
            'invoice_footer_note',
            'invoice_prefix',
            'invoice_currency',
        ]
        widgets = {
            'logo': forms.FileInput(),
            'og_image': forms.FileInput(),
            'invoice_logo': forms.FileInput(),
            'invoice_company_address': forms.Textarea(attrs={'rows': 3}),
            'invoice_footer_note': forms.Textarea(attrs={'rows': 3}),
            'address': forms.Textarea(attrs={'rows': 2}),
        }
