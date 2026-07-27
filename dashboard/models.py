from decimal import Decimal

from django.conf import settings
from django.core.validators import FileExtensionValidator, MinValueValidator
from django.db import models
from django.db.models import Q, Sum


DEFAULT_EXPENSE_CATEGORIES = (
    {'name': 'التدبير المنزلي', 'legacy_name': 'Housekeeping', 'kind': 'operating', 'sort_order': 10},
    {'name': 'الصيانة', 'legacy_name': 'Maintenance', 'kind': 'maintenance', 'sort_order': 20},
    {'name': 'المرافق', 'legacy_name': 'Utilities', 'kind': 'utilities', 'sort_order': 30},
    {'name': 'المستلزمات', 'legacy_name': 'Supplies', 'kind': 'operating', 'sort_order': 40},
    {'name': 'الغسيل', 'legacy_name': 'Laundry', 'kind': 'operating', 'sort_order': 50},
    {'name': 'الطاقم', 'legacy_name': 'Staff', 'kind': 'staff', 'sort_order': 60},
    {'name': 'مستلزمات النزلاء', 'legacy_name': 'Amenities', 'kind': 'guest_experience', 'sort_order': 70},
    {'name': 'رسوم المنصات', 'legacy_name': 'Platform fees', 'kind': 'fees', 'sort_order': 80},
    {'name': 'الضرائب والتراخيص', 'legacy_name': 'Taxes & licenses', 'kind': 'taxes', 'sort_order': 90},
    {'name': 'التسويق', 'legacy_name': 'Marketing', 'kind': 'marketing', 'sort_order': 100},
    {'name': 'النقل', 'legacy_name': 'Transport', 'kind': 'operating', 'sort_order': 110},
    {'name': 'الأمن', 'legacy_name': 'Security', 'kind': 'operating', 'sort_order': 120},
    {'name': 'أخرى', 'legacy_name': 'Other', 'kind': 'other', 'sort_order': 999},
)

DEFAULT_TREASURY_ACCOUNTS = (
    {'name': 'الصندوق الرئيسي', 'legacy_name': 'Main cash desk', 'account_type': 'cashbox', 'sort_order': 10},
    {'name': 'الحساب البنكي الرئيسي', 'legacy_name': 'Primary bank account', 'account_type': 'bank', 'sort_order': 20},
    {'name': 'العهدة الصغيرة', 'legacy_name': 'Petty cash', 'account_type': 'petty_cash', 'sort_order': 30},
    {'name': 'صندوق الاحتياطي', 'legacy_name': 'Reserve fund', 'account_type': 'reserve', 'sort_order': 40},
)


class ExpenseCategory(models.Model):
    class Kind(models.TextChoices):
        OPERATING = 'operating', 'تشغيل'
        MAINTENANCE = 'maintenance', 'صيانة'
        UTILITIES = 'utilities', 'مرافق'
        STAFF = 'staff', 'طاقم العمل'
        GUEST_EXPERIENCE = 'guest_experience', 'تجربة النزيل'
        FEES = 'fees', 'رسوم'
        TAXES = 'taxes', 'ضرائب'
        MARKETING = 'marketing', 'تسويق'
        OTHER = 'other', 'أخرى'

    name = models.CharField(max_length=120, unique=True)
    kind = models.CharField(max_length=30, choices=Kind.choices, default=Kind.OPERATING)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=100)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['sort_order', 'name', 'id']

    def __str__(self):
        return self.name


class TreasuryAccount(models.Model):
    class AccountType(models.TextChoices):
        CASHBOX = 'cashbox', 'صندوق نقدي'
        PETTY_CASH = 'petty_cash', 'عهدة صغيرة'
        BANK = 'bank', 'حساب بنكي'
        MOBILE_WALLET = 'mobile_wallet', 'محفظة إلكترونية'
        RESERVE = 'reserve', 'احتياطي'
        OTHER = 'other', 'أخرى'

    name = models.CharField(max_length=120, unique=True)
    account_type = models.CharField(max_length=30, choices=AccountType.choices, default=AccountType.CASHBOX)
    opening_balance = models.DecimalField(max_digits=12, decimal_places=2, default=0, validators=[MinValueValidator(0)])
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=100)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['sort_order', 'name', 'id']

    def __str__(self):
        return self.name

    @property
    def current_balance(self):
        totals = self.cash_movements.aggregate(
            positive=Sum(
                'amount',
                filter=Q(direction__in=[
                    CashMovement.Direction.INFLOW,
                    CashMovement.Direction.TRANSFER_IN,
                    CashMovement.Direction.ADJUSTMENT_PLUS,
                ]),
            ),
            negative=Sum(
                'amount',
                filter=Q(direction__in=[
                    CashMovement.Direction.OUTFLOW,
                    CashMovement.Direction.TRANSFER_OUT,
                    CashMovement.Direction.ADJUSTMENT_MINUS,
                ]),
            ),
        )
        positive = totals['positive'] or Decimal('0.00')
        negative = totals['negative'] or Decimal('0.00')
        return (self.opening_balance or Decimal('0.00')) + positive - negative


class ExpenseRecord(models.Model):
    class Status(models.TextChoices):
        DRAFT = 'draft', 'مسودة'
        DUE = 'due', 'مستحق'
        PAID = 'paid', 'مدفوع'
        CANCELLED = 'cancelled', 'ملغي'

    class PaymentMethod(models.TextChoices):
        CASH = 'cash', 'نقدًا'
        BANK_TRANSFER = 'bank_transfer', 'تحويل بنكي'
        CARD = 'card', 'بطاقة'
        ONLINE = 'online', 'دفع إلكتروني'
        CHEQUE = 'cheque', 'شيك'
        OTHER = 'other', 'أخرى'

    title = models.CharField(max_length=160)
    category = models.ForeignKey(ExpenseCategory, on_delete=models.PROTECT, related_name='expenses')
    vendor_name = models.CharField(max_length=160, blank=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0.01)])
    spent_on = models.DateField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PAID)
    payment_method = models.CharField(max_length=20, choices=PaymentMethod.choices, default=PaymentMethod.CASH)
    paid_from_account = models.ForeignKey(
        TreasuryAccount,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name='expenses',
    )
    related_booking = models.ForeignKey(
        'bookings.Booking',
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name='finance_expenses',
    )
    reference_code = models.CharField(max_length=120, blank=True)
    notes = models.TextField(blank=True)
    receipt = models.FileField(
        upload_to='finance/expenses/',
        blank=True,
        null=True,
        validators=[FileExtensionValidator(['jpg', 'jpeg', 'png', 'webp', 'pdf'])],
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name='created_expenses',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-spent_on', '-created_at', '-id']

    def __str__(self):
        return f'{self.title} - {self.amount}'

    @property
    def has_receipt(self):
        return bool(self.receipt)


class CashMovement(models.Model):
    class Direction(models.TextChoices):
        INFLOW = 'inflow', 'دخول نقدي'
        OUTFLOW = 'outflow', 'خروج نقدي'
        TRANSFER_IN = 'transfer_in', 'تحويل وارد'
        TRANSFER_OUT = 'transfer_out', 'تحويل صادر'
        ADJUSTMENT_PLUS = 'adjustment_plus', 'تعديل موجب'
        ADJUSTMENT_MINUS = 'adjustment_minus', 'تعديل سالب'

    class Origin(models.TextChoices):
        BOOKING = 'booking', 'دفعة حجز'
        OWNER = 'owner', 'إيداع المالك'
        EXPENSE = 'expense', 'تسوية مصروف'
        OPERATIONS = 'operations', 'تشغيل'
        REFUND = 'refund', 'استرجاع'
        SALARY = 'salary', 'راتب'
        PURCHASE = 'purchase', 'شراء'
        OTHER = 'other', 'أخرى'

    class PaymentMethod(models.TextChoices):
        CASH = 'cash', 'نقدًا'
        BANK_TRANSFER = 'bank_transfer', 'تحويل بنكي'
        CARD = 'card', 'بطاقة'
        ONLINE = 'online', 'دفع إلكتروني'
        CHEQUE = 'cheque', 'شيك'
        INTERNAL = 'internal', 'تحويل داخلي'
        OTHER = 'other', 'أخرى'

    title = models.CharField(max_length=160)
    account = models.ForeignKey(TreasuryAccount, on_delete=models.PROTECT, related_name='cash_movements')
    direction = models.CharField(max_length=20, choices=Direction.choices, default=Direction.INFLOW)
    origin = models.CharField(max_length=20, choices=Origin.choices, default=Origin.OPERATIONS)
    amount = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0.01)])
    occurred_on = models.DateField()
    payment_method = models.CharField(max_length=20, choices=PaymentMethod.choices, default=PaymentMethod.CASH)
    linked_expense = models.ForeignKey(
        ExpenseRecord,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name='cash_movements',
    )
    related_booking = models.ForeignKey(
        'bookings.Booking',
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name='cash_movements',
    )
    counterparty = models.CharField(max_length=160, blank=True)
    reference_code = models.CharField(max_length=120, blank=True)
    notes = models.TextField(blank=True)
    attachment = models.FileField(
        upload_to='finance/treasury/',
        blank=True,
        null=True,
        validators=[FileExtensionValidator(['jpg', 'jpeg', 'png', 'webp', 'pdf'])],
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name='created_cash_movements',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-occurred_on', '-created_at', '-id']

    def __str__(self):
        return f'{self.title} - {self.amount}'

    @property
    def signed_amount(self):
        if self.direction in {
            self.Direction.OUTFLOW,
            self.Direction.TRANSFER_OUT,
            self.Direction.ADJUSTMENT_MINUS,
        }:
            return -self.amount
        return self.amount

    @property
    def has_attachment(self):
        return bool(self.attachment)


def ensure_finance_defaults():
    for category in DEFAULT_EXPENSE_CATEGORIES:
        category_obj = ExpenseCategory.objects.filter(
            name__in=[category['name'], category['legacy_name']]
        ).first()
        if category_obj:
            updated_fields = []
            if category_obj.name != category['name']:
                category_obj.name = category['name']
                updated_fields.append('name')
            if category_obj.kind != category['kind']:
                category_obj.kind = category['kind']
                updated_fields.append('kind')
            if category_obj.sort_order != category['sort_order']:
                category_obj.sort_order = category['sort_order']
                updated_fields.append('sort_order')
            if updated_fields:
                category_obj.save(update_fields=updated_fields)
            continue

        ExpenseCategory.objects.create(
            name=category['name'],
            kind=category['kind'],
            sort_order=category['sort_order'],
        )

    for account in DEFAULT_TREASURY_ACCOUNTS:
        account_obj = TreasuryAccount.objects.filter(
            name__in=[account['name'], account['legacy_name']]
        ).first()
        if account_obj:
            updated_fields = []
            if account_obj.name != account['name']:
                account_obj.name = account['name']
                updated_fields.append('name')
            if account_obj.account_type != account['account_type']:
                account_obj.account_type = account['account_type']
                updated_fields.append('account_type')
            if account_obj.sort_order != account['sort_order']:
                account_obj.sort_order = account['sort_order']
                updated_fields.append('sort_order')
            if updated_fields:
                account_obj.save(update_fields=updated_fields)
            continue

        TreasuryAccount.objects.create(
            name=account['name'],
            account_type=account['account_type'],
            sort_order=account['sort_order'],
        )
