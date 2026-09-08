from django import forms
from datetime import timedelta

from dashboard.form_styles import apply_widget_classes
from bookings.models import BlockedDate, Booking, SpecialPrice
from bookings.services import calculate_booking_price, validate_booking_request
from django.utils import timezone


class DateInput(forms.DateInput):
    input_type = 'date'

    def __init__(self, attrs=None, min_today=False, **kwargs):
        attrs = dict(attrs or {})
        if min_today:
            today_local = timezone.localdate()
            attrs.setdefault('min', today_local.isoformat())
        super().__init__(attrs=attrs, **kwargs)


class AdminBookingForm(forms.ModelForm):
    rooms_count = forms.IntegerField(min_value=1, required=False, initial=1)
    manual_price_per_night = forms.CharField(max_length=64, required=False, empty_value=None)
    advance_amount = forms.CharField(max_length=64, required=False, empty_value='0')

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
            'manual_price_per_night',
            'advance_amount',
        ]
        widgets = {
            'check_in': forms.HiddenInput(),
            'check_out': forms.HiddenInput(),
            'rooms_count': forms.HiddenInput(),
            'guests_count': forms.HiddenInput(),
            'full_name': forms.HiddenInput(),
            'email': forms.HiddenInput(),
            'customer_message': forms.HiddenInput(),
            'admin_note': forms.Textarea(attrs={'rows': 3}),
            'manual_price_per_night': forms.TextInput(attrs={
                'type': 'text',
                'inputmode': 'decimal',
                'step': '0.001',
                'min': '0',
                'autocomplete': 'off',
                'placeholder': 'السعر لكل ليلة (يدوي)',
            }),
            'advance_amount': forms.TextInput(attrs={
                'type': 'text',
                'inputmode': 'decimal',
                'step': '0.001',
                'min': '0',
                'autocomplete': 'off',
                'placeholder': 'المبلغ المدفوع مقدماً',
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['rooms_count'].initial = self.fields['rooms_count'].initial or 1
        # Simplified admin manual booking: only phone is mandatory and visible.
        # check_in/check_out are populated via the calendar (hidden) — form-level clean()
        # will enforce at least check_in presence and coerce single-day to check_in+1.
        self.fields['check_in'].required = False
        self.fields['check_out'].required = False
        self.fields['rooms_count'].required = False
        self.fields['guests_count'].required = False
        self.fields['guests_count'].initial = 1
        self.fields['guests_count'].widget = forms.HiddenInput()
        self.fields['full_name'].required = False
        if 'email' in self.fields:
            self.fields['email'].required = False
        if 'customer_message' in self.fields:
            self.fields['customer_message'].required = False
        # Administrative fields: the dashboard UI still exposes these selects but must not
        # block the submit if somehow missing; fall back to safe defaults.
        # NOTE: Create-only form subclasses remove these fields from Meta.fields, so the
        # parent __init__ must never assume they exist.
        if 'payment_method' in self.fields:
            self.fields['payment_method'].required = False
            if not self.fields['payment_method'].initial:
                self.fields['payment_method'].initial = Booking.PaymentMethod.CASH
        if 'payment_status' in self.fields:
            self.fields['payment_status'].required = False
            if not self.fields['payment_status'].initial:
                self.fields['payment_status'].initial = Booking.PaymentStatus.UNPAID
        if 'status' in self.fields:
            self.fields['status'].required = False
            if not self.fields['status'].initial:
                self.fields['status'].initial = Booking.Status.CONFIRMED
        self.fields['phone'].required = True
        self.fields['phone'].error_messages['required'] = "رقم الهاتف مطلوب. / Phone number is required."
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
            'manual_price_per_night': 'السعر لكل ليلة (يدوي)',
            'advance_amount': 'المبلغ المدفوع مقدماً',
        }
        for field_name, label in labels.items():
            if field_name in self.fields:
                self.fields[field_name].label = label
        # Important: apply_widget_classes BEFORE forcing specific widget overrides,
        # otherwise NumberInput class defaults will silently clobber TextInput config.
        apply_widget_classes(self)
        # Visible pricing fields: use text + inputmode=decimal to avoid
        # number-input quirks (spin arrows, premature submit/recalc triggers).
        from django.forms import TextInput as _TextInput

        class DecimalTextInput(_TextInput):
            input_type = 'text'

        base_cls_manual = self.fields['manual_price_per_night'].widget.attrs.get('class') or ''
        manual_widget_attrs = {
            'class': base_cls_manual,
            'inputmode': 'decimal',
            'step': '0.001',
            'min': '0',
            'autocomplete': 'off',
            'placeholder': 'السعر لكل ليلة (يدوي)',
        }
        self.fields['manual_price_per_night'].widget = DecimalTextInput(attrs=manual_widget_attrs)

        base_cls_adv = self.fields['advance_amount'].widget.attrs.get('class') or ''
        adv_widget_attrs = {
            'class': base_cls_adv,
            'inputmode': 'decimal',
            'step': '0.001',
            'min': '0',
            'autocomplete': 'off',
            'placeholder': 'المبلغ المدفوع مقدماً',
        }
        self.fields['advance_amount'].widget = DecimalTextInput(attrs=adv_widget_attrs)

    def clean_rooms_count(self):
        value = self.cleaned_data.get('rooms_count')
        try:
            value = int(value or 0)
        except (TypeError, ValueError):
            value = 0
        if value < 1:
            value = 1
        return value

    def clean_guests_count(self):
        value = self.cleaned_data.get('guests_count')
        try:
            value = int(value or 0)
        except (TypeError, ValueError):
            value = 0
        if value < 1:
            value = 1
        return value

    def clean_full_name(self):
        value = (self.cleaned_data.get('full_name') or '').strip()
        if not value:
            value = 'Dashboard booking'
        return value

    def clean_email(self):
        value = (self.cleaned_data.get('email') or '').strip()
        return value

    def clean_customer_message(self):
        value = (self.cleaned_data.get('customer_message') or '').strip()
        return value

    def clean_phone(self):
        value = (self.cleaned_data.get('phone') or '').strip()
        if not value:
            raise forms.ValidationError("رقم الهاتف مطلوب. / Phone number is required.")
        return value

    def clean_manual_price_per_night(self):
        from decimal import Decimal
        raw = self.data.get('manual_price_per_night')
        if raw is None:
            raw = ''
        raw_str = str(raw).strip()
        if not raw_str:
            return None
        normalized = raw_str
        try:
            ARABIC_INDIC_MAP = {'٠':'0','١':'1','٢':'2','٣':'3','٤':'4','٥':'5','٦':'6','٧':'7','٨':'8','٩':'9'}
            EASTERN_AR_MAP = {'۰':'0','۱':'1','۲':'2','۳':'3','۴':'4','۵':'5','۶':'6','۷':'7','۸':'8','۹':'9'}
            ARABIC_SEP_MAP = {'٫':'.', '٬':','}
            normalized = ''.join(
                ARABIC_INDIC_MAP.get(ch, EASTERN_AR_MAP.get(ch, ARABIC_SEP_MAP.get(ch, ch)))
                for ch in normalized
            )
            has_comma = ',' in normalized
            has_period = '.' in normalized
            if has_comma and has_period:
                normalized = normalized.replace(',', '')
            elif has_comma:
                normalized = normalized.replace(',', '.')
            v = Decimal(normalized)
        except Exception:
            raise forms.ValidationError("صيغة السعر لكل ليلة غير صالحة.")
        if v < 0:
            raise forms.ValidationError("لا يمكن أن يكون السعر لكل ليلة بالسالب.")
        if v.as_tuple().exponent < -3:
            raise forms.ValidationError("السعر لكل ليلة لا يمكن أن يحتوي على أكثر من 3 خانات عشرية.")
        MAX_VAL = Decimal('999999999.999')
        if v > MAX_VAL:
            raise forms.ValidationError("السعر لكل ليلة كبير جداً.")
        return v

    def clean_advance_amount(self):
        from decimal import Decimal
        raw = self.data.get('advance_amount')
        if raw is None:
            raw = ''
        raw_str = str(raw).strip()
        if not raw_str:
            return Decimal('0')
        normalized = raw_str
        try:
            ARABIC_INDIC_MAP = {'٠':'0','١':'1','٢':'2','٣':'3','٤':'4','٥':'5','٦':'6','٧':'7','٨':'8','٩':'9'}
            EASTERN_AR_MAP = {'۰':'0','۱':'1','۲':'2','۳':'3','۴':'4','۵':'5','۶':'6','۷':'7','۸':'8','۹':'9'}
            ARABIC_SEP_MAP = {'٫':'.', '٬':','}
            normalized = ''.join(
                ARABIC_INDIC_MAP.get(ch, EASTERN_AR_MAP.get(ch, ARABIC_SEP_MAP.get(ch, ch)))
                for ch in normalized
            )
            has_comma = ',' in normalized
            has_period = '.' in normalized
            if has_comma and has_period:
                normalized = normalized.replace(',', '')
            elif has_comma:
                normalized = normalized.replace(',', '.')
            v = Decimal(normalized)
        except Exception:
            v = Decimal('0')
        if v < 0:
            raise forms.ValidationError("لا يمكن أن يكون المبلغ المدفوع مقدماً بالسالب.")
        if v.as_tuple().exponent < -3:
            raise forms.ValidationError("المبلغ المدفوع مقدماً لا يمكن أن يحتوي على أكثر من 3 خانات عشرية.")
        MAX_VAL = Decimal('999999999.999')
        if v > MAX_VAL:
            raise forms.ValidationError("المبلغ المدفوع مقدماً كبير جداً.")
        return v

    def clean_payment_method(self):
        value = (self.cleaned_data.get('payment_method') or '').strip()
        allowed = {choice[0] for choice in Booking.PaymentMethod.choices}
        if value not in allowed:
            value = Booking.PaymentMethod.CASH
        return value

    def clean_payment_status(self):
        value = (self.cleaned_data.get('payment_status') or '').strip()
        allowed = {choice[0] for choice in Booking.PaymentStatus.choices}
        if value not in allowed:
            value = Booking.PaymentStatus.UNPAID
        return value

    def clean_status(self):
        value = (self.cleaned_data.get('status') or '').strip()
        allowed = {choice[0] for choice in Booking.Status.choices}
        if value not in allowed:
            value = Booking.Status.CONFIRMED
        return value

    def clean(self):
        from decimal import Decimal
        from django.utils import timezone
        cleaned_data = super().clean()
        check_in = cleaned_data.get('check_in')
        check_out = cleaned_data.get('check_out')
        if not check_in:
            raise forms.ValidationError(
                "يرجى اختيار يوم واحد على الأقل للحجز."
            )
        today_local = timezone.localdate()
        is_new = self.instance.pk is None
        if is_new and check_in < today_local:
            raise forms.ValidationError(
                "لا يمكن أن يكون تاريخ الدخول في الماضي. تاريخ اليوم هو %s." % (today_local.isoformat(),)
            )
        if not check_out or check_out <= check_in:
            check_out = check_in + timedelta(days=1)
            cleaned_data['check_out'] = check_out
        guests_count = int(cleaned_data.get('guests_count') or 1)
        rooms_count = int(cleaned_data.get('rooms_count') or 1)
        cleaned_data['guests_count'] = guests_count
        cleaned_data['rooms_count'] = rooms_count
        if not cleaned_data.get('full_name'):
            cleaned_data['full_name'] = 'Dashboard booking'
        if cleaned_data.get('email') is None:
            cleaned_data['email'] = ''
        if cleaned_data.get('customer_message') is None:
            cleaned_data['customer_message'] = ''
        if not cleaned_data.get('payment_method'):
            cleaned_data['payment_method'] = Booking.PaymentMethod.CASH
        if not cleaned_data.get('payment_status'):
            cleaned_data['payment_status'] = Booking.PaymentStatus.UNPAID
        if not cleaned_data.get('status'):
            cleaned_data['status'] = Booking.Status.CONFIRMED
        delta_days = (check_out - check_in).days
        if delta_days <= 0:
            delta_days = 1
        cleaned_data['nights_count'] = delta_days

        manual_price_per_night = cleaned_data.get('manual_price_per_night')
        advance = cleaned_data.get('advance_amount')
        if advance is None:
            advance = Decimal('0')
        try:
            advance = Decimal(str(advance))
        except Exception:
            advance = Decimal('0')
        cleaned_data['advance_amount'] = advance

        if manual_price_per_night is not None:
            try:
                manual_price = Decimal(str(manual_price_per_night))
            except Exception:
                manual_price = Decimal('0')
            nightly_subtotal = manual_price * Decimal(delta_days)
            total_price = nightly_subtotal * Decimal(rooms_count)
            price_per_night_snapshot = manual_price
            price_breakdown = [
                {
                    'name': 'Manual override price per night',
                    'price_per_night': str(manual_price),
                    'nights': delta_days,
                    'subtotal': str(nightly_subtotal),
                    'rooms': rooms_count,
                }
            ]
            cleaned_data['price_per_night_snapshot'] = price_per_night_snapshot
            cleaned_data['price_breakdown_snapshot'] = price_breakdown
            cleaned_data['total_price'] = total_price
            cleaned_data['manual_price_per_night'] = manual_price_per_night
        else:
            errors = validate_booking_request(check_in, check_out, guests_count, rooms_count)
            if errors:
                raise forms.ValidationError(errors)
            pricing = calculate_booking_price(check_in, check_out, rooms_count)
            cleaned_data['total_price'] = pricing['total']
            cleaned_data['price_per_night_snapshot'] = pricing['default_price_per_night']
            cleaned_data['price_breakdown_snapshot'] = pricing.get('breakdown', [])
            cleaned_data['manual_price_per_night'] = None

        if cleaned_data.get('total_price') is not None and advance > cleaned_data['total_price']:
            raise forms.ValidationError(
                "المبلغ المدفوع مقدماً أكبر من إجمالي سعر الحجز. / Advance amount cannot exceed the booking total."
            )
        return cleaned_data

    def save(self, commit=True):
        from decimal import Decimal
        booking = super().save(commit=False)
        if not self.cleaned_data.get('check_in') or not self.cleaned_data.get('check_out'):
            raise ValueError(
                "Booking save aborted: check_in/check_out must be provided by the caller."
            )
        if self.cleaned_data.get('manual_price_per_night') is not None:
            booking.nights_count = int(self.cleaned_data.get('nights_count') or 1)
            booking.price_per_night_snapshot = self.cleaned_data['price_per_night_snapshot']
            booking.price_breakdown_snapshot = self.cleaned_data['price_breakdown_snapshot'] or []
            booking.total_price = self.cleaned_data['total_price']
            booking.manual_price_per_night = self.cleaned_data['manual_price_per_night']
        else:
            pricing = calculate_booking_price(
                self.cleaned_data['check_in'],
                self.cleaned_data['check_out'],
                self.cleaned_data['rooms_count'],
            )
            booking.nights_count = pricing['nights_count']
            booking.price_per_night_snapshot = pricing['default_price_per_night']
            booking.price_breakdown_snapshot = pricing['breakdown']
            booking.total_price = pricing['total']
            booking.manual_price_per_night = None
        adv = self.cleaned_data.get('advance_amount')
        if adv is None:
            adv = Decimal('0')
        try:
            booking.advance_amount = Decimal(str(adv))
        except Exception:
            booking.advance_amount = Decimal('0')
        if commit:
            booking.save()
        return booking


class DashboardBookingCreateForm(AdminBookingForm):
    """Simplified dashboard create form. Only exposes the fields needed for quick
    manual creation (phone + price + advance). Hidden defaults are still applied
    at clean/save time: rooms_count=1, guests_count=1, full_name='Dashboard booking',
    status=confirmed, payment_method=cash, payment_status=unpaid."""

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
            'customer_message',
            'booking_origin',
            'manual_price_per_night',
            'advance_amount',
        ]
        widgets = {
            'check_in': forms.HiddenInput(),
            'check_out': forms.HiddenInput(),
            'rooms_count': forms.HiddenInput(),
            'guests_count': forms.HiddenInput(),
            'full_name': forms.TextInput(attrs={
                'type': 'text',
                'autocomplete': 'name',
                'placeholder': 'مثال: أحمد محمد علي أو Ahmed Ali',
                'class': 'py-3 px-4 block w-full rounded-xl border border-slate-300 bg-white focus:border-indigo-500 focus:ring-indigo-500',
            }),
            'email': forms.HiddenInput(),
            'customer_message': forms.HiddenInput(),
            'booking_origin': forms.Select(attrs={
                'class': 'py-3 px-4 pe-9 block w-full rounded-xl border border-slate-300 bg-white focus:border-indigo-500 focus:ring-indigo-500',
            }),
            'manual_price_per_night': forms.TextInput(attrs={
                'type': 'text',
                'inputmode': 'decimal',
                'step': '0.001',
                'min': '0',
                'autocomplete': 'off',
                'placeholder': 'السعر لكل ليلة (يدوي)',
            }),
            'advance_amount': forms.TextInput(attrs={
                'type': 'text',
                'inputmode': 'decimal',
                'step': '0.001',
                'min': '0',
                'autocomplete': 'off',
                'placeholder': 'المبلغ المدفوع مقدماً',
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Create-only: do not include payment/status/admin fields in the form
        # (clean() will still set safe defaults programmatically).
        for field_name in ('payment_method', 'payment_status', 'status', 'admin_note'):
            if field_name in self.fields:
                del self.fields[field_name]
        self.fields['phone'].required = True
        self.fields['booking_origin'].required = False


class DashboardBookingEditForm(AdminBookingForm):
    """Dashboard edit form: includes status / payment / admin_note fields in
    addition to the standard contact/stay/pricing fields."""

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
            'booking_origin',
            'manual_price_per_night',
            'advance_amount',
        ]
        widgets = {
            'check_in': forms.HiddenInput(),
            'check_out': forms.HiddenInput(),
            'rooms_count': forms.HiddenInput(),
            'guests_count': forms.HiddenInput(),
            'full_name': forms.HiddenInput(),
            'email': forms.HiddenInput(),
            'customer_message': forms.HiddenInput(),
            'admin_note': forms.Textarea(attrs={'rows': 3}),
            'booking_origin': forms.Select(attrs={
                'class': 'py-3 px-4 pe-9 block w-full rounded-xl border border-slate-300 bg-white focus:border-indigo-500 focus:ring-indigo-500',
            }),
            'manual_price_per_night': forms.TextInput(attrs={
                'type': 'text',
                'inputmode': 'decimal',
                'step': '0.001',
                'min': '0',
                'autocomplete': 'off',
                'placeholder': 'السعر لكل ليلة (يدوي)',
            }),
            'advance_amount': forms.TextInput(attrs={
                'type': 'text',
                'inputmode': 'decimal',
                'step': '0.001',
                'min': '0',
                'autocomplete': 'off',
                'placeholder': 'المبلغ المدفوع مقدماً',
            }),
        }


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
            'check_in': DateInput(min_today=True),
            'check_out': DateInput(min_today=True),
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
