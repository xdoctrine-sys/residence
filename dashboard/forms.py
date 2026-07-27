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
        self.fields['name'].label = 'اسم الفئة'
        self.fields['kind'].label = 'نوع الفئة'
        self.fields['description'].label = 'الوصف'
        self.fields['sort_order'].label = 'ترتيب الظهور'
        self.fields['is_active'].label = 'تفعيل الفئة'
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
        self.fields['name'].label = 'اسم الحساب'
        self.fields['account_type'].label = 'نوع الحساب'
        self.fields['opening_balance'].label = 'الرصيد الافتتاحي'
        self.fields['description'].label = 'الوصف'
        self.fields['sort_order'].label = 'ترتيب الظهور'
        self.fields['is_active'].label = 'تفعيل الحساب'
        apply_widget_classes(self)


class ExpenseRecordForm(forms.ModelForm):
    remove_receipt = forms.BooleanField(required=False, label='حذف الفاتورة الحالية')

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
        self.fields['title'].label = 'عنوان المصروف'
        self.fields['category'].label = 'الفئة'
        self.fields['vendor_name'].label = 'اسم المورد'
        self.fields['amount'].label = 'المبلغ'
        self.fields['spent_on'].label = 'تاريخ الصرف'
        self.fields['status'].label = 'الحالة'
        self.fields['payment_method'].label = 'طريقة الدفع'
        self.fields['paid_from_account'].label = 'الحساب المدفوع منه'
        self.fields['related_booking'].label = 'الحجز المرتبط'
        self.fields['reference_code'].label = 'المرجع'
        self.fields['notes'].label = 'ملاحظات'
        self.fields['receipt'].label = 'فاتورة أو لقطة شاشة'
        self.fields['receipt'].help_text = 'ارفع ملف PDF أو صورة تثبت العملية.'
        self.fields['related_booking'].queryset = Booking.objects.all()
        self.fields['related_booking'].required = False
        self.fields['related_booking'].empty_label = 'بدون ربط بحجز'
        self.fields['paid_from_account'].required = False
        self.fields['paid_from_account'].empty_label = 'بدون حساب خزينة'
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
    remove_attachment = forms.BooleanField(required=False, label='حذف المستند الحالي')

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
        self.fields['title'].label = 'عنوان الحركة'
        self.fields['account'].label = 'الحساب'
        self.fields['direction'].label = 'اتجاه الحركة'
        self.fields['origin'].label = 'المصدر'
        self.fields['amount'].label = 'المبلغ'
        self.fields['occurred_on'].label = 'تاريخ الحركة'
        self.fields['payment_method'].label = 'طريقة الدفع'
        self.fields['linked_expense'].label = 'المصروف المرتبط'
        self.fields['related_booking'].label = 'الحجز المرتبط'
        self.fields['counterparty'].label = 'الطرف المقابل'
        self.fields['reference_code'].label = 'المرجع'
        self.fields['notes'].label = 'ملاحظات'
        self.fields['attachment'].label = 'إثبات أو لقطة شاشة أو مستند'
        self.fields['attachment'].help_text = 'أرفق PDF أو صورة كمرجع للحركة.'
        self.fields['linked_expense'].required = False
        self.fields['linked_expense'].empty_label = 'بدون مصروف مرتبط'
        self.fields['related_booking'].required = False
        self.fields['related_booking'].empty_label = 'بدون حجز مرتبط'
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
