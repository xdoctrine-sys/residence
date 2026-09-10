
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils.text import get_valid_filename


class BlockedDate(models.Model):
    start_date = models.DateField()
    end_date = models.DateField()
    rooms_count = models.PositiveIntegerField(blank=True, null=True, validators=[MinValueValidator(1)])
    reason = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-start_date']

    def __str__(self):
        return f'Blocked from {self.start_date} to {self.end_date}'


class Booking(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', 'معلق'
        CONFIRMED = 'confirmed', 'مؤكد'
        CANCELLED = 'cancelled', 'ملغي'
        COMPLETED = 'completed', 'مكتمل'

    class PaymentMethod(models.TextChoices):
        CASH = 'cash', 'دفع نقدي'
        ONLINE = 'online', 'دفع إلكتروني'

    class PaymentStatus(models.TextChoices):
        UNPAID = 'unpaid', 'غير مدفوع'
        PENDING = 'pending', 'قيد الانتظار'
        PAID = 'paid', 'مدفوع'
        FAILED = 'failed', 'فشل'

    class Origin(models.TextChoices):
        WEB = 'web', 'الموقع الإلكتروني'
        WHATSAPP = 'whatsapp', 'واتساب'
        INSTAGRAM = 'instagram', 'إنستغرام'
        FACEBOOK = 'facebook', 'فيسبوك'
        BOOKING_COM = 'booking_com', 'Booking.com'
        AGODA = 'agoda', 'Agoda.com'
        DIRECT = 'direct', 'حضوري / مباشر'
        PHONE = 'phone', 'مكالمة هاتفية'
        OTHER = 'other', 'أخرى'

    full_name = models.CharField(max_length=160)
    phone = models.CharField(max_length=50)
    email = models.EmailField(blank=True)
    booking_origin = models.CharField(
        max_length=20,
        choices=Origin.choices,
        default=Origin.DIRECT,
    )
    rooms_count = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])
    guests_count = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    check_in = models.DateField()
    check_out = models.DateField()
    nights_count = models.PositiveIntegerField(default=1)
    price_per_night_snapshot = models.DecimalField(max_digits=10, decimal_places=2)
    price_breakdown_snapshot = models.JSONField(default=list, blank=True)
    total_price = models.DecimalField(max_digits=10, decimal_places=2)
    manual_price_per_night = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)
    advance_amount = models.DecimalField(max_digits=12, decimal_places=3, default=0)
    payment_method = models.CharField(
        max_length=20,
        choices=PaymentMethod.choices,
        default=PaymentMethod.CASH,
    )
    payment_status = models.CharField(
        max_length=20,
        choices=PaymentStatus.choices,
        default=PaymentStatus.UNPAID,
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    customer_message = models.TextField(blank=True)
    admin_note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.full_name} ({self.status})'

    @property
    def remaining_amount(self):
        from decimal import Decimal
        try:
            total = self.total_price or Decimal('0')
        except Exception:
            total = Decimal('0')
        try:
            advance = self.advance_amount or Decimal('0')
        except Exception:
            advance = Decimal('0')
        from decimal import Decimal as _D
        total = Decimal(str(total))
        advance = Decimal(str(advance))
        diff = total - advance
        if diff < 0:
            return Decimal('0')
        return diff


def _booking_document_upload_path(instance, filename):
    from datetime import date
    today = date.today()
    safe_name = get_valid_filename(filename or f'document-{instance.pk or "new"}')
    return f'booking_documents/{today.year:04d}/{today.month:02d}/booking_{instance.booking_id or 0}/{safe_name}'


class BookingDocument(models.Model):
    class DocType(models.TextChoices):
        ID_CARD = 'id_card', 'بطاقة الهوية'
        PASSPORT = 'passport', 'جواز السفر'
        VISA = 'visa', 'تأشيرة دخول'
        RESERVATION = 'reservation', 'قصد الحجز'
        PAYMENT_PROOF = 'payment_proof', 'إثبات دفع'
        OTHER = 'other', 'أخرى'

    ALLOWED_MIME_PREFIXES = ('image/', 'application/pdf')
    MAX_UPLOAD_SIZE_BYTES = 15 * 1024 * 1024

    booking = models.ForeignKey(
        'bookings.Booking',
        on_delete=models.CASCADE,
        related_name='documents',
    )
    title = models.CharField(max_length=200, blank=True)
    doc_type = models.CharField(
        max_length=20,
        choices=DocType.choices,
        default=DocType.OTHER,
    )
    document = models.FileField(
        upload_to=_booking_document_upload_path,
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name='uploaded_booking_documents',
    )

    class Meta:
        ordering = ['-uploaded_at']

    def __str__(self):
        label = self.title or self.document_name()
        return f'{self.get_doc_type_display()} · Booking #{self.booking_id} · {label}'

    def document_name(self):
        import os
        if not self.document:
            return ''
        return os.path.basename(self.document.name or '')

    def file_size_kb(self):
        try:
            size = self.document.size
        except Exception:
            return 0
        return round(size / 1024, 1)


class SpecialPrice(models.Model):
    name = models.CharField(max_length=120)
    start_date = models.DateField()
    end_date = models.DateField()
    price_per_night = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0.01)])
    is_active = models.BooleanField(default=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['start_date', 'end_date', 'id']

    def __str__(self):
        return f'{self.name} ({self.start_date} to {self.end_date})'

    def clean(self):
        errors = {}
        if self.start_date and self.end_date and self.end_date < self.start_date:
            errors['end_date'] = 'يجب أن يكون تاريخ النهاية بعد أو مساويًا لتاريخ البداية.'

        if self.is_active and self.start_date and self.end_date:
            overlap_exists = (
                SpecialPrice.objects.filter(
                    is_active=True,
                    start_date__lte=self.end_date,
                    end_date__gte=self.start_date,
                )
                .exclude(pk=self.pk)
                .exists()
            )
            if overlap_exists:
                message = 'لا يمكن أن تتداخل الأسعار الخاصة المفعلة مع أسعار خاصة مفعلة أخرى.'
                errors['start_date'] = message
                errors['end_date'] = message

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)
