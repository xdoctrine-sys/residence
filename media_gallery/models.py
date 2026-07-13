
from django.core.validators import FileExtensionValidator
from django.core.exceptions import ValidationError
from django.db import models


class HomeSlide(models.Model):
    title = models.CharField(max_length=200, blank=True)
    subtitle = models.CharField(max_length=255, blank=True)
    image = models.ImageField(
        upload_to='home/slides/',
        blank=True,
        null=True,
        validators=[FileExtensionValidator(['jpg', 'jpeg', 'png', 'webp'])],
    )
    video_file = models.FileField(upload_to='home/videos/', blank=True, null=True, validators=[FileExtensionValidator(['mp4', 'webm', 'mov'])])
    video_url = models.URLField(blank=True)
    sort_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['sort_order', 'id']

    def __str__(self):
        return self.title or f'Slide #{self.pk}'

    @property
    def video_mime_type(self):
        if not self.video_file:
            return ''

        extension = self.video_file.name.rsplit('.', 1)[-1].lower() if '.' in self.video_file.name else ''
        return {
            'mp4': 'video/mp4',
            'webm': 'video/webm',
            'mov': 'video/quicktime',
        }.get(extension, '')

    def clean(self):
        has_media = bool(self.image) or bool(self.video_file) or bool(self.video_url)
        if not has_media:
            raise ValidationError('A slide must have an image, a video file, or a video URL.')
