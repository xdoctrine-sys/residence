import json
from datetime import timedelta
from decimal import Decimal

from django.contrib import messages
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q, Sum
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.clickjacking import xframe_options_sameorigin
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST

from bookings.forms import (
    AdminBookingForm, BlockedDateForm, BookingRequestForm, SpecialPriceForm,
    DashboardBookingCreateForm, DashboardBookingEditForm,
)
from bookings.models import BlockedDate, Booking, BookingDocument, SpecialPrice
from bookings.services import get_dashboard_calendar_events, get_day_availability
from bookings.services.invoice_pdf import build_booking_invoice_pdf, get_invoice_number
from core.forms import SiteSettingsForm
from core.models import SiteSettings
from dashboard.access import dashboard_user_required
from dashboard.forms import CashMovementForm, ExpenseCategoryForm, ExpenseRecordForm, TreasuryAccountForm
from dashboard.models import CashMovement, ExpenseCategory, ExpenseRecord, TreasuryAccount, ensure_finance_defaults
from media_gallery.forms import HomeSlideForm
from media_gallery.models import HomeSlide
from notifications.forms import NotificationPreferenceForm
from notifications.models import NotificationPreference
from notifications.services import save_admin_notification_token, save_subscription


ZERO_DECIMAL = Decimal('0.00')


def format_amount(value, decimal_places=2):
    try:
        amount = Decimal(str(value))
    except Exception:
        amount = ZERO_DECIMAL
    fmt = f",.{decimal_places}f"
    return format(amount, fmt)


BOOKINGS_LIST_SORT_OPTIONS = {
    'newest': ('-created_at', '-id'),
    'oldest': ('created_at', 'id'),
    'arrival_soon': ('check_in', 'id'),
    'arrival_late': ('-check_in', '-id'),
    'total_high': ('-total_price', '-id'),
    'total_low': ('total_price', 'id'),
}
BOOKINGS_LIST_DEFAULT_SORT = 'newest'
BOOKINGS_LIST_SORT_LABELS_AR = [
    ('newest', 'الأحدث أولاً'),
    ('oldest', 'الأقدم أولاً'),
    ('arrival_soon', 'الأقرب وصولاً'),
    ('arrival_late', 'الأبعد وصولاً'),
    ('total_high', 'الأعلى سعراً'),
    ('total_low', 'الأقل سعراً'),
]
BOOKINGS_LIST_PER_PAGE_OPTIONS = (10, 20, 50, 100)
BOOKINGS_LIST_DEFAULT_PER_PAGE = 20


def apply_bookings_list_ordering(queryset, sort_key):
    ordering = BOOKINGS_LIST_SORT_OPTIONS.get(sort_key, BOOKINGS_LIST_SORT_OPTIONS[BOOKINGS_LIST_DEFAULT_SORT])
    return queryset.order_by(*ordering)


def amount_sum(queryset):
    return queryset.aggregate(total=Sum('amount'))['total'] or ZERO_DECIMAL


def movement_sum(queryset, directions):
    return queryset.filter(direction__in=directions).aggregate(total=Sum('amount'))['total'] or ZERO_DECIMAL


@dashboard_user_required
def home(request):
    settings = SiteSettings.load()
    recent_bookings = Booking.objects.all().order_by('-created_at', '-id')[:6]
    today_availability = get_day_availability(day=timezone.localdate(), include_pending=False)

    calendar_mode = getattr(settings, 'dashboard_calendar_mode', SiteSettings.DASHBOARD_CALENDAR_FULL) or SiteSettings.DASHBOARD_CALENDAR_FULL
    if calendar_mode not in {SiteSettings.DASHBOARD_CALENDAR_FULL, SiteSettings.DASHBOARD_CALENDAR_SHORT}:
        calendar_mode = SiteSettings.DASHBOARD_CALENDAR_FULL

    today = timezone.localdate()
    month_start = today.replace(day=1)
    if month_start.month == 12:
        month_end = month_start.replace(year=month_start.year + 1, month=1, day=1)
    else:
        month_end = month_start.replace(month=month_start.month + 1, day=1)
    month_overlap_filter = Q(check_in__lt=month_end) & Q(check_out__gt=month_start)

    revenue_eligible_qs = Booking.objects.filter(
        Q(status=Booking.Status.CONFIRMED) | Q(advance_amount__gt=0)
    ).exclude(status=Booking.Status.CANCELLED)
    confirmed_bookings_qs = Booking.objects.filter(status=Booking.Status.CONFIRMED)
    confirmed_revenue_raw = revenue_eligible_qs.aggregate(total=Sum('total_price'))['total'] or ZERO_DECIMAL

    month_qs = Booking.objects.filter(month_overlap_filter)
    month_confirmed_qs = month_qs.filter(status=Booking.Status.CONFIRMED)
    month_pending_qs = month_qs.filter(status=Booking.Status.PENDING)
    month_completed_qs = month_qs.filter(status=Booking.Status.COMPLETED)
    month_cancelled_qs = month_qs.filter(status=Booking.Status.CANCELLED)
    month_revenue_qs = month_qs.filter(
        Q(status=Booking.Status.CONFIRMED) | Q(status=Booking.Status.COMPLETED) | Q(advance_amount__gt=0)
    ).exclude(status=Booking.Status.CANCELLED)
    month_revenue_raw = month_revenue_qs.aggregate(total=Sum('total_price'))['total'] or ZERO_DECIMAL
    month_label = month_start.strftime('%Y-%m')

    context = {
        'total_rooms': settings.total_rooms,
        'pending_count': Booking.objects.filter(status=Booking.Status.PENDING).count(),
        'confirmed_count': confirmed_bookings_qs.count(),
        'revenue_eligible_count': revenue_eligible_qs.count(),
        'estimated_revenue': confirmed_revenue_raw,
        'estimated_revenue_formatted': format_amount(confirmed_revenue_raw, decimal_places=2),
        'month_label': month_label,
        'month_confirmed_count': month_confirmed_qs.count(),
        'month_pending_count': month_pending_qs.count(),
        'month_completed_count': month_completed_qs.count(),
        'month_cancelled_count': month_cancelled_qs.count(),
        'month_revenue': month_revenue_raw,
        'month_revenue_formatted': format_amount(month_revenue_raw, decimal_places=2),
        'recent_bookings': recent_bookings,
        'availability_today': today_availability.available_for_confirmed,
        'show_booking_secondary_markers': False,
        'calendar_mode': calendar_mode,
        'site_settings': settings,
    }
    return render(request, 'dashboard/home.html', context)


@dashboard_user_required
def finance_overview(request):
    ensure_finance_defaults()
    today = timezone.localdate()
    week_start = today - timedelta(days=today.weekday())
    month_start = today.replace(day=1)

    if request.method == 'POST':
        form_kind = (request.POST.get('form_kind') or '').strip()
        if form_kind == 'category':
            category_form = ExpenseCategoryForm(request.POST, prefix='category')
            account_form = TreasuryAccountForm(prefix='account')
            if category_form.is_valid():
                category_form.save()
                messages.success(request, 'تمت إضافة فئة المصروف بنجاح.')
                return redirect('dashboard:finance')
        elif form_kind == 'account':
            category_form = ExpenseCategoryForm(prefix='category')
            account_form = TreasuryAccountForm(request.POST, prefix='account')
            if account_form.is_valid():
                account_form.save()
                messages.success(request, 'تمت إضافة حساب الخزينة بنجاح.')
                return redirect('dashboard:finance')
        else:
            category_form = ExpenseCategoryForm(prefix='category')
            account_form = TreasuryAccountForm(prefix='account')
    else:
        category_form = ExpenseCategoryForm(prefix='category')
        account_form = TreasuryAccountForm(prefix='account')

    expenses = ExpenseRecord.objects.select_related('category', 'paid_from_account', 'related_booking')
    movements = CashMovement.objects.select_related('account', 'linked_expense', 'related_booking')
    accounts = list(TreasuryAccount.objects.all())
    active_categories = ExpenseCategory.objects.filter(is_active=True)

    month_paid_expenses = amount_sum(expenses.filter(status=ExpenseRecord.Status.PAID, spent_on__range=(month_start, today)))
    week_paid_expenses = amount_sum(expenses.filter(status=ExpenseRecord.Status.PAID, spent_on__range=(week_start, today)))
    outstanding_expenses = amount_sum(expenses.filter(status__in=[ExpenseRecord.Status.DRAFT, ExpenseRecord.Status.DUE]))
    month_inflow = movement_sum(
        movements.filter(occurred_on__range=(month_start, today)),
        [CashMovement.Direction.INFLOW, CashMovement.Direction.TRANSFER_IN, CashMovement.Direction.ADJUSTMENT_PLUS],
    )
    month_outflow = movement_sum(
        movements.filter(occurred_on__range=(month_start, today)),
        [CashMovement.Direction.OUTFLOW, CashMovement.Direction.TRANSFER_OUT, CashMovement.Direction.ADJUSTMENT_MINUS],
    )
    current_balance = sum((account.current_balance for account in accounts), ZERO_DECIMAL)

    context = {
        'expense_count': expenses.count(),
        'movement_count': movements.count(),
        'account_count': len(accounts),
        'category_count': active_categories.count(),
        'month_paid_expenses': month_paid_expenses,
        'week_paid_expenses': week_paid_expenses,
        'outstanding_expenses': outstanding_expenses,
        'month_inflow': month_inflow,
        'month_outflow': month_outflow,
        'net_cashflow': month_inflow - month_outflow,
        'current_balance': current_balance,
        'recent_expenses': expenses[:6],
        'recent_movements': movements[:6],
        'accounts': accounts,
        'categories': ExpenseCategory.objects.all(),
        'category_form': category_form,
        'account_form': account_form,
        'today': today,
        'week_start': week_start,
        'month_start': month_start,
    }
    return render(request, 'dashboard/finance/overview.html', context)


@dashboard_user_required
def finance_expenses(request, pk=None):
    ensure_finance_defaults()
    expense_obj = get_object_or_404(ExpenseRecord, pk=pk) if pk else None
    expenses = ExpenseRecord.objects.select_related('category', 'paid_from_account', 'related_booking')

    status = (request.GET.get('status') or '').strip()
    category_id = (request.GET.get('category') or '').strip()
    payment_method = (request.GET.get('payment_method') or '').strip()
    account_id = (request.GET.get('account') or '').strip()
    query = (request.GET.get('query') or '').strip()
    date_from = (request.GET.get('date_from') or '').strip()
    date_to = (request.GET.get('date_to') or '').strip()
    has_receipt = (request.GET.get('has_receipt') or '').strip()

    if status:
        expenses = expenses.filter(status=status)
    if category_id.isdigit():
        expenses = expenses.filter(category_id=int(category_id))
    if payment_method:
        expenses = expenses.filter(payment_method=payment_method)
    if account_id.isdigit():
        expenses = expenses.filter(paid_from_account_id=int(account_id))
    if query:
        expenses = expenses.filter(
            Q(title__icontains=query)
            | Q(vendor_name__icontains=query)
            | Q(reference_code__icontains=query)
        )
    if date_from:
        expenses = expenses.filter(spent_on__gte=parse_date(date_from))
    if date_to:
        expenses = expenses.filter(spent_on__lte=parse_date(date_to))
    if has_receipt == 'yes':
        expenses = expenses.exclude(Q(receipt='') | Q(receipt__isnull=True))
    elif has_receipt == 'no':
        expenses = expenses.filter(Q(receipt='') | Q(receipt__isnull=True))

    if request.method == 'POST':
        form = ExpenseRecordForm(request.POST, request.FILES, instance=expense_obj)
        if form.is_valid():
            expense = form.save(commit=False)
            expense.created_by = expense.created_by or request.user
            expense.save()
            messages.success(request, 'تم حفظ المصروف بنجاح.')
            return redirect('dashboard:finance_expenses')
    else:
        form = ExpenseRecordForm(instance=expense_obj)

    context = {
        'expenses': expenses,
        'form': form,
        'editing_expense': expense_obj,
        'categories': ExpenseCategory.objects.filter(is_active=True),
        'accounts': TreasuryAccount.objects.filter(is_active=True),
        'status_choices': ExpenseRecord.Status.choices,
        'payment_method_choices': ExpenseRecord.PaymentMethod.choices,
        'filters': {
            'status': status,
            'category': category_id,
            'payment_method': payment_method,
            'account': account_id,
            'query': query,
            'date_from': date_from,
            'date_to': date_to,
            'has_receipt': has_receipt,
        },
        'total_paid': amount_sum(expenses.filter(status=ExpenseRecord.Status.PAID)),
        'total_outstanding': amount_sum(expenses.filter(status__in=[ExpenseRecord.Status.DRAFT, ExpenseRecord.Status.DUE])),
        'receipt_count': expenses.exclude(Q(receipt='') | Q(receipt__isnull=True)).count(),
    }
    return render(request, 'dashboard/finance/expenses.html', context)


@dashboard_user_required
@require_POST
def finance_expense_delete(request, pk):
    expense = get_object_or_404(ExpenseRecord, pk=pk)
    expense.delete()
    messages.success(request, 'تم حذف المصروف بنجاح.')
    return redirect('dashboard:finance_expenses')


@dashboard_user_required
def finance_treasury(request, pk=None):
    ensure_finance_defaults()
    movement_obj = get_object_or_404(CashMovement, pk=pk) if pk else None
    movements = CashMovement.objects.select_related('account', 'linked_expense', 'related_booking')

    direction = (request.GET.get('direction') or '').strip()
    origin = (request.GET.get('origin') or '').strip()
    account_id = (request.GET.get('account') or '').strip()
    query = (request.GET.get('query') or '').strip()
    date_from = (request.GET.get('date_from') or '').strip()
    date_to = (request.GET.get('date_to') or '').strip()
    with_attachment = (request.GET.get('with_attachment') or '').strip()

    if direction:
        movements = movements.filter(direction=direction)
    if origin:
        movements = movements.filter(origin=origin)
    if account_id.isdigit():
        movements = movements.filter(account_id=int(account_id))
    if query:
        movements = movements.filter(
            Q(title__icontains=query)
            | Q(counterparty__icontains=query)
            | Q(reference_code__icontains=query)
        )
    if date_from:
        movements = movements.filter(occurred_on__gte=parse_date(date_from))
    if date_to:
        movements = movements.filter(occurred_on__lte=parse_date(date_to))
    if with_attachment == 'yes':
        movements = movements.exclude(Q(attachment='') | Q(attachment__isnull=True))
    elif with_attachment == 'no':
        movements = movements.filter(Q(attachment='') | Q(attachment__isnull=True))

    if request.method == 'POST':
        form = CashMovementForm(request.POST, request.FILES, instance=movement_obj)
        if form.is_valid():
            movement = form.save(commit=False)
            movement.created_by = movement.created_by or request.user
            movement.save()
            messages.success(request, 'تم حفظ حركة الخزينة بنجاح.')
            return redirect('dashboard:finance_treasury')
    else:
        form = CashMovementForm(instance=movement_obj)

    inflow_total = movement_sum(
        movements,
        [CashMovement.Direction.INFLOW, CashMovement.Direction.TRANSFER_IN, CashMovement.Direction.ADJUSTMENT_PLUS],
    )
    outflow_total = movement_sum(
        movements,
        [CashMovement.Direction.OUTFLOW, CashMovement.Direction.TRANSFER_OUT, CashMovement.Direction.ADJUSTMENT_MINUS],
    )

    context = {
        'movements': movements,
        'form': form,
        'editing_movement': movement_obj,
        'accounts': TreasuryAccount.objects.filter(is_active=True),
        'direction_choices': CashMovement.Direction.choices,
        'origin_choices': CashMovement.Origin.choices,
        'filters': {
            'direction': direction,
            'origin': origin,
            'account': account_id,
            'query': query,
            'date_from': date_from,
            'date_to': date_to,
            'with_attachment': with_attachment,
        },
        'inflow_total': inflow_total,
        'outflow_total': outflow_total,
        'net_total': inflow_total - outflow_total,
        'attachment_count': movements.exclude(Q(attachment='') | Q(attachment__isnull=True)).count(),
        'account_balances': TreasuryAccount.objects.filter(is_active=True),
    }
    return render(request, 'dashboard/finance/treasury.html', context)


@dashboard_user_required
@require_POST
def finance_treasury_delete(request, pk):
    movement = get_object_or_404(CashMovement, pk=pk)
    movement.delete()
    messages.success(request, 'تم حذف حركة الخزينة بنجاح.')
    return redirect('dashboard:finance_treasury')


@dashboard_user_required
def bookings_list(request):
    base_queryset = Booking.objects.all()
    status = (request.GET.get('status') or '').strip()
    mobile = (request.GET.get('mobile') or '').strip()
    specific_date_raw = (request.GET.get('specific_date') or '').strip()
    specific_date = parse_date(specific_date_raw) if specific_date_raw else None

    # Count total cancelled BEFORE filtering (for the "show hidden cancelled" banner)
    # We only need counts that respect the secondary filters (mobile/specific_date)
    cancelled_base = base_queryset
    if mobile:
        cancelled_base = cancelled_base.filter(phone__icontains=mobile)
    if specific_date:
        cancelled_base = cancelled_base.filter(check_in__lte=specific_date, check_out__gte=specific_date)
    hidden_cancelled_count = cancelled_base.filter(status=Booking.Status.CANCELLED).count()

    include_cancelled_raw = (request.GET.get('include_cancelled') or '').strip()
    include_cancelled = include_cancelled_raw in ('1', 'true', 'on')

    bookings = base_queryset

    if status:
        bookings = bookings.filter(status=status)
    else:
        # Default behaviour: hide CANCELLED unless user explicitly asks for include_cancelled
        if not include_cancelled:
            bookings = bookings.exclude(status=Booking.Status.CANCELLED)
    if mobile:
        bookings = bookings.filter(phone__icontains=mobile)
    if specific_date:
        bookings = bookings.filter(check_in__lte=specific_date, check_out__gte=specific_date)

    sort = (request.GET.get('sort') or '').strip() or BOOKINGS_LIST_DEFAULT_SORT
    if sort not in BOOKINGS_LIST_SORT_OPTIONS:
        sort = BOOKINGS_LIST_DEFAULT_SORT
    bookings = apply_bookings_list_ordering(bookings, sort)

    try:
        per_page = int(request.GET.get('per_page', BOOKINGS_LIST_DEFAULT_PER_PAGE))
    except (TypeError, ValueError):
        per_page = BOOKINGS_LIST_DEFAULT_PER_PAGE
    if per_page not in BOOKINGS_LIST_PER_PAGE_OPTIONS:
        min_opt = min(BOOKINGS_LIST_PER_PAGE_OPTIONS)
        max_opt = max(BOOKINGS_LIST_PER_PAGE_OPTIONS)
        if per_page < min_opt:
            per_page = min_opt
        elif per_page > max_opt:
            per_page = max_opt
        else:
            per_page = BOOKINGS_LIST_DEFAULT_PER_PAGE

    paginator = Paginator(bookings, per_page)
    page_number = request.GET.get('page', 1)
    try:
        page_obj = paginator.page(page_number)
    except Exception:
        page_obj = paginator.page(1)

    query_params = request.GET.copy()
    query_params.pop('page', None)
    try:
        query_params_str = query_params.urlencode()
    except Exception:
        query_params_str = ''

    # Build safe toggle URL for include_cancelled banner (keeps other filters)
    toggle_params = request.GET.copy()
    toggle_params.pop('page', None)
    if include_cancelled:
        toggle_params.pop('include_cancelled', None)
    else:
        toggle_params['include_cancelled'] = '1'
    try:
        include_cancelled_toggle_params_str = toggle_params.urlencode()
    except Exception:
        include_cancelled_toggle_params_str = ''

    start_idx = page_obj.start_index() if page_obj.paginator.count else 0
    end_idx = page_obj.end_index() if page_obj.paginator.count else 0

    return render(request, 'dashboard/bookings/list.html', {
        'bookings': page_obj.object_list,
        'page_obj': page_obj,
        'paginator': paginator,
        'per_page': per_page,
        'per_page_options': BOOKINGS_LIST_PER_PAGE_OPTIONS,
        'current_sort': sort,
        'sort_options': BOOKINGS_LIST_SORT_LABELS_AR,
        'status_choices': Booking.Status.choices,
        'filters': {
            'status': status,
            'mobile': mobile,
            'specific_date': specific_date_raw,
            'include_cancelled': include_cancelled,
        },
        'query_params': query_params_str,
        'include_cancelled_toggle_params': include_cancelled_toggle_params_str,
        'hidden_cancelled_count': hidden_cancelled_count,
        'showing_start': start_idx,
        'showing_end': end_idx,
        'total_count': paginator.count,
        'show_booking_secondary_markers': False,
    })


@dashboard_user_required
@ensure_csrf_cookie
def booking_detail(request, pk):
    booking = get_object_or_404(Booking, pk=pk)
    site_settings = SiteSettings.load()
    documents = booking.documents.select_related('uploaded_by').all() if booking.pk else []
    return render(request, 'dashboard/bookings/detail.html', {
        'booking': booking,
        'site_settings': site_settings,
        'show_booking_secondary_markers': False,
        'documents': documents,
        'doc_type_choices': BookingDocument.DocType.choices,
        'doc_upload_max_size_mb': round(BookingDocument.MAX_UPLOAD_SIZE_BYTES / (1024 * 1024), 1),
    })


def _build_invoice_pdf_response(request, booking, disposition="inline"):
    """Build a PDF HttpResponse for a given booking with the given Content-Disposition.

    - inline disposition: used for desktop iframe embedding (SAMEORIGIN)
    - attachment disposition: used for mobile native download (default iPhone)
    """
    from urllib.parse import quote
    settings = SiteSettings.load()
    try:
        terms_url = request.build_absolute_uri(reverse('core:public_terms_and_rules'))
    except Exception:
        terms_url = None
    pdf_buffer = build_booking_invoice_pdf(booking, settings, terms_url=terms_url)
    invoice_number = get_invoice_number(booking, settings)
    pdf_bytes = pdf_buffer.getvalue()
    response = HttpResponse(pdf_bytes, content_type="application/pdf")
    safe_filename = f"invoice-{invoice_number}-{booking.id}.pdf"
    response["Content-Length"] = str(len(pdf_bytes))
    response["X-Content-Type-Options"] = "nosniff"
    response["X-Frame-Options"] = "SAMEORIGIN"
    quoted = quote(safe_filename)
    if disposition == "attachment":
        response["Content-Disposition"] = (
            f"attachment; filename*=UTF-8''{quoted}; filename=\"{safe_filename}\""
        )
        response["Cache-Control"] = "private, no-transform, max-age=0, must-revalidate"
    else:
        response["Content-Disposition"] = (
            f'inline; filename*=UTF-8\'\'{quoted}; filename="{safe_filename}"'
        )
        response["Cache-Control"] = "private, max-age=0, must-revalidate"
    return response


@dashboard_user_required
@require_GET
def booking_invoice_preview(request, booking_id):
    """Preview page (HTML) with custom toolbar for desktop, plus direct native PDF CTA for mobile."""
    booking = get_object_or_404(Booking, id=booking_id)
    site_settings = SiteSettings.load()
    return render(request, 'dashboard/bookings/invoice_preview.html', {
        'booking': booking,
        'site_settings': site_settings,
        'show_booking_secondary_markers': False,
    })


@dashboard_user_required
@xframe_options_sameorigin
@require_GET
def booking_invoice_inline(request, booking_id):
    """PDF served inline, optimized for iframe embed (SAMEORIGIN)."""
    booking = get_object_or_404(Booking, id=booking_id)
    return _build_invoice_pdf_response(request, booking, disposition="inline")


@dashboard_user_required
@require_GET
def booking_invoice_view(request, booking_id):
    """PDF served inline as a top-level page for iPhone/iOS native viewer (no iframe)."""
    booking = get_object_or_404(Booking, id=booking_id)
    response = _build_invoice_pdf_response(request, booking, disposition="inline")
    response["Content-Security-Policy"] = "frame-ancestors 'self'"
    return response


@dashboard_user_required
@require_GET
def booking_invoice_download(request, booking_id):
    """PDF served as attachment (forced download)."""
    booking = get_object_or_404(Booking, id=booking_id)
    return _build_invoice_pdf_response(request, booking, disposition="attachment")


@dashboard_user_required
@require_GET
def booking_invoice_ios_download(request, booking_id):
    """iOS/mobile-specific raw file download route.

    Uses application/octet-stream + aggressive no-cache headers and always
    attachment disposition so Safari treats the response as a raw file download
    instead of rendering inline as a web page.
    """
    booking = get_object_or_404(Booking, id=booking_id)
    site_settings = SiteSettings.load()
    try:
        terms_url = request.build_absolute_uri(reverse('core:public_terms_and_rules'))
    except Exception:
        terms_url = None
    pdf_buffer = build_booking_invoice_pdf(booking, site_settings, terms_url=terms_url)
    invoice_number = get_invoice_number(booking, site_settings)
    pdf_bytes = pdf_buffer.getvalue()
    filename = f"invoice-{invoice_number}-{booking.id}.pdf"
    response = HttpResponse(pdf_bytes, content_type="application/octet-stream")
    response["Content-Length"] = str(len(pdf_bytes))
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, no-store, max-age=0, must-revalidate"
    response["Pragma"] = "no-cache"
    response["X-Frame-Options"] = "DENY"
    return response


@dashboard_user_required
@require_GET
def booking_invoice_pdf(request, booking_id):
    """Backward-compatible legacy endpoint — redirects to the native PDF viewer page (/invoice/view/)."""
    return redirect(reverse('dashboard:booking_invoice_view', kwargs={'booking_id': booking_id}))


@dashboard_user_required
def booking_manual_create(request):
    if request.method == 'POST':
        from datetime import date, timedelta
        post_data = request.POST.copy()

        raw_check_in = (post_data.get('check_in') or '').strip()
        raw_check_out = (post_data.get('check_out') or '').strip()
        try:
            check_in_obj = date.fromisoformat(raw_check_in) if raw_check_in else None
        except ValueError:
            check_in_obj = None
        try:
            check_out_obj = date.fromisoformat(raw_check_out) if raw_check_out else None
        except ValueError:
            check_out_obj = None
        # Admin manual dashboard: single-day click should work (JS adds +1 but
        # keep this safety net so the form never blocks for "missing out" or
        # for check_out equal to / earlier than check_in).
        if check_in_obj and (not check_out_obj or check_out_obj <= check_in_obj):
            post_data['check_out'] = (check_in_obj + timedelta(days=1)).isoformat()

        # Silent defaults for admin manual booking (fields not shown in dashboard UI).
        raw_guests = post_data.get('guests_count')
        try:
            guests_value = int(raw_guests or 0)
        except (TypeError, ValueError):
            guests_value = 0
        if guests_value < 1:
            post_data['guests_count'] = '1'

        raw_rooms = post_data.get('rooms_count')
        try:
            rooms_value = int(raw_rooms or 0)
        except (TypeError, ValueError):
            rooms_value = 0
        if rooms_value < 1:
            post_data['rooms_count'] = '1'

        if not (post_data.get('full_name') or '').strip():
            post_data['full_name'] = 'Dashboard booking'
        if post_data.get('email') is None:
            post_data['email'] = ''
        if post_data.get('customer_message') is None:
            post_data['customer_message'] = ''
        # Create-only: backend-forced defaults for payment/status (no form fields).
        # clean() will also enforce them as a safety net.
        if not (post_data.get('payment_method') or '').strip():
            post_data['payment_method'] = Booking.PaymentMethod.CASH
        if not (post_data.get('payment_status') or '').strip():
            post_data['payment_status'] = Booking.PaymentStatus.UNPAID
        if not (post_data.get('status') or '').strip():
            post_data['status'] = Booking.Status.CONFIRMED

        form = DashboardBookingCreateForm(post_data)
        if form.is_valid():
            booking = form.save()
            # Explicitly enforce create-time defaults again (guards against any
            # missing coercion inside the form without touching DB schema).
            changed = False
            if booking.payment_method != Booking.PaymentMethod.CASH:
                booking.payment_method = Booking.PaymentMethod.CASH
                changed = True
            if booking.payment_status != Booking.PaymentStatus.UNPAID:
                booking.payment_status = Booking.PaymentStatus.UNPAID
                changed = True
            if booking.status != Booking.Status.CONFIRMED:
                booking.status = Booking.Status.CONFIRMED
                changed = True
            if changed:
                booking.save(update_fields=['payment_method', 'payment_status', 'status', 'updated_at'])
            created_docs = _save_booking_documents_from_files(
                request,
                booking,
                request.FILES.getlist('booking_documents'),
                doc_type_value=post_data.get('booking_doc_type'),
            )
            if created_docs > 0:
                messages.success(request, f'تمت إضافة الحجز اليدوي بنجاح ورفع {created_docs} مستند.')
            else:
                messages.success(request, 'تمت إضافة الحجز اليدوي بنجاح.')
            return redirect('dashboard:booking_detail', pk=booking.pk)
    else:
        initial = {
            'guests_count': 1,
            'rooms_count': 1,
            'full_name': 'Dashboard booking',
            'email': '',
            'customer_message': '',
        }
        form = DashboardBookingCreateForm(initial=initial)
    return render(request, 'dashboard/bookings/form.html', {
        'form': form,
        'title': 'إضافة حجز يدوي',
        'is_admin_form': True,
        'is_create': True,
        'is_edit': False,
        'documents': [],
        'doc_type_choices': BookingDocument.DocType.choices,
        'doc_upload_max_size_mb': round(BookingDocument.MAX_UPLOAD_SIZE_BYTES / (1024 * 1024), 1),
    })


@dashboard_user_required
def booking_edit(request, pk):
    booking = get_object_or_404(Booking, pk=pk)
    if request.method == 'POST':
        from datetime import date, timedelta
        post_data = request.POST.copy()

        raw_check_in = (post_data.get('check_in') or '').strip()
        raw_check_out = (post_data.get('check_out') or '').strip()
        try:
            check_in_obj = date.fromisoformat(raw_check_in) if raw_check_in else None
        except ValueError:
            check_in_obj = None
        try:
            check_out_obj = date.fromisoformat(raw_check_out) if raw_check_out else None
        except ValueError:
            check_out_obj = None
        if check_in_obj and (not check_out_obj or check_out_obj <= check_in_obj):
            post_data['check_out'] = (check_in_obj + timedelta(days=1)).isoformat()

        # Silent defaults for admin manual booking (fields not shown in dashboard UI).
        raw_guests = post_data.get('guests_count')
        try:
            guests_value = int(raw_guests or 0)
        except (TypeError, ValueError):
            guests_value = 0
        if guests_value < 1:
            post_data['guests_count'] = '1'

        raw_rooms = post_data.get('rooms_count')
        try:
            rooms_value = int(raw_rooms or 0)
        except (TypeError, ValueError):
            rooms_value = 0
        if rooms_value < 1:
            post_data['rooms_count'] = '1'

        if not (post_data.get('full_name') or '').strip():
            post_data['full_name'] = booking.full_name or 'Dashboard booking'
        if post_data.get('email') is None:
            post_data['email'] = booking.email or ''
        if post_data.get('customer_message') is None:
            post_data['customer_message'] = booking.customer_message or ''

        form = DashboardBookingEditForm(post_data, request.FILES, instance=booking)
        if form.is_valid():
            booking = form.save()
            created_docs = _save_booking_documents_from_files(
                request,
                booking,
                request.FILES.getlist('booking_documents'),
                doc_type_value=post_data.get('booking_doc_type'),
            )
            if created_docs > 0:
                messages.success(request, f'تم تحديث الحجز بنجاح ورفع {created_docs} مستند جديد.')
            else:
                messages.success(request, 'تم تحديث الحجز بنجاح.')
            return redirect('dashboard:booking_detail', pk=booking.pk)
    else:
        initial = {
            'check_in': booking.check_in.isoformat() if booking.check_in else '',
            'check_out': booking.check_out.isoformat() if booking.check_out else '',
            'guests_count': booking.guests_count or 1,
            'rooms_count': booking.rooms_count or 1,
            'full_name': booking.full_name,
            'email': booking.email or '',
            'customer_message': booking.customer_message or '',
            'manual_price_per_night': booking.manual_price_per_night if booking.manual_price_per_night is not None else '',
            'advance_amount': booking.advance_amount,
            'payment_method': booking.payment_method,
            'payment_status': booking.payment_status,
            'status': booking.status,
            'admin_note': booking.admin_note or '',
        }
        form = DashboardBookingEditForm(instance=booking, initial=initial)
    documents = booking.documents.select_related('uploaded_by').all() if booking.pk else []
    return render(request, 'dashboard/bookings/form.html', {
        'form': form,
        'title': f'تعديل الحجز #{booking.id}',
        'booking': booking,
        'documents': documents,
        'doc_type_choices': BookingDocument.DocType.choices,
        'doc_upload_max_size_mb': round(BookingDocument.MAX_UPLOAD_SIZE_BYTES / (1024 * 1024), 1),
        'is_admin_form': True,
        'is_create': False,
        'is_edit': True,
    })


@dashboard_user_required
def calendar_view(request):
    settings = SiteSettings.load()
    calendar_mode = settings.dashboard_calendar_mode or 'full'
    if calendar_mode not in {SiteSettings.DASHBOARD_CALENDAR_FULL, SiteSettings.DASHBOARD_CALENDAR_SHORT}:
        calendar_mode = SiteSettings.DASHBOARD_CALENDAR_FULL
    return render(request, 'dashboard/calendar.html', {
        'blocked_dates': BlockedDate.objects.all()[:20],
        'block_form': BlockedDateForm(),
        'special_price_form': SpecialPriceForm(initial={'is_active': True}),
        'special_prices': SpecialPrice.objects.all()[:8],
        'calendar_mode': calendar_mode,
    })


@dashboard_user_required
@require_GET
def calendar_api(request):
    return JsonResponse({'events': get_dashboard_calendar_events()})


@dashboard_user_required
@require_GET
def calendar_short_data_api(request):
    from datetime import date, timedelta
    from django.urls import reverse
    import re

    try:
        year = int(request.GET.get('year') or '')
        month = int(request.GET.get('month') or '')
    except (TypeError, ValueError):
        today_local = timezone.localdate()
        year = today_local.year
        month = today_local.month
    if year < 2000 or year > 2100 or month < 1 or month > 12:
        today_local = timezone.localdate()
        year = today_local.year
        month = today_local.month

    # Compute month range and booking overlap inside it.
    month_start = date(year, month, 1)
    if month == 12:
        next_month_start = date(year + 1, 1, 1)
    else:
        next_month_start = date(year, month + 1, 1)
    month_end_exclusive = next_month_start
    # A booking is in month range if its stay interval [check_in, check_out-1] overlaps [month_start, month_end_exclusive-1]
    # Equivalent: check_in < month_end_exclusive AND check_out > month_start
    status_visible = {Booking.Status.PENDING, Booking.Status.CONFIRMED, Booking.Status.COMPLETED}
    bookings = (
        Booking.objects
        .filter(status__in=status_visible)
        .filter(check_in__lt=month_end_exclusive, check_out__gt=month_start)
        .select_related()
        .only(
            'id', 'full_name', 'phone', 'email', 'rooms_count', 'guests_count',
            'status', 'payment_status', 'check_in', 'check_out',
            'nights_count', 'total_price',
        )
        .order_by('check_in', 'pk')
    )

    def to_iso(d):
        return d.strftime('%Y-%m-%d')

    def _clean_phone(raw):
        if not raw:
            return ''
        return re.sub(r'[^\d+]', '', str(raw))

    days_data = {}
    for booking in bookings:
        # stay days: start = check_in, end = check_out - 1
        stay_start = booking.check_in
        stay_end_incl = booking.check_out - timedelta(days=1)
        # Clamp to month boundaries
        overlap_start = max(stay_start, month_start)
        overlap_end = min(stay_end_incl, month_end_exclusive - timedelta(days=1))
        if overlap_start > overlap_end:
            continue

        bid = booking.id
        booking_payload = {
            'id': bid,
            'booking_id': bid,
            'guest_name': booking.full_name,
            'guest_phone': booking.phone,
            'guest_phone_clean': _clean_phone(booking.phone),
            'guest_email': booking.email or '',
            'rooms_count': int(booking.rooms_count or 1),
            'guests_count': int(booking.guests_count or 1),
            'status': booking.status,
            'payment_status': booking.payment_status,
            'check_in': to_iso(booking.check_in),
            'check_out': to_iso(booking.check_out),
            'nights_count': int(booking.nights_count or 1),
            'total_price': str(booking.total_price),
            'detail_url': reverse('dashboard:booking_detail', kwargs={'pk': bid}),
            'invoice_view_url': reverse('dashboard:booking_invoice_view', kwargs={'booking_id': bid}),
            'invoice_download_url': reverse('dashboard:booking_invoice_download', kwargs={'booking_id': bid}),
            'invoice_ios_download_url': reverse('dashboard:booking_invoice_ios_download', kwargs={'booking_id': bid}),
            'invoice_pdf_filename': f"invoice-{bid}.pdf",
        }

        cursor = overlap_start
        while cursor <= overlap_end:
            cursor_iso = to_iso(cursor)
            bucket = days_data.setdefault(cursor_iso, {'count': 0, 'bookings': []})
            bucket['count'] += 1
            bucket['bookings'].append(booking_payload)
            cursor = cursor + timedelta(days=1)

    return JsonResponse({
        'year': year,
        'month': month,
        'days': days_data,
    })


@dashboard_user_required
@require_POST
def booking_confirm_api(request, pk):
    booking = get_object_or_404(Booking, pk=pk)
    booking.status = Booking.Status.CONFIRMED
    booking.save(update_fields=['status', 'updated_at'])
    return JsonResponse({'success': True, 'status': booking.status})


@dashboard_user_required
@require_POST
def booking_cancel_api(request, pk):
    booking = get_object_or_404(Booking, pk=pk)
    booking.status = Booking.Status.CANCELLED
    booking.save(update_fields=['status', 'updated_at'])
    return JsonResponse({'success': True, 'status': booking.status})


@dashboard_user_required
@require_POST
def booking_complete(request, pk):
    booking = get_object_or_404(Booking, pk=pk)
    booking.status = Booking.Status.COMPLETED
    booking.admin_note = request.POST.get('admin_note', booking.admin_note)
    booking.save(update_fields=['status', 'admin_note', 'updated_at'])
    messages.success(request, 'تم وضع الحجز كمكتمل.')
    return redirect('dashboard:booking_detail', pk=booking.pk)


@dashboard_user_required
@require_POST
def blocked_date_create_api(request):
    form = BlockedDateForm(request.POST)
    if form.is_valid():
        blocked = form.save()
        return JsonResponse({'success': True, 'id': blocked.pk})
    return JsonResponse({'success': False, 'errors': form.errors}, status=400)


@dashboard_user_required
@require_POST
def blocked_date_delete(request, pk):
    blocked = get_object_or_404(BlockedDate, pk=pk)
    blocked.delete()
    messages.success(request, 'تم حذف فترة الحجب.')
    return redirect('dashboard:calendar')


@dashboard_user_required
def prices_list(request):
    if request.method == 'POST':
        form = SpecialPriceForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'تم إنشاء السعر الخاص بنجاح.')
            return redirect('dashboard:prices')
    else:
        form = SpecialPriceForm(initial={'is_active': True})

    return render(request, 'dashboard/prices/list.html', {
        'prices': SpecialPrice.objects.all(),
        'form': form,
        'editing_price': None,
    })


@dashboard_user_required
def price_edit(request, pk):
    price = get_object_or_404(SpecialPrice, pk=pk)
    if request.method == 'POST':
        form = SpecialPriceForm(request.POST, instance=price)
        if form.is_valid():
            form.save()
            messages.success(request, 'تم تحديث السعر الخاص بنجاح.')
            return redirect('dashboard:prices')
    else:
        form = SpecialPriceForm(instance=price)

    return render(request, 'dashboard/prices/list.html', {
        'prices': SpecialPrice.objects.all(),
        'form': form,
        'editing_price': price,
    })


@dashboard_user_required
@require_POST
def price_toggle(request, pk):
    price = get_object_or_404(SpecialPrice, pk=pk)
    price.is_active = not price.is_active
    price.save(update_fields=['is_active', 'updated_at'])
    messages.success(request, f'تم {"تفعيل" if price.is_active else "تعطيل"} السعر الخاص بنجاح.')
    return redirect('dashboard:prices')


@dashboard_user_required
@require_POST
def price_delete(request, pk):
    price = get_object_or_404(SpecialPrice, pk=pk)
    price.delete()
    messages.success(request, 'تم حذف السعر الخاص بنجاح.')
    return redirect('dashboard:prices')


@dashboard_user_required
@require_POST
def special_price_create_api(request):
    form = SpecialPriceForm(request.POST)
    if form.is_valid():
        price = form.save()
        return JsonResponse({
            'success': True,
            'id': price.pk,
            'name': price.name,
            'start_date': price.start_date.isoformat(),
            'end_date': price.end_date.isoformat(),
        })
    return JsonResponse({'success': False, 'errors': form.errors}, status=400)


@dashboard_user_required
def slides_list(request):
    return render(request, 'dashboard/slides/list.html', {'slides': HomeSlide.objects.all()})


@dashboard_user_required
def slide_form(request, pk=None):
    slide = get_object_or_404(HomeSlide, pk=pk) if pk else None
    if request.method == 'POST':
        form = HomeSlideForm(request.POST, request.FILES, instance=slide)
        if form.is_valid():
            form.save()
            messages.success(request, 'تم حفظ الشريحة بنجاح.')
            return redirect('dashboard:slides_list')
    else:
        form = HomeSlideForm(instance=slide)
    return render(request, 'dashboard/slides/form.html', {'form': form, 'title': 'تعديل الشريحة' if slide else 'إضافة شريحة', 'object': slide})


@dashboard_user_required
@require_POST
def slide_delete(request, pk):
    slide = get_object_or_404(HomeSlide, pk=pk)
    slide.delete()
    messages.success(request, 'تم حذف الشريحة بنجاح.')
    return redirect('dashboard:slides_list')


@dashboard_user_required
@require_POST
def slides_reorder_api(request):
    try:
        data = json.loads(request.body.decode('utf-8') or '{}')
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'error': 'بيانات JSON غير صالحة.'}, status=400)

    raw_ids = data.get('ordered_ids') or data.get('ids') or []
    if not isinstance(raw_ids, list):
        return JsonResponse({'success': False, 'error': 'يجب أن تكون ordered_ids قائمة.'}, status=400)

    ordered_ids = []
    seen = set()
    for value in raw_ids:
        try:
            slide_id = int(value)
        except (TypeError, ValueError):
            continue
        if slide_id in seen:
            continue
        seen.add(slide_id)
        ordered_ids.append(slide_id)

    if not ordered_ids:
        return JsonResponse({'success': False, 'error': 'لم يتم إرسال معرفات الشرائح.'}, status=400)

    slide_map = HomeSlide.objects.in_bulk(ordered_ids)
    if len(slide_map) != len(ordered_ids):
        return JsonResponse({'success': False, 'error': 'واحد أو أكثر من معرفات الشرائح غير صالح.'}, status=400)

    with transaction.atomic():
        for index, slide_id in enumerate(ordered_ids):
            HomeSlide.objects.filter(pk=slide_id).update(sort_order=index)

    return JsonResponse({'success': True, 'ordered_ids': ordered_ids})


@dashboard_user_required
def settings_view(request):
    settings_obj = SiteSettings.load()
    if request.method == 'POST':
        form = SiteSettingsForm(request.POST, request.FILES, instance=settings_obj)
        if form.is_valid():
            form.save()
            messages.success(request, 'تم تحديث إعدادات الموقع بنجاح.')
            return redirect('dashboard:settings')
    else:
        form = SiteSettingsForm(instance=settings_obj)
    return render(request, 'dashboard/settings/form.html', {'form': form, 'object': settings_obj})


@dashboard_user_required
def notification_settings_view(request):
    notification_settings = NotificationPreference.load()
    if request.method == 'POST':
        form = NotificationPreferenceForm(request.POST, instance=notification_settings)
        if form.is_valid():
            form.save()
            messages.success(request, 'تم تحديث إعدادات الإشعارات بنجاح.')
            return redirect('dashboard:notification_settings')
    else:
        form = NotificationPreferenceForm(instance=notification_settings)
    return render(request, 'dashboard/settings/notifications.html', {
        'form': form,
        'object': notification_settings,
        'webpush_is_configured': notification_settings.webpush_is_configured,
        'firebase_is_configured': notification_settings.firebase_is_configured,
    })


@dashboard_user_required
@require_GET
def pending_bookings_notifications_api(request):
    from datetime import timedelta
    from django.utils import timezone
    now = timezone.now()
    recency_cutoff = now - timedelta(days=2)
    target_statuses = {Booking.Status.PENDING, Booking.Status.CONFIRMED}
    recent_bookings = (
        Booking.objects.filter(status__in=target_statuses, created_at__gte=recency_cutoff)
        .order_by('-created_at')[:10]
    )
    latest = []
    for booking in recent_bookings:
        status_value = booking.status
        if status_value == Booking.Status.PENDING:
            status_label = 'معلق'
            badge_class = 'bg-amber-100 text-amber-700 border-amber-200'
            is_priority = True
        elif status_value == Booking.Status.CONFIRMED:
            status_label = 'مؤكد'
            badge_class = 'bg-indigo-100 text-indigo-700 border-indigo-200'
            is_priority = True
        else:
            status_label = booking.get_status_display() or str(status_value or '')
            badge_class = 'bg-slate-100 text-slate-700 border-slate-200'
            is_priority = False
        latest.append({
            'id': booking.pk,
            'full_name': booking.full_name,
            'check_in': booking.check_in.isoformat(),
            'check_out': booking.check_out.isoformat(),
            'rooms_count': booking.rooms_count,
            'status': status_value,
            'status_label': status_label,
            'badge_class': badge_class,
            'is_priority': bool(is_priority),
            'total_price': str(booking.total_price) if booking.total_price is not None else '0',
            'phone': booking.phone or '',
            'payment_status': booking.payment_status or '',
            'created_at': booking.created_at.isoformat(),
            'booking_url': f'/dashboard/bookings/{booking.pk}/',
        })
    pending_count = Booking.objects.filter(status=Booking.Status.PENDING).count()
    priority_ids = [b['id'] for b in latest if b.get('is_priority')]
    return JsonResponse({
        'count': pending_count,
        'priority_count': len(priority_ids),
        'pending_count': pending_count,
        'latest': latest,
        'server_now': now.isoformat(),
    })


@dashboard_user_required
@require_POST
def notifications_acknowledge_api(request):
    try:
        data = json.loads(request.body.decode('utf-8') or '{}')
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'error': 'بيانات JSON غير صالحة.'}, status=400)

    booking_ids = data.get('booking_ids') or []
    normalized_ids = [int(booking_id) for booking_id in booking_ids if str(booking_id).isdigit()]
    return JsonResponse({'success': True, 'acknowledged_ids': normalized_ids})


@dashboard_user_required
@require_POST
def webpush_subscribe_api(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'error': 'بيانات JSON غير صالحة.'}, status=400)
    sub = save_subscription(request.user, data)
    return JsonResponse({'success': True, 'id': sub.pk})


@dashboard_user_required
@require_POST
def firebase_token_register_api(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'error': 'بيانات JSON غير صالحة.'}, status=400)

    token = data.get('token', '').strip()
    if not token:
        return JsonResponse({'success': False, 'error': 'رمز التوكن مفقود.'}, status=400)

    saved_token = save_admin_notification_token(request.user, token)
    return JsonResponse({'success': True, 'id': saved_token.pk})


def _save_booking_documents_from_files(request, booking, doc_files, doc_type_value=None):
    """Save uploaded documents linked to booking.
    - doc_type is REQUIRED: fallback to ID_CARD if nothing provided (never OTHER fallback).
    - Title/description field removed entirely from UI; title internally defaults to filename only.
    """
    if not booking or not booking.pk:
        return 0
    uploaded_by = request.user if (request and hasattr(request, 'user') and request.user.is_authenticated) else None
    raw_doc_type = (doc_type_value or '').strip()
    valid_doc_types = set(dict(BookingDocument.DocType.choices).keys())
    if raw_doc_type and raw_doc_type in valid_doc_types:
        safe_doc_type = raw_doc_type
    else:
        safe_doc_type = BookingDocument.DocType.ID_CARD
    created_count = 0
    if not doc_files:
        return 0
    for f in doc_files:
        if not f or not getattr(f, 'name', None):
            continue
        try:
            size_ok = f.size <= BookingDocument.MAX_UPLOAD_SIZE_BYTES
        except Exception:
            size_ok = True
        if not size_ok:
            continue
        file_label = getattr(f, 'name', '') or 'document'
        doc = BookingDocument(
            booking=booking,
            doc_type=safe_doc_type,
            title=file_label[:200],
            uploaded_by=uploaded_by,
        )
        doc.document = f
        doc.save()
        created_count += 1
    return created_count


@dashboard_user_required
@require_POST
def booking_document_upload(request, booking_id):
    booking = get_object_or_404(Booking, pk=booking_id)
    uploaded_files = request.FILES.getlist('booking_documents')
    doc_type = (request.POST.get('doc_type') or '').strip()
    saved = _save_booking_documents_from_files(request, booking, uploaded_files, doc_type)
    messages.success(request, f'تم رفع {saved} مستند بنجاح للحجز رقم {booking_id}.')
    next_url = request.POST.get('next') or reverse('dashboard:booking_detail', kwargs={'pk': booking_id})
    return redirect(next_url)


@dashboard_user_required
@require_GET
@xframe_options_sameorigin
def booking_document_download(request, booking_id, doc_id):
    booking = get_object_or_404(Booking, pk=booking_id)
    doc = get_object_or_404(BookingDocument, pk=doc_id, booking=booking)
    if not doc.document:
        messages.error(request, 'هذا المستند غير متوفر حالياً.')
        return redirect('dashboard:booking_detail', pk=booking_id)
    from django.http import FileResponse
    import mimetypes
    file_name = doc.document_name() or f'booking-{booking_id}-doc-{doc_id}'
    content_type, _ = mimetypes.guess_type(file_name)
    content_type = content_type or 'application/octet-stream'
    try:
        file_handle = doc.document.open('rb')
    except Exception:
        messages.error(request, 'تعذر فتح الملف المطلوب.')
        return redirect('dashboard:booking_detail', pk=booking_id)
    response = FileResponse(file_handle, content_type=content_type)
    ascii_name = file_name.encode('ascii', errors='ignore').decode('ascii') or 'document'
    utf8_name = file_name.encode('utf-8', errors='ignore').decode('utf-8')
    response['Content-Disposition'] = (
        f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{utf8_name}"
    )
    try:
        response['Content-Length'] = doc.document.size
    except Exception:
        pass
    return response


@dashboard_user_required
@require_POST
def booking_document_delete(request, booking_id, doc_id):
    booking = get_object_or_404(Booking, pk=booking_id)
    doc = get_object_or_404(BookingDocument, pk=doc_id, booking=booking)
    try:
        if doc.document:
            doc.document.delete(save=False)
    except Exception:
        pass
    doc.delete()
    messages.success(request, 'تم حذف المستند بنجاح.')
    next_url = request.POST.get('next') or reverse('dashboard:booking_detail', kwargs={'pk': booking_id})
    return redirect(next_url)
