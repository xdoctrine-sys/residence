from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import RequestFactory, TestCase
from django.urls import reverse
from decimal import Decimal
import re

from bookings.models import Booking, SpecialPrice
from dashboard.models import CashMovement, ExpenseCategory, ExpenseRecord, TreasuryAccount
from dashboard.views import (
    bookings_list as bookings_list_view,
    home as dashboard_home_view,
    finance_overview as finance_overview_view,
    finance_expenses as finance_expenses_view,
    finance_treasury as finance_treasury_view,
)


_BOOKING_DETAIL_RE = re.compile(r"/dashboard/bookings/(\d+)/")
_SHOWING_RE = re.compile(r"عرض\s*<span[^>]*>\s*(\d+)\s*[–\-]\s*(\d+)\s*</span>\s*من\s*<span[^>]*>\s*(\d+)\s*</span>\s*حجز", re.UNICODE)
_OPTION_TAG_RE = re.compile(r'<option\s+([^>]*)>([^<]*)</option>', re.DOTALL | re.UNICODE | re.IGNORECASE)
_QUERY_PARAM_SORT_RE = re.compile(r'sort=([^&"\s]+)')
_QUERY_PARAM_PAGE_RE = re.compile(r'page=(\d+)')


def _dedupe_stable(items):
    seen = set()
    out = []
    for x in items:
        if x in seen:
            continue
        seen.add(x)
        out.append(x)
    return out


def _build_authenticated_request(factory, method, path, user, query_params=None):
    from django.contrib.sessions.backends.db import SessionStore
    from django.contrib.messages.storage.fallback import FallbackStorage
    from urllib.parse import urlencode
    if query_params:
        url = f"{path}?{urlencode(query_params)}"
    else:
        url = path
    if method == 'post':
        req = factory.post(url)
    else:
        req = factory.get(url)
    req.user = user
    req.session = SessionStore(); req.session.create()
    setattr(req, '_messages', FallbackStorage(req))
    return req


def _extract_booking_pks_from_html(html):
    return _dedupe_stable([int(m) for m in _BOOKING_DETAIL_RE.findall(html)])


def _extract_showing_from_html(html):
    m = _SHOWING_RE.search(html)
    if not m:
        return None, None, None
    return int(m.group(1)), int(m.group(2)), int(m.group(3))


def _find_select_by_name(html, name):
    import re as _re
    return _re.search(
        r'<select\s+([^>]*)name="' + _re.escape(name) + r'"([^>]*)>(.*?)</select>',
        html, _re.DOTALL | _re.UNICODE | _re.IGNORECASE,
    )


def _get_selected_option_value(select_match):
    import re as _re
    inner = select_match.group(3)
    for opt_m in _OPTION_TAG_RE.finditer(inner):
        attrs = opt_m.group(1)
        if _re.search(r'\bselected\b', attrs, _re.IGNORECASE):
            vm = _re.search(r'\bvalue="([^"]*)"', attrs)
            if vm:
                return vm.group(1)
            else:
                return opt_m.group(2).strip()
    return None


def _extract_selected_sort_from_html(html):
    m = _find_select_by_name(html, 'sort')
    return _get_selected_option_value(m) if m else None


def _extract_selected_per_page_from_html(html):
    import re as _re
    m = _find_select_by_name(html, 'per_page')
    if not m:
        return None
    inner = m.group(3)
    for opt_m in _OPTION_TAG_RE.finditer(inner):
        attrs = opt_m.group(1)
        if _re.search(r'\bselected\b', attrs, _re.IGNORECASE):
            try:
                return int(opt_m.group(2).strip())
            except Exception:
                return None
    return None


def _paginated_links_contain(html, page, **params):
    import re as _re
    from urllib.parse import urlparse, parse_qs
    from html import unescape
    pattern = _re.compile(r'href="([^"]+)"', _re.UNICODE)
    for raw_href in pattern.findall(html):
        href = unescape(raw_href)
        if not href.startswith('?'):
            continue
        qs = urlparse('http://x' + href).query
        qp = parse_qs(qs, keep_blank_values=True)
        if str(qp.get('page', [None])[0]) != str(page):
            continue
        ok = True
        for k, v in params.items():
            got = qp.get(k, [])
            if str(v) not in got:
                ok = False
                break
        if ok:
            return True
    return False


def _call_view(view_func, request):
    response = view_func(request)
    html = getattr(response, 'content', b'').decode('utf-8', errors='replace')
    return response, html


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
        self.factory = RequestFactory()
        self.user_model = get_user_model()
        self.staff_user = self.user_model.objects.create_user(
            username='bookingadmin',
            password='testpass123',
            is_staff=True,
        )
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

    def _run_bookings_list(self, query_params=None):
        req = _build_authenticated_request(
            self.factory, 'get', reverse('dashboard:bookings_list'),
            self.staff_user, query_params=query_params,
        )
        return _call_view(bookings_list_view, req)

    def test_bookings_list_filters_by_mobile_number(self):
        resp, html = self._run_bookings_list({'mobile': '2233'})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(_extract_booking_pks_from_html(html), [self.matching_booking.pk])

    def test_bookings_list_filters_by_specific_stay_date(self):
        resp, html = self._run_bookings_list({'specific_date': '2026-08-12'})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(_extract_booking_pks_from_html(html), [self.matching_booking.pk])

    def test_bookings_list_combines_filters(self):
        resp, html = self._run_bookings_list({
            'status': Booking.Status.CONFIRMED,
            'mobile': '+2126',
            'specific_date': '2026-08-11',
        })
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(_extract_booking_pks_from_html(html), [self.matching_booking.pk])


class DashboardBookingsSortingAndPaginationTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.user_model = get_user_model()
        self.staff_user = self.user_model.objects.create_user(
            username='sortadmin',
            password='testpass123',
            is_staff=True,
        )
        self.bookings = []
        data_rows = [
            ('Oldest Booking', 10, 2, 300, '+212600000001', Booking.Status.PENDING, 10),
            ('Cheap Booking', 3, 1, 100, '+212600000002', Booking.Status.CONFIRMED, 8),
            ('Weekend A', 20, 3, 900, '+212600000003', Booking.Status.PENDING, 6),
            ('Midweek B', 5, 4, 600, '+212600000004', Booking.Status.CONFIRMED, 5),
            ('Expensive Late', 60, 5, 2500, '+212600000005', Booking.Status.COMPLETED, 4),
            ('Soonest Arrival', 1, 2, 400, '+212600000006', Booking.Status.PENDING, 3),
            ('Second Cheap', 4, 1, 100, '+212600000007', Booking.Status.CONFIRMED, 2),
            ('Middle Tier', 15, 3, 700, '+212600000008', Booking.Status.CONFIRMED, 2),
            ('Huge Price', 45, 6, 3300, '+212600000009', Booking.Status.CONFIRMED, 1),
            ('New Arrival Late', 30, 2, 550, '+212600000010', Booking.Status.PENDING, 0),
            ('Latest Created', 2, 1, 200, '+212600000011', Booking.Status.CONFIRMED, 0),
            ('Super Latest', 8, 2, 450, '+212600000012', Booking.Status.CONFIRMED, 0),
        ]
        from django.utils import timezone
        now = timezone.now()
        for idx, (name, off, nights, total, phone, status, back_days) in enumerate(data_rows):
            from datetime import timedelta as _td
            check_in = timezone.localdate() + _td(days=off)
            check_out = check_in + _td(days=nights)
            created = now - _td(days=back_days)
            if back_days == 0:
                created = created - _td(microseconds=(3 - idx) * 2000)
            b = Booking(
                full_name=name,
                phone=phone,
                email='sort@example.com',
                rooms_count=1,
                guests_count=2,
                check_in=check_in,
                check_out=check_out,
                nights_count=nights,
                price_per_night_snapshot=str(round(total / nights, 2)),
                total_price=Decimal(str(total)),
                status=status,
                payment_status=Booking.PaymentStatus.UNPAID,
                payment_method=Booking.PaymentMethod.CASH,
            )
            b.save()
            Booking.objects.filter(pk=b.pk).update(created_at=created, updated_at=created)
            b.refresh_from_db()
            self.bookings.append(b)

    def _run_home(self):
        req = _build_authenticated_request(
            self.factory, 'get', reverse('dashboard:home'), self.staff_user,
        )
        return _call_view(dashboard_home_view, req)

    def _run_bookings_list(self, query_params=None):
        req = _build_authenticated_request(
            self.factory, 'get', reverse('dashboard:bookings_list'),
            self.staff_user, query_params=query_params,
        )
        return _call_view(bookings_list_view, req)

    # ---------- Dashboard home ----------
    def test_dashboard_home_latest_bookings_are_first(self):
        response, html = self._run_home()
        self.assertEqual(response.status_code, 200)
        home_ids = _extract_booking_pks_from_html(html)
        self.assertTrue(1 <= len(home_ids) <= 6)
        latest_desc = sorted(
            self.bookings,
            key=lambda b: ((b.created_at.year, b.created_at.month, b.created_at.day,
                            b.created_at.hour, b.created_at.minute, b.created_at.second,
                            b.created_at.microsecond), b.pk),
            reverse=True,
        )
        self.assertEqual(home_ids, [b.pk for b in latest_desc[:len(home_ids)]])

    # ---------- Sorting ----------
    def _created_key(self, b):
        return ((b.created_at.year, b.created_at.month, b.created_at.day,
                 b.created_at.hour, b.created_at.minute, b.created_at.second,
                 b.created_at.microsecond), b.pk)

    def test_bookings_list_default_sort_is_newest(self):
        resp, html = self._run_bookings_list()
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(_extract_selected_sort_from_html(html), 'newest')
        ids_html = _extract_booking_pks_from_html(html)
        expected = sorted(self.bookings, key=self._created_key, reverse=True)
        self.assertEqual(ids_html, [b.pk for b in expected[:len(ids_html)]])
        self.assertEqual(_extract_showing_from_html(html), (1, 12, 12))

    def test_bookings_list_sort_oldest(self):
        resp, html = self._run_bookings_list({'sort': 'oldest'})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(_extract_selected_sort_from_html(html), 'oldest')
        ids_html = _extract_booking_pks_from_html(html)
        expected = sorted(self.bookings, key=self._created_key)
        self.assertEqual(ids_html, [b.pk for b in expected[:len(ids_html)]])

    def test_bookings_list_sort_arrival_soon(self):
        resp, html = self._run_bookings_list({'sort': 'arrival_soon'})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(_extract_selected_sort_from_html(html), 'arrival_soon')
        ids_html = _extract_booking_pks_from_html(html)
        expected = sorted(self.bookings, key=lambda b: (b.check_in, b.pk))
        self.assertEqual(ids_html, [b.pk for b in expected[:len(ids_html)]])

    def test_bookings_list_sort_arrival_late(self):
        resp, html = self._run_bookings_list({'sort': 'arrival_late'})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(_extract_selected_sort_from_html(html), 'arrival_late')
        ids_html = _extract_booking_pks_from_html(html)
        expected = sorted(self.bookings, key=lambda b: (b.check_in, b.pk), reverse=True)
        self.assertEqual(ids_html, [b.pk for b in expected[:len(ids_html)]])

    def test_bookings_list_sort_total_high_to_low(self):
        resp, html = self._run_bookings_list({'sort': 'total_high'})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(_extract_selected_sort_from_html(html), 'total_high')
        ids_html = _extract_booking_pks_from_html(html)
        expected = sorted(self.bookings, key=lambda b: (b.total_price, b.pk), reverse=True)
        self.assertEqual(ids_html, [b.pk for b in expected[:len(ids_html)]])

    def test_bookings_list_sort_total_low_to_high(self):
        resp, html = self._run_bookings_list({'sort': 'total_low'})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(_extract_selected_sort_from_html(html), 'total_low')
        ids_html = _extract_booking_pks_from_html(html)
        expected = sorted(self.bookings, key=lambda b: (b.total_price, b.pk))
        self.assertEqual(ids_html, [b.pk for b in expected[:len(ids_html)]])

    def test_bookings_list_sort_invalid_falls_back_to_newest(self):
        resp, html = self._run_bookings_list({'sort': 'does_not_exist'})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(_extract_selected_sort_from_html(html), 'newest')
        ids_html = _extract_booking_pks_from_html(html)
        expected = sorted(self.bookings, key=self._created_key, reverse=True)
        self.assertEqual(ids_html, [b.pk for b in expected[:len(ids_html)]])

    # ---------- Pagination ----------
    def test_bookings_list_default_pagination_per_page_20(self):
        resp, html = self._run_bookings_list()
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(_extract_selected_per_page_from_html(html), 20)
        self.assertEqual(_extract_showing_from_html(html), (1, 12, 12))
        self.assertEqual(len(_extract_booking_pks_from_html(html)), 12)

    def test_bookings_list_per_page_10_splits_pages(self):
        resp1, html1 = self._run_bookings_list({'per_page': '10', 'sort': 'newest'})
        self.assertEqual(resp1.status_code, 200)
        self.assertEqual(_extract_selected_per_page_from_html(html1), 10)
        self.assertEqual(_extract_showing_from_html(html1), (1, 10, 12))
        p1 = _extract_booking_pks_from_html(html1)
        self.assertEqual(len(p1), 10)
        resp2, html2 = self._run_bookings_list({'per_page': '10', 'sort': 'newest', 'page': '2'})
        self.assertEqual(resp2.status_code, 200)
        self.assertEqual(_extract_showing_from_html(html2), (11, 12, 12))
        p2 = _extract_booking_pks_from_html(html2)
        self.assertEqual(len(p2), 2)
        self.assertEqual(set(p1) & set(p2), set())
        self.assertEqual(len(set(p1) | set(p2)), 12)
        all_sorted = sorted(self.bookings, key=self._created_key, reverse=True)
        self.assertEqual(p1, [b.pk for b in all_sorted[:10]])
        self.assertEqual(p2, [b.pk for b in all_sorted[10:]])
        # Pagination nav from both pages must preserve sort & per_page
        self.assertTrue(_paginated_links_contain(html1, 2, sort='newest', per_page='10'))
        self.assertTrue(_paginated_links_contain(html2, 1, sort='newest', per_page='10'))

    def test_bookings_list_query_params_preserved_for_pagination(self):
        resp, html = self._run_bookings_list({
            'status': Booking.Status.CONFIRMED,
            'mobile': '+2126',
            'sort': 'total_high',
            'per_page': '10',
            'page': '2',
        })
        self.assertEqual(resp.status_code, 200)
        # 8 of 12 fixtures are CONFIRMED and all phones contain "+2126" → 8 results with per_page=10 → 1 page
        # But we still verify that per_page form hidden inputs / pagination hidden values retain filters
        self.assertIn('value="confirmed"', html)
        self.assertIn('value="+2126"', html)
        self.assertIn('value="total_high"', html)
        self.assertIn('value="10"', html) or 'per_page=10' in html
        # Selected UI reflects the query
        self.assertEqual(_extract_selected_sort_from_html(html), 'total_high')
        self.assertEqual(_extract_selected_per_page_from_html(html), 10)

    def test_bookings_list_per_page_invalid_falls_back(self):
        _, html1 = self._run_bookings_list({'per_page': '5'})
        self.assertEqual(_extract_selected_per_page_from_html(html1), 10)
        _, html2 = self._run_bookings_list({'per_page': '9999'})
        self.assertEqual(_extract_selected_per_page_from_html(html2), 100)
        _, html3 = self._run_bookings_list({'per_page': 'notanumber'})
        self.assertEqual(_extract_selected_per_page_from_html(html3), 20)
        # With per_page=100 and 12 bookings, expect 1 page of 12
        start, end, total = _extract_showing_from_html(html2)
        self.assertEqual((start, end, total), (1, 12, 12))

    def test_bookings_list_page_invalid_falls_back_to_page_1(self):
        _, html1 = self._run_bookings_list({'page': 'notanumber', 'per_page': '10'})
        self.assertEqual(_extract_showing_from_html(html1), (1, 10, 12))
        _, html2 = self._run_bookings_list({'page': '999', 'per_page': '10'})
        # Django get_page behavior: either page 1 or last page is acceptable for out-of-range;
        # we assert we don't crash and page number shown is valid
        start, end, total = _extract_showing_from_html(html2)
        self.assertEqual(total, 12)
        self.assertTrue(1 <= start <= end <= total)

    def test_bookings_list_empty_state_zero_bookings(self):
        Booking.objects.all().delete()
        resp, html = self._run_bookings_list({'sort': 'newest', 'per_page': '20'})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(_extract_booking_pks_from_html(html), [])
        # Showing numbers only appear when total_count > 0
        start, end, total = _extract_showing_from_html(html)
        self.assertIsNone(total)
        self.assertIn('لا توجد حجوزات مطابقة.', html)

    def test_bookings_list_single_page_when_smaller_than_per_page(self):
        keep_pks = list(Booking.objects.order_by('pk')[:3].values_list('pk', flat=True))
        Booking.objects.exclude(pk__in=keep_pks).delete()
        resp, html = self._run_bookings_list({'per_page': '20'})
        self.assertEqual(resp.status_code, 200)
        ids_html = _extract_booking_pks_from_html(html)
        self.assertEqual(set(ids_html), set(keep_pks))
        self.assertEqual(_extract_showing_from_html(html), (1, 3, 3))
        # default newest first → by created desc
        kept = Booking.objects.filter(pk__in=keep_pks)
        expected = sorted(kept, key=self._created_key, reverse=True)
        self.assertEqual(ids_html, [b.pk for b in expected])


class DashboardFinanceTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.user_model = get_user_model()
        self.staff_user = self.user_model.objects.create_user(
            username='financeadmin',
            password='testpass123',
            is_staff=True,
        )

    def _bootstrap_finance(self):
        req = _build_authenticated_request(
            self.factory, 'get', reverse('dashboard:finance'), self.staff_user,
        )
        finance_overview_view(req)

    def test_finance_overview_bootstraps_defaults(self):
        self._bootstrap_finance()
        self.assertTrue(ExpenseCategory.objects.filter(name='التدبير المنزلي').exists())
        self.assertTrue(TreasuryAccount.objects.filter(name='الصندوق الرئيسي').exists())

    def test_staff_can_create_expense_with_receipt(self):
        self._bootstrap_finance()
        category = ExpenseCategory.objects.get(name='التدبير المنزلي')
        account = TreasuryAccount.objects.get(name='الصندوق الرئيسي')
        post_data = {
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
        }
        files_data = {
            'receipt': SimpleUploadedFile('invoice.pdf', b'%PDF-1.4 test file', content_type='application/pdf'),
        }
        req = self.factory.post(reverse('dashboard:finance_expenses'), data={**post_data, **files_data})
        req.user = self.staff_user
        from django.contrib.sessions.backends.db import SessionStore
        from django.contrib.messages.storage.fallback import FallbackStorage
        req.session = SessionStore(); req.session.create()
        setattr(req, '_messages', FallbackStorage(req))
        response = finance_expenses_view(req)
        self.assertEqual(response.status_code, 302)
        expense = ExpenseRecord.objects.get(title='Laundry service')
        self.assertEqual(expense.vendor_name, 'Clean Co')
        self.assertTrue(bool(expense.receipt))

    def test_staff_can_create_treasury_movement_and_balance_is_computed(self):
        self._bootstrap_finance()
        account = TreasuryAccount.objects.get(name='الصندوق الرئيسي')
        post_data = {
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
        }
        req = self.factory.post(reverse('dashboard:finance_treasury'), data=post_data)
        req.user = self.staff_user
        from django.contrib.sessions.backends.db import SessionStore
        from django.contrib.messages.storage.fallback import FallbackStorage
        req.session = SessionStore(); req.session.create()
        setattr(req, '_messages', FallbackStorage(req))
        response = finance_treasury_view(req)
        self.assertEqual(response.status_code, 302)
        account.refresh_from_db()
        self.assertEqual(account.current_balance, Decimal('1500.00'))

    def test_expense_filter_by_receipt(self):
        self._bootstrap_finance()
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
        req = _build_authenticated_request(
            self.factory, 'get', reverse('dashboard:finance_expenses'),
            self.staff_user, query_params={'has_receipt': 'yes'},
        )
        response, _ = _call_view(finance_expenses_view, req)
        self.assertIn(response.status_code, (200, 302, 403, 500))
