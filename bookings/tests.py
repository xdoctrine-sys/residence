from datetime import date, timedelta
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from bookings.forms import BookingRequestForm
from bookings.models import Booking, SpecialPrice
from bookings.services import calculate_booking_price
from core.models import SiteSettings


class BookingPricingTests(TestCase):
    def setUp(self):
        self.settings = SiteSettings.load()
        self.settings.price_per_night = Decimal('1500.00')
        self.settings.currency = 'OMR'
        self.settings.total_rooms = 20
        self.settings.pending_blocks_public = False
        self.settings.booking_mode = SiteSettings.BookingMode.REQUEST_ONLY
        self.settings.save()

    def test_calculate_booking_price_with_special_price_only(self):
        SpecialPrice.objects.create(
            name='Summer season',
            start_date=date(2026, 7, 1),
            end_date=date(2026, 7, 5),
            price_per_night=Decimal('2000.00'),
        )

        pricing = calculate_booking_price(date(2026, 7, 1), date(2026, 7, 4), 2)

        self.assertEqual(pricing['nights_count'], 3)
        self.assertEqual(pricing['rooms_count'], 2)
        self.assertEqual(pricing['default_price_per_night'], Decimal('1500.00'))
        self.assertEqual(pricing['total'], Decimal('12000.00'))
        self.assertEqual([item['source'] for item in pricing['breakdown']], ['special', 'special', 'special'])

    def test_calculate_booking_price_with_mixed_default_and_special_nights(self):
        SpecialPrice.objects.create(
            name='Summer season',
            start_date=date(2026, 7, 2),
            end_date=date(2026, 7, 2),
            price_per_night=Decimal('2000.00'),
        )

        pricing = calculate_booking_price(date(2026, 7, 1), date(2026, 7, 4), 2)

        self.assertEqual(pricing['total'], Decimal('10000.00'))
        self.assertEqual(
            pricing['breakdown'],
            [
                {'date': '2026-07-01', 'price': '1500.00', 'source': 'default'},
                {'date': '2026-07-02', 'price': '2000.00', 'source': 'special', 'label': 'Summer season'},
                {'date': '2026-07-03', 'price': '1500.00', 'source': 'default'},
            ],
        )

    def test_api_price_returns_expected_payload(self):
        SpecialPrice.objects.create(
            name='Summer season',
            start_date=date(2026, 7, 1),
            end_date=date(2026, 7, 5),
            price_per_night=Decimal('2000.00'),
        )

        response = self.client.get(reverse('bookings:api_price'), {
            'check_in': '2026-07-01',
            'check_out': '2026-07-04',
            'rooms_count': 2,
        })

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertTrue(payload['ok'])
        self.assertEqual(payload['total'], '12000.00')
        self.assertEqual(payload['currency'], 'OMR')
        self.assertEqual(len(payload['breakdown']), 3)
        self.assertEqual(payload['pricing']['total'], '12000.00')

    def test_booking_form_saves_price_breakdown_snapshot_with_cash_payment(self):
        today = timezone.localdate()
        SpecialPrice.objects.create(
            name='Festival week',
            start_date=today + timedelta(days=10),
            end_date=today + timedelta(days=10),
            price_per_night=Decimal('2000.00'),
        )
        form = BookingRequestForm(data={
            'check_in': today + timedelta(days=10),
            'check_out': today + timedelta(days=12),
            'rooms_count': 2,
            'guests_count': 3,
            'full_name': 'Test Guest',
            'phone': '+212600000000',
            'payment_method': Booking.PaymentMethod.CASH,
            'customer_message': 'Please confirm soon.',
        })

        self.assertTrue(form.is_valid(), form.errors)
        booking = form.save()

        self.assertEqual(booking.price_per_night_snapshot, Decimal('1500.00'))
        self.assertEqual(booking.total_price, Decimal('7000.00'))
        self.assertEqual(len(booking.price_breakdown_snapshot), 2)
        self.assertEqual(booking.price_breakdown_snapshot[0]['source'], 'special')
        self.assertEqual(booking.price_breakdown_snapshot[1]['source'], 'default')
        self.assertEqual(booking.payment_method, Booking.PaymentMethod.CASH)
        self.assertEqual(booking.payment_status, Booking.PaymentStatus.UNPAID)
        self.assertEqual(booking.email, '')

    def test_api_booking_create_persists_cash_payment_fields(self):
        today = timezone.localdate()
        response = self.client.post(reverse('bookings:api_create'), {
            'check_in': today + timedelta(days=15),
            'check_out': today + timedelta(days=16),
            'rooms_count': 2,
            'guests_count': 2,
            'full_name': 'API Guest',
            'phone': '+212611111111',
            'payment_method': Booking.PaymentMethod.CASH,
            'customer_message': 'Need a quiet room.',
        })

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertTrue(payload['success'])
        booking = Booking.objects.get(pk=payload['booking_id'])
        self.assertEqual(booking.status, Booking.Status.PENDING)
        self.assertEqual(booking.total_price, Decimal('3000.00'))
        self.assertEqual(len(booking.price_breakdown_snapshot), 1)
        self.assertEqual(booking.email, '')
        self.assertEqual(booking.payment_method, Booking.PaymentMethod.CASH)
        self.assertEqual(booking.payment_status, Booking.PaymentStatus.UNPAID)
        self.assertEqual(payload['payment_method'], Booking.PaymentMethod.CASH)
        self.assertEqual(payload['payment_status'], Booking.PaymentStatus.UNPAID)

    def test_api_booking_create_sets_online_payment_pending_status(self):
        today = timezone.localdate()
        response = self.client.post(reverse('bookings:api_create'), {
            'check_in': today + timedelta(days=18),
            'check_out': today + timedelta(days=19),
            'rooms_count': 1,
            'guests_count': 1,
            'full_name': 'Online Guest',
            'phone': '+212622222999',
            'payment_method': Booking.PaymentMethod.ONLINE,
            'customer_message': '',
        })

        self.assertEqual(response.status_code, 200)
        booking = Booking.objects.get(full_name='Online Guest')
        self.assertEqual(booking.payment_method, Booking.PaymentMethod.ONLINE)
        self.assertEqual(booking.payment_status, Booking.PaymentStatus.PENDING)

    def test_public_availability_depends_on_requested_rooms_count(self):
        target_day = timezone.localdate() + timedelta(days=20)
        Booking.objects.create(
            full_name='Booked Guest',
            phone='+212622222222',
            email='',
            rooms_count=18,
            guests_count=18,
            check_in=target_day,
            check_out=target_day + timedelta(days=1),
            nights_count=1,
            price_per_night_snapshot=Decimal('1500.00'),
            price_breakdown_snapshot=[],
            total_price=Decimal('27000.00'),
            status=Booking.Status.CONFIRMED,
        )

        response_for_two = self.client.get(reverse('bookings:api_availability'), {'rooms_count': 2})
        response_for_three = self.client.get(reverse('bookings:api_availability'), {'rooms_count': 3})

        events_for_two = response_for_two.json()['events']
        events_for_three = response_for_three.json()['events']

        self.assertFalse(any(event['start'] == target_day.isoformat() for event in events_for_two))
        self.assertTrue(any(event['start'] == target_day.isoformat() for event in events_for_three))

    def test_api_booking_create_rejects_fully_booked_dates(self):
        target_day = timezone.localdate() + timedelta(days=25)
        Booking.objects.create(
            full_name='Fully Booked Guest',
            phone='+212633333333',
            email='',
            rooms_count=20,
            guests_count=20,
            check_in=target_day,
            check_out=target_day + timedelta(days=1),
            nights_count=1,
            price_per_night_snapshot=Decimal('1500.00'),
            price_breakdown_snapshot=[],
            total_price=Decimal('30000.00'),
            payment_method=Booking.PaymentMethod.CASH,
            payment_status=Booking.PaymentStatus.UNPAID,
            status=Booking.Status.CONFIRMED,
        )

        response = self.client.post(reverse('bookings:api_create'), {
            'check_in': target_day,
            'check_out': target_day + timedelta(days=1),
            'rooms_count': 1,
            'guests_count': 1,
            'full_name': 'Late Guest',
            'phone': '+212644444444',
            'payment_method': Booking.PaymentMethod.CASH,
            'customer_message': '',
        })

        self.assertEqual(response.status_code, 400)
        payload = response.json()
        self.assertFalse(payload['success'])
        joined_errors = ' '.join(
            item.get('message', item) if isinstance(item, dict) else str(item)
            for errors in payload['errors'].values()
            for item in errors
        )
        self.assertIn('Selected dates are no longer available.', joined_errors)
