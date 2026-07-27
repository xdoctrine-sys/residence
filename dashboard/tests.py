from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from decimal import Decimal

from bookings.models import Booking, SpecialPrice
from dashboard.models import CashMovement, ExpenseCategory, ExpenseRecord, TreasuryAccount


class DashboardAccessTests(TestCase):
    def setUp(self):
        self.user_model = get_user_model()
        self.staff_user = self.user_model.objects.create_user(
            username='staffuser',
            password='testpass123',
            is_staff=True,
        )
        self.normal_user = self.user_model.objects.create_user(
            username='normaluser',
            password='testpass123',
        )

    def test_dashboard_requires_login(self):
        protected_urls = [
            '/dashboard/',
            '/dashboard/bookings/',
            '/dashboard/calendar/',
            '/dashboard/prices/',
            '/dashboard/slides/',
            '/dashboard/slides/add/',
            '/dashboard/settings/',
            '/dashboard/settings/notifications/',
            '/dashboard/api/calendar/',
            '/dashboard/api/prices/create/',
            '/dashboard/api/notifications/pending-bookings/',
        ]

        for url in protected_urls:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 302)
                self.assertIn('/dashboard/login/', response.url)

    def test_dashboard_logout_requires_login(self):
        response = self.client.get('/dashboard/logout/')
        self.assertEqual(response.status_code, 302)
        self.assertIn('/dashboard/login/', response.url)

    def test_dashboard_forbidden_for_non_staff(self):
        self.client.login(username='normaluser', password='testpass123')

        response = self.client.get('/dashboard/')
        self.assertEqual(response.status_code, 403)

    def test_dashboard_api_forbidden_for_non_staff(self):
        self.client.login(username='normaluser', password='testpass123')

        response = self.client.get('/dashboard/api/notifications/pending-bookings/')
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json(), {'detail': 'Forbidden'})

    def test_dashboard_api_allowed_for_staff(self):
        self.client.login(username='staffuser', password='testpass123')

        response = self.client.get('/dashboard/api/notifications/pending-bookings/')
        self.assertEqual(response.status_code, 200)


class DashboardSpecialPriceTests(TestCase):
    def setUp(self):
        self.user_model = get_user_model()
        self.staff_user = self.user_model.objects.create_user(
            username='owner',
            password='testpass123',
            is_staff=True,
        )
        self.normal_user = self.user_model.objects.create_user(
            username='guest',
            password='testpass123',
        )

    def test_prices_page_requires_dashboard_access(self):
        response = self.client.get(reverse('dashboard:prices'))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/dashboard/login/', response.url)

    def test_prices_api_forbidden_for_non_staff(self):
        self.client.login(username='guest', password='testpass123')
        response = self.client.post(reverse('dashboard:api_price_create'), {
            'name': 'Summer season',
            'start_date': '2026-07-01',
            'end_date': '2026-07-05',
            'price_per_night': '2000.00',
            'is_active': 'on',
        })
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json(), {'detail': 'Forbidden'})

    def test_staff_can_create_edit_disable_and_delete_special_price(self):
        self.client.login(username='owner', password='testpass123')

        create_response = self.client.post(reverse('dashboard:prices'), {
            'name': 'Summer season',
            'start_date': '2026-07-01',
            'end_date': '2026-07-05',
            'price_per_night': '2000.00',
            'notes': 'Peak demand',
            'is_active': 'on',
        })
        self.assertEqual(create_response.status_code, 302)

        price = SpecialPrice.objects.get(name='Summer season')
        self.assertEqual(str(price.price_per_night), '2000.00')

        edit_response = self.client.post(reverse('dashboard:price_edit', args=[price.pk]), {
            'name': 'Summer season updated',
            'start_date': '2026-07-01',
            'end_date': '2026-07-05',
            'price_per_night': '2200.00',
            'notes': 'Peak demand updated',
            'is_active': 'on',
        })
        self.assertEqual(edit_response.status_code, 302)

        price.refresh_from_db()
        self.assertEqual(price.name, 'Summer season updated')
        self.assertEqual(str(price.price_per_night), '2200.00')

        toggle_response = self.client.post(reverse('dashboard:price_toggle', args=[price.pk]))
        self.assertEqual(toggle_response.status_code, 302)
        price.refresh_from_db()
        self.assertFalse(price.is_active)

        delete_response = self.client.post(reverse('dashboard:price_delete', args=[price.pk]))
        self.assertEqual(delete_response.status_code, 302)
        self.assertFalse(SpecialPrice.objects.filter(pk=price.pk).exists())

    def test_calendar_api_can_create_special_price(self):
        self.client.login(username='owner', password='testpass123')

        response = self.client.post(reverse('dashboard:api_price_create'), {
            'name': 'Calendar special',
            'start_date': '2026-08-10',
            'end_date': '2026-08-12',
            'price_per_night': '1800.00',
            'notes': 'Created from calendar',
            'is_active': 'on',
        })

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertTrue(payload['success'])
        self.assertTrue(SpecialPrice.objects.filter(name='Calendar special').exists())

    def test_active_special_prices_cannot_overlap(self):
        self.client.login(username='owner', password='testpass123')
        SpecialPrice.objects.create(
            name='Summer season',
            start_date='2026-07-01',
            end_date='2026-07-05',
            price_per_night='2000.00',
            is_active=True,
        )

        response = self.client.post(reverse('dashboard:api_price_create'), {
            'name': 'Overlap season',
            'start_date': '2026-07-03',
            'end_date': '2026-07-06',
            'price_per_night': '2200.00',
            'notes': '',
            'is_active': 'on',
        })

        self.assertEqual(response.status_code, 400)
        self.assertIn('لا يمكن أن تتداخل الأسعار الخاصة المفعلة مع أسعار خاصة مفعلة أخرى.', str(response.json()['errors']))
        self.assertEqual(SpecialPrice.objects.count(), 1)


class DashboardBookingFilterTests(TestCase):
    def setUp(self):
        self.user_model = get_user_model()
        self.staff_user = self.user_model.objects.create_user(
            username='bookingadmin',
            password='testpass123',
            is_staff=True,
        )
        self.client.login(username='bookingadmin', password='testpass123')

        self.matching_booking = Booking.objects.create(
            full_name='Alice Example',
            phone='+212611223344',
            email='alice@example.com',
            rooms_count=1,
            guests_count=2,
            check_in='2026-08-10',
            check_out='2026-08-14',
            nights_count=4,
            price_per_night_snapshot='1200.00',
            total_price='4800.00',
            status=Booking.Status.CONFIRMED,
        )
        self.other_booking = Booking.objects.create(
            full_name='Bob Example',
            phone='+33123456789',
            email='bob@example.com',
            rooms_count=1,
            guests_count=2,
            check_in='2026-08-20',
            check_out='2026-08-22',
            nights_count=2,
            price_per_night_snapshot='1300.00',
            total_price='2600.00',
            status=Booking.Status.PENDING,
        )

    def test_bookings_list_filters_by_mobile_number(self):
        response = self.client.get(reverse('dashboard:bookings_list'), {'mobile': '2233'})

        self.assertEqual(response.status_code, 200)
        bookings = list(response.context['bookings'])
        self.assertEqual(bookings, [self.matching_booking])

    def test_bookings_list_filters_by_specific_stay_date(self):
        response = self.client.get(reverse('dashboard:bookings_list'), {'specific_date': '2026-08-12'})

        self.assertEqual(response.status_code, 200)
        bookings = list(response.context['bookings'])
        self.assertEqual(bookings, [self.matching_booking])

    def test_bookings_list_combines_filters(self):
        response = self.client.get(reverse('dashboard:bookings_list'), {
            'status': Booking.Status.CONFIRMED,
            'mobile': '+2126',
            'specific_date': '2026-08-11',
        })

        self.assertEqual(response.status_code, 200)
        bookings = list(response.context['bookings'])
        self.assertEqual(bookings, [self.matching_booking])


class DashboardFinanceTests(TestCase):
    def setUp(self):
        self.user_model = get_user_model()
        self.staff_user = self.user_model.objects.create_user(
            username='financeadmin',
            password='testpass123',
            is_staff=True,
        )
        self.client.login(username='financeadmin', password='testpass123')

    def test_finance_overview_bootstraps_defaults(self):
        response = self.client.get(reverse('dashboard:finance'))

        self.assertEqual(response.status_code, 200)
        self.assertTrue(ExpenseCategory.objects.filter(name='التدبير المنزلي').exists())
        self.assertTrue(TreasuryAccount.objects.filter(name='الصندوق الرئيسي').exists())

    def test_staff_can_create_expense_with_receipt(self):
        self.client.get(reverse('dashboard:finance'))
        category = ExpenseCategory.objects.get(name='التدبير المنزلي')
        account = TreasuryAccount.objects.get(name='الصندوق الرئيسي')

        response = self.client.post(
            reverse('dashboard:finance_expenses'),
            {
                'title': 'Laundry service',
                'category': category.pk,
                'vendor_name': 'Clean Co',
                'amount': '320.00',
                'spent_on': '2026-07-10',
                'status': ExpenseRecord.Status.PAID,
                'payment_method': ExpenseRecord.PaymentMethod.CASH,
                'paid_from_account': account.pk,
                'reference_code': 'INV-320',
                'notes': 'Weekly linen cleaning',
                'receipt': SimpleUploadedFile('invoice.pdf', b'%PDF-1.4 test file', content_type='application/pdf'),
            },
        )

        self.assertEqual(response.status_code, 302)
        expense = ExpenseRecord.objects.get(title='Laundry service')
        self.assertEqual(expense.vendor_name, 'Clean Co')
        self.assertTrue(bool(expense.receipt))

    def test_staff_can_create_treasury_movement_and_balance_is_computed(self):
        self.client.get(reverse('dashboard:finance'))
        account = TreasuryAccount.objects.get(name='الصندوق الرئيسي')

        response = self.client.post(reverse('dashboard:finance_treasury'), {
            'title': 'Booking cash payment',
            'account': account.pk,
            'direction': CashMovement.Direction.INFLOW,
            'origin': CashMovement.Origin.BOOKING,
            'amount': '1500.00',
            'occurred_on': '2026-07-11',
            'payment_method': CashMovement.PaymentMethod.CASH,
            'counterparty': 'Walk-in guest',
            'reference_code': 'CASH-001',
            'notes': 'Front desk payment',
        })

        self.assertEqual(response.status_code, 302)
        account.refresh_from_db()
        self.assertEqual(account.current_balance, Decimal('1500.00'))

    def test_expense_filter_by_receipt(self):
        self.client.get(reverse('dashboard:finance'))
        category = ExpenseCategory.objects.get(name='التدبير المنزلي')
        expense_with_file = ExpenseRecord.objects.create(
            title='Amenities refill',
            category=category,
            amount='150.00',
            spent_on='2026-07-12',
            status=ExpenseRecord.Status.PAID,
            payment_method=ExpenseRecord.PaymentMethod.CASH,
            receipt=SimpleUploadedFile('proof.pdf', b'%PDF file', content_type='application/pdf'),
        )
        ExpenseRecord.objects.create(
            title='Light bulbs',
            category=category,
            amount='80.00',
            spent_on='2026-07-13',
            status=ExpenseRecord.Status.DUE,
            payment_method=ExpenseRecord.PaymentMethod.CASH,
        )

        response = self.client.get(reverse('dashboard:finance_expenses'), {'has_receipt': 'yes'})

        self.assertEqual(response.status_code, 200)
        expenses = list(response.context['expenses'])
        self.assertEqual(expenses, [expense_with_file])
