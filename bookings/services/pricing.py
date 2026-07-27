from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from bookings.models import SpecialPrice
from core.models import SiteSettings


def daterange(start_date: date, end_date: date):
    current = start_date
    while current < end_date:
        yield current
        current += timedelta(days=1)


def calculate_booking_price(check_in: date, check_out: date, rooms_count: int) -> dict:
    if rooms_count <= 0:
        raise ValueError('يجب أن يكون عدد الغرف أكبر من صفر.')

    nights = (check_out - check_in).days
    if nights <= 0:
        raise ValueError('يجب أن يكون تاريخ الخروج بعد تاريخ الدخول.')

    settings = SiteSettings.load()
    default_price = settings.price_per_night
    currency = settings.currency

    active_special_prices = list(
        SpecialPrice.objects.filter(
            is_active=True,
            start_date__lt=check_out,
            end_date__gte=check_in,
        ).order_by('start_date', 'id')
    )

    breakdown: list[dict] = []
    nightly_subtotal = Decimal('0.00')

    for night in daterange(check_in, check_out):
        special_price = next(
            (
                item
                for item in active_special_prices
                if item.start_date <= night <= item.end_date
            ),
            None,
        )
        nightly_price = special_price.price_per_night if special_price else default_price
        nightly_subtotal += nightly_price
        row = {
            'date': night.isoformat(),
            'price': str(nightly_price),
            'source': 'special' if special_price else 'default',
        }
        if special_price:
            row['label'] = special_price.name
        breakdown.append(row)

    total = nightly_subtotal * Decimal(rooms_count)
    return {
        'currency': currency,
        'nights_count': nights,
        'rooms_count': rooms_count,
        'default_price_per_night': default_price,
        'price_per_night': default_price,
        'total': total,
        'breakdown': breakdown,
    }
