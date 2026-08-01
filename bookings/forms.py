
from django import forms

from dashboard.form_styles import apply_widget_classes
from bookings.models import BlockedDate, Booking, SpecialPrice
from bookings.services import calculate_booking_price, validate_booking_request


class DateInput(forms.DateInput):
    input_type = 'date'


class AdminBookingForm(forms.ModelForm):
    rooms_count = forms.IntegerField(min_value=1, required=True, initial=1)

    class Meta:
        model = Booking
        fields = [
            'check_in',
            'check_out',
            'rooms_count',
            'guests_count',
            'full_name',
            'phone',
            'email',
            'payment_method',
            'payment_status',
            'status',
            'customer_message',
            'admin_note',
        ]
        widgets = {
            'check_in': forms.HiddenInput(),
            'check_out': forms.HiddenInput(),
            'customer_message': forms.Textarea(attrs={'rows': 3}),
            'admin_note': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['rooms_count'].initial = self.fields['rooms_count'].initial or 1
        # Admin manual booking does not expose guests count; keep a safe default = 1.
        self.fields['guests_count'].required = False
        self.fields['guests_count'].initial = 1
        self.fields['guests_count'].widget = forms.HiddenInput()
        labels = {
            'check_in': 'تاريخ الدخول',
            'check_out': 'تاريخ الخروج',
            'rooms_count': 'عدد الغرف',
            'guests_count': 'عدد النزلاء',
            'full_name': 'الاسم الكامل',
            'phone': 'رقم الهاتف',
            'email': 'البريد الإلكتروني',
            'payment_method': 'طريقة الدفع',
            'payment_status': 'حالة الدفع',
            'status': 'حالة الحجز',
            'customer_message': 'رسالة العميل',
            'admin_note': 'ملاحظة الإدارة',
        }
        for field_name, label in labels.items():
            self.fields[field_name].label = label
        apply_widget_classes(self)

    def clean_guests_count(self):
        value = self.cleaned_data.get('guests_count')
        try:
            value = int(value or 0)
        except (TypeError, ValueError):
            value = 0
        if value < 1:
            value = 1
        return value

    def clean(self):
        cleaned_data = super().clean()
        check_in = cleaned_data.get('check_in')
        check_out = cleaned_data.get('check_out')
        guests_count = int(cleaned_data.get('guests_count') or 1)
        rooms_count = int(cleaned_data.get('rooms_count') or 1)
        cleaned_data['guests_count'] = guests_count
        cleaned_data['rooms_count'] = rooms_count
        if check_in and check_out:
            errors = validate_booking_request(check_in, check_out, guests_count, rooms_count)
            if errors:
                raise forms.ValidationError(errors)
        return cleaned_data

    def save(self, commit=True):
        booking = super().save(commit=False)
        if self.cleaned_data.get('check_in') and self.cleaned_data.get('check_out'):
            pricing = calculate_booking_price(
                self.cleaned_data['check_in'],
                self.cleaned_data['check_out'],
                self.cleaned_data['rooms_count'],
            )
            booking.nights_count = pricing['nights_count']
            booking.price_per_night_snapshot = pricing['default_price_per_night']
            booking.price_breakdown_snapshot = pricing['breakdown']
            booking.total_price = pricing['total']
        if commit:
            booking.save()
        return booking


class BookingRequestForm(forms.ModelForm):
    rooms_count = forms.IntegerField(min_value=1, required=True, initial=1)

    class Meta:
        model = Booking
        fields = [
            'check_in',
            'check_out',
            'rooms_count',
            'guests_count',
            'full_name',
            'phone',
            'email',
            'payment_method',
            'customer_message',
        ]
        widgets = {
            'check_in': DateInput(),
            'check_out': DateInput(),
            'customer_message': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['rooms_count'].initial = self.fields['rooms_count'].initial or 1
        labels = {
            'check_in': 'تاريخ الدخول',
            'check_out': 'تاريخ الخروج',
            'rooms_count': 'عدد الغرف',
            'guests_count': 'عدد النزلاء',
            'full_name': 'الاسم الكامل',
            'phone': 'رقم الهاتف',
            'email': 'البريد الإلكتروني',
            'payment_method': 'طريقة الدفع',
            'customer_message': 'رسالة العميل',
        }
        for field_name, label in labels.items():
            self.fields[field_name].label = label
        apply_widget_classes(self)

    def clean(self):
        cleaned_data = super().clean()
        check_in = cleaned_data.get('check_in')
        check_out = cleaned_data.get('check_out')
        guests_count = cleaned_data.get('guests_count') or 0
        rooms_count = int(cleaned_data.get('rooms_count') or 1)
        cleaned_data['rooms_count'] = rooms_count
        if check_in and check_out:
            errors = validate_booking_request(check_in, check_out, guests_count, rooms_count)
            if errors:
                raise forms.ValidationError(errors)
        return cleaned_data

    def save(self, commit=True):
        booking = super().save(commit=False)
        pricing = calculate_booking_price(
            self.cleaned_data['check_in'],
            self.cleaned_data['check_out'],
            self.cleaned_data['rooms_count'],
        )
        booking.nights_count = pricing['nights_count']
        booking.price_per_night_snapshot = pricing['default_price_per_night']
        booking.price_breakdown_snapshot = pricing['breakdown']
        booking.total_price = pricing['total']
        booking.payment_status = (
            Booking.PaymentStatus.PENDING
            if booking.payment_method == Booking.PaymentMethod.ONLINE
            else Booking.PaymentStatus.UNPAID
        )
        if commit:
            booking.save()
        return booking


class BlockedDateForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        labels = {
            'start_date': 'تاريخ البداية',
            'end_date': 'تاريخ النهاية',
            'rooms_count': 'عدد الغرف المحجوبة',
            'reason': 'سبب الحجب',
        }
        for field_name, label in labels.items():
            self.fields[field_name].label = label
        apply_widget_classes(self)

    class Meta:
        model = BlockedDate
        fields = ['start_date', 'end_date', 'rooms_count', 'reason']
        widgets = {'start_date': DateInput(), 'end_date': DateInput()}

    def clean(self):
        cleaned_data = super().clean()
        start_date = cleaned_data.get('start_date')
        end_date = cleaned_data.get('end_date')
        if start_date and end_date and end_date < start_date:
            self.add_error('end_date', 'يجب أن يكون تاريخ النهاية بعد أو مساويًا لتاريخ البداية.')
        return cleaned_data


class SpecialPriceForm(forms.ModelForm):
    class Meta:
        model = SpecialPrice
        fields = ['name', 'start_date', 'end_date', 'price_per_night', 'notes', 'is_active']
        widgets = {
            'start_date': DateInput(),
            'end_date': DateInput(),
            'notes': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        labels = {
            'name': 'اسم السعر الخاص',
            'start_date': 'تاريخ البداية',
            'end_date': 'تاريخ النهاية',
            'price_per_night': 'سعر الليلة',
            'notes': 'ملاحظات',
            'is_active': 'تفعيل السعر',
        }
        for field_name, label in labels.items():
            self.fields[field_name].label = label
        apply_widget_classes(self)
