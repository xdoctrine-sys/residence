from decimal import Decimal

from django.conf import settings
from django.core.validators import FileExtensionValidator, MinValueValidator
from django.db import models
from django.db.models import Q, Sum


DEFAULT_EXPENSE_CATEGORIES = (
    {'name': 'Housekeeping', 'kind': 'operating', 'sort_order': 10},
    {'name': 'Maintenance', 'kind': 'maintenance', 'sort_order': 20},
    {'name': 'Utilities', 'kind': 'utilities', 'sort_order': 30},
    {'name': 'Supplies', 'kind': 'operating', 'sort_order': 40},
    {'name': 'Laundry', 'kind': 'operating', 'sort_order': 50},
    {'name': 'Staff', 'kind': 'staff', 'sort_order': 60},
    {'name': 'Amenities', 'kind': 'guest_experience', 'sort_order': 70},
    {'name': 'Platform fees', 'kind': 'fees', 'sort_order': 80},
    {'name': 'Taxes & licenses', 'kind': 'taxes', 'sort_order': 90},
    {'name': 'Marketing', 'kind': 'marketing', 'sort_order': 100},
    {'name': 'Transport', 'kind': 'operating', 'sort_order': 110},
    {'name': 'Security', 'kind': 'operating', 'sort_order': 120},
    {'name': 'Other', 'kind': 'other', 'sort_order': 999},
)

DEFAULT_TREASURY_ACCOUNTS = (
    {'name': 'Main cash desk', 'account_type': 'cashbox', 'sort_order': 10},
    {'name': 'Primary bank account', 'account_type': 'bank', 'sort_order': 20},
    {'name': 'Petty cash', 'account_type': 'petty_cash', 'sort_order': 30},
    {'name': 'Reserve fund', 'account_type': 'reserve', 'sort_order': 40},
)


class ExpenseCategory(models.Model):
    class Kind(models.TextChoices):
        OPERATING = 'operating', 'Operating'
        MAINTENANCE = 'maintenance', 'Maintenance'
        UTILITIES = 'utilities', 'Utilities'
        STAFF = 'staff', 'Staff'
        GUEST_EXPERIENCE = 'guest_experience', 'Guest experience'
        FEES = 'fees', 'Fees'
        TAXES = 'taxes', 'Taxes'
        MARKETING = 'marketing', 'Marketing'
        OTHER = 'other', 'Other'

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
        CASHBOX = 'cashbox', 'Cash desk'
        PETTY_CASH = 'petty_cash', 'Petty cash'
        BANK = 'bank', 'Bank account'
        MOBILE_WALLET = 'mobile_wallet', 'Mobile wallet'
        RESERVE = 'reserve', 'Reserve fund'
        OTHER = 'other', 'Other'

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
        DRAFT = 'draft', 'Draft'
        DUE = 'due', 'Due'
        PAID = 'paid', 'Paid'
        CANCELLED = 'cancelled', 'Cancelled'

    class PaymentMethod(models.TextChoices):
        CASH = 'cash', 'Cash'
        BANK_TRANSFER = 'bank_transfer', 'Bank transfer'
        CARD = 'card', 'Card'
        ONLINE = 'online', 'Online payment'
        CHEQUE = 'cheque', 'Cheque'
        OTHER = 'other', 'Other'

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
        INFLOW = 'inflow', 'Cash in'
        OUTFLOW = 'outflow', 'Cash out'
        TRANSFER_IN = 'transfer_in', 'Transfer in'
        TRANSFER_OUT = 'transfer_out', 'Transfer out'
        ADJUSTMENT_PLUS = 'adjustment_plus', 'Positive adjustment'
        ADJUSTMENT_MINUS = 'adjustment_minus', 'Negative adjustment'

    class Origin(models.TextChoices):
        BOOKING = 'booking', 'Booking payment'
        OWNER = 'owner', 'Owner contribution'
        EXPENSE = 'expense', 'Expense settlement'
        OPERATIONS = 'operations', 'Operations'
        REFUND = 'refund', 'Refund'
        SALARY = 'salary', 'Salary'
        PURCHASE = 'purchase', 'Purchase'
        OTHER = 'other', 'Other'

    class PaymentMethod(models.TextChoices):
        CASH = 'cash', 'Cash'
        BANK_TRANSFER = 'bank_transfer', 'Bank transfer'
        CARD = 'card', 'Card'
        ONLINE = 'online', 'Online payment'
        CHEQUE = 'cheque', 'Cheque'
        INTERNAL = 'internal', 'Internal transfer'
        OTHER = 'other', 'Other'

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
        ExpenseCategory.objects.get_or_create(
            name=category['name'],
            defaults={
                'kind': category['kind'],
                'sort_order': category['sort_order'],
            },
        )

    for account in DEFAULT_TREASURY_ACCOUNTS:
        TreasuryAccount.objects.get_or_create(
            name=account['name'],
            defaults={
                'account_type': account['account_type'],
                'sort_order': account['sort_order'],
            },
        )
