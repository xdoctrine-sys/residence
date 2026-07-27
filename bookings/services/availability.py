from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from django.db import models
from django.utils import timezone

from bookings.models import BlockedDate, Booking, SpecialPrice
from core.models import SiteSettings
from .pricing import daterange


@dataclass(frozen=True)
class DayAvailability:
    day: date
    total_rooms: int
    booked_confirmed: int
    booked_pending: int
    blocked: int

    @property
    def available_for_confirmed(self) -> int:
        return max(0, self.total_rooms - self.booked_confirmed - self.blocked)

    @property
    def available_with_pending(self) -> int:
        return max(0, self.total_rooms - self.booked_confirmed - self.booked_pending - self.blocked)


def get_day_availability(day: date, include_pending: bool) -> DayAvailability:
    settings = SiteSettings.load()
    confirmed = Booking.objects.filter(
        status=Booking.Status.CONFIRMED,
        check_in__lte=day,
        check_out__gt=day,
    )
    pending = Booking.objects.filter(
        status=Booking.Status.PENDING,
        check_in__lte=day,
        check_out__gt=day,
    )
    confirmed_count = int(confirmed.aggregate(total=models.Sum('rooms_count'))['total'] or 0)
    pending_count = int(pending.aggregate(total=models.Sum('rooms_count'))['total'] or 0) if include_pending else 0

    blocked_count = 0
    for blocked in BlockedDate.objects.filter(start_date__lte=day, end_date__gte=day):
        if blocked.rooms_count is None:
            blocked_count = settings.total_rooms
            break
        blocked_count += int(blocked.rooms_count)
    blocked_count = min(settings.total_rooms, blocked_count)

    return DayAvailability(
        day=day,
        total_rooms=int(settings.total_rooms),
        booked_confirmed=confirmed_count,
        booked_pending=pending_count,
        blocked=blocked_count,
    )


def build_availability_map(start: date, end: date, include_pending: bool) -> dict[date, DayAvailability]:
    settings = SiteSettings.load()
    total_rooms = int(settings.total_rooms)

    confirmed_by_day: dict[date, int] = {}
    pending_by_day: dict[date, int] = {}
    blocked_by_day: dict[date, int] = {}
    blocked_all_days: set[date] = set()

    statuses = [Booking.Status.CONFIRMED]
    if include_pending:
        statuses.append(Booking.Status.PENDING)

    for booking in Booking.objects.filter(
        status__in=statuses,
        check_in__lt=end,
        check_out__gt=start,
    ):
        seg_start = max(start, booking.check_in)
        seg_end = min(end, booking.check_out)
        target = confirmed_by_day if booking.status == Booking.Status.CONFIRMED else pending_by_day
        for day in daterange(seg_start, seg_end):
            target[day] = target.get(day, 0) + int(booking.rooms_count)

    for blocked in BlockedDate.objects.filter(start_date__lt=end, end_date__gte=start):
        seg_start = max(start, blocked.start_date)
        seg_end = min(end, blocked.end_date + timedelta(days=1))
        if blocked.rooms_count is None:
            for day in daterange(seg_start, seg_end):
                blocked_all_days.add(day)
            continue
        for day in daterange(seg_start, seg_end):
            blocked_by_day[day] = blocked_by_day.get(day, 0) + int(blocked.rooms_count)

    result: dict[date, DayAvailability] = {}
    for day in daterange(start, end):
        blocked_count = total_rooms if day in blocked_all_days else min(total_rooms, blocked_by_day.get(day, 0))
        result[day] = DayAvailability(
            day=day,
            total_rooms=total_rooms,
            booked_confirmed=confirmed_by_day.get(day, 0),
            booked_pending=pending_by_day.get(day, 0) if include_pending else 0,
            blocked=blocked_count,
        )
    return result


def validate_booking_request(check_in: date, check_out: date, guests_count: int, rooms_count: int) -> list[str]:
    errors: list[str] = []
    today = timezone.localdate()
    settings = SiteSettings.load()
    if not check_in:
        errors.append('تاريخ الدخول مطلوب.')
    if not check_out:
        errors.append('تاريخ الخروج مطلوب.')
    if check_in and check_in < today:
        errors.append('لا يمكن أن يكون تاريخ الدخول في الماضي.')
    if check_in and check_out and check_out <= check_in:
        errors.append('يجب أن يكون تاريخ الخروج بعد تاريخ الدخول.')
    if guests_count <= 0:
        errors.append('يجب أن يكون عدد النزلاء أكبر من صفر.')
    if rooms_count <= 0:
        errors.append('يجب أن يكون عدد الغرف أكبر من صفر.')
    if rooms_count > settings.total_rooms:
        errors.append('عدد الغرف المطلوبة يتجاوز إجمالي الغرف المتاحة.')
    if check_in and check_out and rooms_count > 0:
        include_pending = settings.pending_blocks_public
        availability_map = build_availability_map(check_in, check_out, include_pending=include_pending)
        for availability in availability_map.values():
            available = availability.available_with_pending if include_pending else availability.available_for_confirmed
            if available < rooms_count:
                errors.append('التواريخ المحددة لم تعد متاحة.')
                break
    return errors


def get_public_availability_events(requested_rooms_count: int) -> list[dict]:
    settings = SiteSettings.load()
    include_pending = settings.pending_blocks_public
    events: list[dict] = []
    start = timezone.localdate() - timedelta(days=10)
    end = timezone.localdate() + timedelta(days=150)
    availability_map = build_availability_map(start, end, include_pending=include_pending)
    for day, availability in availability_map.items():
        available = availability.available_with_pending if include_pending else availability.available_for_confirmed
        blocks = available < requested_rooms_count
        if not blocks:
            continue
        events.append({
            'title': 'ممتلئ',
            'start': day.isoformat(),
            'end': (day + timedelta(days=1)).isoformat(),
            'color': '#ef4444',
            'display': 'background',
            'extendedProps': {
                'blocks': True,
                'available': available,
                'total_rooms': availability.total_rooms,
            },
        })
    return events


def get_dashboard_calendar_events() -> list[dict]:
    events: list[dict] = []
    colors = {
        Booking.Status.CONFIRMED: '#ef4444',
        Booking.Status.PENDING: '#f59e0b',
        Booking.Status.CANCELLED: '#6b7280',
        Booking.Status.COMPLETED: '#10b981',
    }

    for booking in Booking.objects.all().order_by('-created_at')[:500]:
        events.append({
            'title': f'{booking.full_name} · {booking.rooms_count} غرف',
            'start': booking.check_in.isoformat(),
            'end': booking.check_out.isoformat(),
            'color': colors[booking.status],
            'url': f'/dashboard/bookings/{booking.pk}/',
            'extendedProps': {'status': booking.status},
        })

    for blocked in BlockedDate.objects.all():
        events.append({
            'title': blocked.reason or 'محجوب',
            'start': blocked.start_date.isoformat(),
            'end': (blocked.end_date + timedelta(days=1)).isoformat(),
            'color': '#64748b',
            'display': 'background',
            'extendedProps': {'status': 'blocked', 'blocks': True},
        })

    for special_price in SpecialPrice.objects.filter(is_active=True):
        events.append({
            'title': f'سعر خاص · {special_price.price_per_night}',
            'start': special_price.start_date.isoformat(),
            'end': (special_price.end_date + timedelta(days=1)).isoformat(),
            'color': '#0ea5e9',
            'display': 'background',
            'extendedProps': {
                'status': 'special_price',
                'specialPriceId': special_price.pk,
                'label': special_price.name,
            },
        })

    start = timezone.localdate() - timedelta(days=10)
    end = timezone.localdate() + timedelta(days=150)
    availability_map = build_availability_map(start, end, include_pending=False)
    for day, availability in availability_map.items():
        if availability.available_for_confirmed <= 0:
            events.append({
                'title': 'ممتلئ',
                'start': day.isoformat(),
                'end': (day + timedelta(days=1)).isoformat(),
                'color': '#ef4444',
                'display': 'background',
                'extendedProps': {'status': 'full', 'blocks': True},
            })

    return events
