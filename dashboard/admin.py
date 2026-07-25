
from django.contrib import admin

from dashboard.models import CashMovement, ExpenseCategory, ExpenseRecord, TreasuryAccount


@admin.register(ExpenseCategory)
class ExpenseCategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'kind', 'is_active', 'sort_order')
    list_filter = ('kind', 'is_active')
    search_fields = ('name', 'description')
    ordering = ('sort_order', 'name')


@admin.register(TreasuryAccount)
class TreasuryAccountAdmin(admin.ModelAdmin):
    list_display = ('name', 'account_type', 'opening_balance', 'is_active', 'sort_order')
    list_filter = ('account_type', 'is_active')
    search_fields = ('name', 'description')
    ordering = ('sort_order', 'name')


@admin.register(ExpenseRecord)
class ExpenseRecordAdmin(admin.ModelAdmin):
    list_display = ('title', 'category', 'amount', 'spent_on', 'status', 'paid_from_account')
    list_filter = ('status', 'payment_method', 'category')
    search_fields = ('title', 'vendor_name', 'reference_code', 'notes')
    autocomplete_fields = ('category', 'paid_from_account', 'related_booking', 'created_by')
    date_hierarchy = 'spent_on'


@admin.register(CashMovement)
class CashMovementAdmin(admin.ModelAdmin):
    list_display = ('title', 'account', 'direction', 'origin', 'amount', 'occurred_on')
    list_filter = ('direction', 'origin', 'payment_method', 'account')
    search_fields = ('title', 'counterparty', 'reference_code', 'notes')
    autocomplete_fields = ('account', 'linked_expense', 'related_booking', 'created_by')
    date_hierarchy = 'occurred_on'
