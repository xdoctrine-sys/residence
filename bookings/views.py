
from datetime import datetime

from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_POST

from bookings.forms import BookingRequestForm
from bookings.models import Booking
from bookings.services import calculate_booking_price, get_public_availability_events
from core.models import SiteSettings
from notifications.services import send_new_booking_notification


@require_GET
def api_availability(request):
    try:
        rooms_count = int(request.GET.get('rooms_count', '1'))
    except ValueError:
        return JsonResponse({'error': 'Invalid rooms_count.'}, status=400)
    rooms_count = max(1, rooms_count)
    return JsonResponse({'events': get_public_availability_events(rooms_count)})


@require_GET
def api_price(request):
    try:
        check_in = datetime.strptime(request.GET.get('check_in', ''), '%Y-%m-%d').date()
        check_out = datetime.strptime(request.GET.get('check_out', ''), '%Y-%m-%d').date()
        rooms_count = int(request.GET.get('rooms_count', '1'))
    except (TypeError, ValueError):
        return JsonResponse({'ok': False, 'error': 'Invalid dates or rooms_count.'}, status=400)

    try:
        pricing = calculate_booking_price(check_in, check_out, max(1, rooms_count))
    except ValueError as error:
        return JsonResponse({'ok': False, 'error': str(error)}, status=400)

    payload = {
        'ok': True,
        'check_in': check_in.isoformat(),
        'check_out': check_out.isoformat(),
        'currency': pricing['currency'],
        'nights_count': pricing['nights_count'],
        'rooms_count': pricing['rooms_count'],
        'default_price_per_night': str(pricing['default_price_per_night']),
        'total': str(pricing['total']),
        'breakdown': pricing['breakdown'],
    }
    payload['pricing'] = {
        'nights_count': payload['nights_count'],
        'price_per_night': payload['default_price_per_night'],
        'rooms_count': payload['rooms_count'],
        'total': payload['total'],
        'currency': payload['currency'],
        'breakdown': payload['breakdown'],
    }
    return JsonResponse(payload)


@require_POST
def api_booking_create(request):
    form = BookingRequestForm(request.POST)
    if form.is_valid():
        booking = form.save(commit=False)
        settings = SiteSettings.load()
        booking.status = Booking.Status.CONFIRMED if settings.booking_mode == SiteSettings.BookingMode.INSTANT_CONFIRM else Booking.Status.PENDING
        booking.save()
        send_new_booking_notification(booking)
        return JsonResponse({
            'success': True,
            'booking_id': booking.pk,
            'status': booking.status,
            'payment_method': booking.payment_method,
            'payment_method_label': booking.get_payment_method_display(),
            'payment_status': booking.payment_status,
            'payment_status_label': booking.get_payment_status_display(),
            'total': str(booking.total_price),
            'currency': settings.currency,
            'message': 'Booking request created successfully.',
        })
    return JsonResponse({'success': False, 'errors': form.errors}, status=400)
