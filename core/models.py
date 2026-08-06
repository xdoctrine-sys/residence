
from django.core.validators import FileExtensionValidator, MinValueValidator
from django.db import models


class SiteSettings(models.Model):
    class BookingMode(models.TextChoices):
        REQUEST_ONLY = 'request_only', 'طلب فقط'
        INSTANT_CONFIRM = 'instant_confirm', 'تأكيد فوري'

    DASHBOARD_CALENDAR_FULL = 'full'
    DASHBOARD_CALENDAR_SHORT = 'short'

    DASHBOARD_CALENDAR_MODE_CHOICES = [
        (DASHBOARD_CALENDAR_FULL, 'Full'),
        (DASHBOARD_CALENDAR_SHORT, 'Short'),
    ]

    residence_name = models.CharField(max_length=200, default='Azure Crest Residence')
    site_name = models.CharField(max_length=200, default='Azure Crest Residence')
    logo = models.ImageField(
        upload_to='branding/',
        blank=True,
        null=True,
        validators=[FileExtensionValidator(['jpg', 'jpeg', 'png', 'webp'])],
    )
    phone = models.CharField(max_length=50, blank=True)
    whatsapp_number = models.CharField(max_length=50, blank=True)
    email = models.EmailField(blank=True)
    address = models.CharField(max_length=255, blank=True)
    google_map_url = models.URLField(blank=True)
    currency = models.CharField(max_length=10, default='OMR')
    price_per_night = models.DecimalField(max_digits=10, decimal_places=2, default=1500, validators=[MinValueValidator(0)])
    total_rooms = models.PositiveIntegerField(default=20, validators=[MinValueValidator(1)])
    booking_mode = models.CharField(
        max_length=20,
        choices=BookingMode.choices,
        default=BookingMode.REQUEST_ONLY,
    )
    pending_blocks_public = models.BooleanField(default=False)
    dashboard_calendar_mode = models.CharField(
        max_length=20,
        choices=DASHBOARD_CALENDAR_MODE_CHOICES,
        default=DASHBOARD_CALENDAR_FULL,
    )
    hero_label = models.CharField(max_length=60, default='PREMIUM RESIDENCE')
    hero_title = models.CharField(max_length=120, default='Your Private Luxury Escape')
    hero_subtitle = models.CharField(
        max_length=200,
        default='Book elegant rooms with comfort, privacy, and premium service.',
    )
    seo_meta_title = models.CharField(max_length=255, blank=True)
    seo_meta_description = models.TextField(blank=True)
    og_image = models.ImageField(
        upload_to='seo/',
        blank=True,
        null=True,
        validators=[FileExtensionValidator(['jpg', 'jpeg', 'png', 'webp'])],
    )
    invoice_company_name = models.CharField(max_length=255, blank=True, default="")
    invoice_company_address = models.TextField(blank=True, default="")
    invoice_company_phone = models.CharField(max_length=80, blank=True, default="")
    invoice_company_email = models.EmailField(blank=True, default="")
    invoice_tax_number = models.CharField(max_length=120, blank=True, default="")
    invoice_footer_note = models.TextField(blank=True, default="")
    invoice_prefix = models.CharField(max_length=20, blank=True, default="INV")
    invoice_currency = models.CharField(max_length=10, blank=True, default="OMR")
    invoice_logo = models.ImageField(
        upload_to='settings/invoices/',
        blank=True,
        null=True,
        validators=[FileExtensionValidator(['jpg', 'jpeg', 'png', 'webp'])],
    )
    public_base_url = models.URLField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Site settings'
        verbose_name_plural = 'Site settings'

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def __str__(self):
        return self.residence_name or self.site_name

    def save(self, *args, **kwargs):
        if self.residence_name and not self.site_name:
            self.site_name = self.residence_name
        if self.site_name and not self.residence_name:
            self.residence_name = self.site_name
        self.pk = 1
        super().save(*args, **kwargs)

    @property
    def whatsapp_link(self):
        if not self.whatsapp_number:
            return ''
        normalized = ''.join(ch for ch in self.whatsapp_number if ch.isdigit() or ch == '+').replace('+', '')
        return f'https://wa.me/{normalized}'
