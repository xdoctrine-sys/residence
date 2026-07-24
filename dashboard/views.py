
import json

from django.contrib import messages
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.dateparse import parse_date
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from dashboard.access import dashboard_user_required
from bookings.forms import BlockedDateForm, BookingRequestForm, SpecialPriceForm
from bookings.models import BlockedDate, Booking, SpecialPrice
from bookings.services import get_dashboard_calendar_events, get_day_availability
from core.forms import SiteSettingsForm
from core.models import SiteSettings
from media_gallery.forms import HomeSlideForm
from media_gallery.models import HomeSlide
from notifications.forms import NotificationPreferenceForm
from notifications.models import NotificationPreference
from notifications.services import save_admin_notification_token, save_subscription


@dashboard_user_required
def home(request):
    settings = SiteSettings.load()
    recent_bookings = Booking.objects.all()[:6]
    today_availability = get_day_availability(day=timezone.localdate(), include_pending=False)
    context = {
        'total_rooms': settings.total_rooms,
        'pending_count': Booking.objects.filter(status=Booking.Status.PENDING).count(),
        'confirmed_count': Booking.objects.filter(status=Booking.Status.CONFIRMED).count(),
        'estimated_revenue': sum(booking.total_price for booking in Booking.objects.filter(status=Booking.Status.CONFIRMED)),
        'recent_bookings': recent_bookings,
        'availability_today': today_availability.available_for_confirmed,
    }
    return render(request, 'dashboard/home.html', context)


@dashboard_user_required
def bookings_list(request):
    bookings = Booking.objects.all()
    status = (request.GET.get('status') or '').strip()
    mobile = (request.GET.get('mobile') or '').strip()
    specific_date_raw = (request.GET.get('specific_date') or '').strip()
    specific_date = parse_date(specific_date_raw) if specific_date_raw else None

    if status:
        bookings = bookings.filter(status=status)
    if mobile:
        bookings = bookings.filter(phone__icontains=mobile)
    if specific_date:
        bookings = bookings.filter(check_in__lte=specific_date, check_out__gte=specific_date)

    return render(request, 'dashboard/bookings/list.html', {
        'bookings': bookings,
        'status_choices': Booking.Status.choices,
        'filters': {
            'status': status,
            'mobile': mobile,
            'specific_date': specific_date_raw,
        },
    })


@dashboard_user_required
def booking_detail(request, pk):
    booking = get_object_or_404(Booking, pk=pk)
    return render(request, 'dashboard/bookings/detail.html', {'booking': booking})


@dashboard_user_required
def booking_manual_create(request):
    if request.method == 'POST':
        form = BookingRequestForm(request.POST)
        if form.is_valid():
            booking = form.save(commit=False)
            booking.status = Booking.Status.CONFIRMED
            booking.save()
            messages.success(request, 'Manual booking added successfully.')
            return redirect('dashboard:bookings_list')
    else:
        form = BookingRequestForm()
    return render(request, 'dashboard/bookings/form.html', {'form': form, 'title': 'Add manual booking'})


@dashboard_user_required
def calendar_view(request):
    return render(request, 'dashboard/calendar.html', {
        'blocked_dates': BlockedDate.objects.all()[:20],
        'block_form': BlockedDateForm(),
        'special_price_form': SpecialPriceForm(initial={'is_active': True}),
        'special_prices': SpecialPrice.objects.all()[:8],
    })


@dashboard_user_required
@require_GET
def calendar_api(request):
    return JsonResponse({'events': get_dashboard_calendar_events()})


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
    messages.success(request, 'Booking marked as completed.')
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
    messages.success(request, 'Blocked period removed.')
    return redirect('dashboard:calendar')


@dashboard_user_required
def prices_list(request):
    if request.method == 'POST':
        form = SpecialPriceForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Special price created successfully.')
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
            messages.success(request, 'Special price updated successfully.')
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
    messages.success(request, f'Special price {"enabled" if price.is_active else "disabled"} successfully.')
    return redirect('dashboard:prices')


@dashboard_user_required
@require_POST
def price_delete(request, pk):
    price = get_object_or_404(SpecialPrice, pk=pk)
    price.delete()
    messages.success(request, 'Special price deleted successfully.')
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
            messages.success(request, 'Slide saved successfully.')
            return redirect('dashboard:slides_list')
    else:
        form = HomeSlideForm(instance=slide)
    return render(request, 'dashboard/slides/form.html', {'form': form, 'title': 'Edit slide' if slide else 'Add slide', 'object': slide})


@dashboard_user_required
@require_POST
def slide_delete(request, pk):
    slide = get_object_or_404(HomeSlide, pk=pk)
    slide.delete()
    messages.success(request, 'Slide deleted successfully.')
    return redirect('dashboard:slides_list')


@dashboard_user_required
@require_POST
def slides_reorder_api(request):
    try:
        data = json.loads(request.body.decode('utf-8') or '{}')
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'error': 'Invalid JSON payload.'}, status=400)

    raw_ids = data.get('ordered_ids') or data.get('ids') or []
    if not isinstance(raw_ids, list):
        return JsonResponse({'success': False, 'error': 'ordered_ids must be a list.'}, status=400)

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
        return JsonResponse({'success': False, 'error': 'No slide ids provided.'}, status=400)

    slide_map = HomeSlide.objects.in_bulk(ordered_ids)
    if len(slide_map) != len(ordered_ids):
        return JsonResponse({'success': False, 'error': 'One or more slide ids are invalid.'}, status=400)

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
            messages.success(request, 'Site settings updated successfully.')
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
            messages.success(request, 'Notification settings updated successfully.')
            return redirect('dashboard:notification_settings')
    else:
        form = NotificationPreferenceForm(instance=notification_settings)
    return render(request, 'dashboard/settings/notifications.html', {
        'form': form,
        'object': notification_settings,
    })


@dashboard_user_required
@require_GET
def pending_bookings_notifications_api(request):
    pending_bookings = Booking.objects.filter(status=Booking.Status.PENDING).order_by('-created_at')[:10]
    latest = [
        {
            'id': booking.pk,
            'full_name': booking.full_name,
            'check_in': booking.check_in.isoformat(),
            'check_out': booking.check_out.isoformat(),
            'rooms_count': booking.rooms_count,
            'created_at': booking.created_at.isoformat(),
            'booking_url': f'/dashboard/bookings/{booking.pk}/',
        }
        for booking in pending_bookings
    ]
    return JsonResponse({
        'count': Booking.objects.filter(status=Booking.Status.PENDING).count(),
        'latest': latest,
    })


@dashboard_user_required
@require_POST
def notifications_acknowledge_api(request):
    try:
        data = json.loads(request.body.decode('utf-8') or '{}')
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'error': 'Invalid JSON payload.'}, status=400)

    booking_ids = data.get('booking_ids') or []
    normalized_ids = [int(booking_id) for booking_id in booking_ids if str(booking_id).isdigit()]
    return JsonResponse({'success': True, 'acknowledged_ids': normalized_ids})


@dashboard_user_required
@require_POST
def webpush_subscribe_api(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'error': 'Invalid JSON payload.'}, status=400)
    sub = save_subscription(request.user, data)
    return JsonResponse({'success': True, 'id': sub.pk})


@dashboard_user_required
@require_POST
def firebase_token_register_api(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'error': 'Invalid JSON payload.'}, status=400)

    token = data.get('token', '').strip()
    if not token:
        return JsonResponse({'success': False, 'error': 'Missing token.'}, status=400)

    saved_token = save_admin_notification_token(request.user, token)
    return JsonResponse({'success': True, 'id': saved_token.pk})
