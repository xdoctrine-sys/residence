from django import forms

from bookings.models import Booking
from dashboard.form_styles import apply_widget_classes
from dashboard.models import CashMovement, ExpenseCategory, ExpenseRecord, TreasuryAccount


class DateInput(forms.DateInput):
    input_type = 'date'


class ExpenseCategoryForm(forms.ModelForm):
    class Meta:
        model = ExpenseCategory
        fields = ['name', 'kind', 'description', 'sort_order', 'is_active']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        apply_widget_classes(self)


class TreasuryAccountForm(forms.ModelForm):
    class Meta:
        model = TreasuryAccount
        fields = ['name', 'account_type', 'opening_balance', 'description', 'sort_order', 'is_active']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        apply_widget_classes(self)


class ExpenseRecordForm(forms.ModelForm):
    remove_receipt = forms.BooleanField(required=False, label='Remove current invoice')

    class Meta:
        model = ExpenseRecord
        fields = [
            'title',
            'category',
            'vendor_name',
            'amount',
            'spent_on',
            'status',
            'payment_method',
            'paid_from_account',
            'related_booking',
            'reference_code',
            'notes',
            'receipt',
        ]
        widgets = {
            'spent_on': DateInput(),
            'notes': forms.Textarea(attrs={'rows': 4}),
            'receipt': forms.FileInput(),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['receipt'].label = 'Invoice or screenshot'
        self.fields['receipt'].help_text = 'Upload a PDF invoice or screenshot proof.'
        self.fields['related_booking'].queryset = Booking.objects.all()
        self.fields['related_booking'].required = False
        self.fields['related_booking'].empty_label = 'Not linked to a booking'
        self.fields['paid_from_account'].required = False
        self.fields['paid_from_account'].empty_label = 'No treasury account'
        apply_widget_classes(self)

    def save(self, commit=True):
        instance = super().save(commit=False)
        if self.cleaned_data.get('remove_receipt') and instance.receipt:
            instance.receipt.delete(save=False)
            instance.receipt = None
        if commit:
            instance.save()
        return instance


class CashMovementForm(forms.ModelForm):
    remove_attachment = forms.BooleanField(required=False, label='Remove current document')

    class Meta:
        model = CashMovement
        fields = [
            'title',
            'account',
            'direction',
            'origin',
            'amount',
            'occurred_on',
            'payment_method',
            'linked_expense',
            'related_booking',
            'counterparty',
            'reference_code',
            'notes',
            'attachment',
        ]
        widgets = {
            'occurred_on': DateInput(),
            'notes': forms.Textarea(attrs={'rows': 4}),
            'attachment': forms.FileInput(),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['attachment'].label = 'Receipt, screenshot or proof'
        self.fields['attachment'].help_text = 'Attach a PDF, invoice or screenshot for traceability.'
        self.fields['linked_expense'].required = False
        self.fields['linked_expense'].empty_label = 'No linked expense'
        self.fields['related_booking'].required = False
        self.fields['related_booking'].empty_label = 'No linked booking'
        self.fields['linked_expense'].queryset = ExpenseRecord.objects.select_related('category').all()
        self.fields['related_booking'].queryset = Booking.objects.all()
        apply_widget_classes(self)

    def save(self, commit=True):
        instance = super().save(commit=False)
        if self.cleaned_data.get('remove_attachment') and instance.attachment:
            instance.attachment.delete(save=False)
            instance.attachment = None
        if commit:
            instance.save()
        return instance
