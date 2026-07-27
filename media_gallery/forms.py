
from django import forms

from dashboard.form_styles import apply_widget_classes
from media_gallery.models import HomeSlide


class HomeSlideForm(forms.ModelForm):
    remove_image = forms.BooleanField(required=False, label="حذف الصورة الحالية")
    remove_video_file = forms.BooleanField(required=False, label="حذف الفيديو الحالي")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        labels = {
            'title': 'العنوان',
            'subtitle': 'العنوان الفرعي',
            'image': 'الصورة',
            'video_file': 'ملف الفيديو',
            'video_url': 'رابط الفيديو',
            'sort_order': 'الترتيب',
            'is_active': 'تفعيل الشريحة',
        }
        for field_name, label in labels.items():
            self.fields[field_name].label = label
        apply_widget_classes(self)

    def save(self, commit=True):
        instance = super().save(commit=False)
        if self.cleaned_data.get('remove_image') and instance.image:
            instance.image.delete(save=False)
            instance.image = None
        if self.cleaned_data.get('remove_video_file') and instance.video_file:
            instance.video_file.delete(save=False)
            instance.video_file = None
        if commit:
            instance.save()
        return instance

    class Meta:
        model = HomeSlide
        fields = [
            'title',
            'subtitle',
            'image',
            'video_file',
            'video_url',
            'sort_order',
            'is_active',
        ]
        widgets = {
            'image': forms.FileInput(),
            'video_file': forms.FileInput(),
        }
