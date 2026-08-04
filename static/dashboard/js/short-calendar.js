
(function () {
  'use strict';

  document.addEventListener('DOMContentLoaded', function () {
    const root = document.querySelector('[data-dashboard-short-calendar]');
    const grid = document.getElementById('dashboardShortCalendarGrid');
    const monthLabel = document.getElementById('shortCalendarMonthLabel');
    const prevBtn = root ? root.querySelector('[data-short-calendar-prev]') : document.querySelector('[data-short-calendar-prev]');
    const nextBtn = root ? root.querySelector('[data-short-calendar-next]') : document.querySelector('[data-short-calendar-next]');
    const drawer = document.getElementById('dashboardDayBookingsDrawer');
    const drawerTitle = document.getElementById('dashboardDayBookingsTitle');
    const drawerClose = document.getElementById('dashboardDayBookingsClose');
    const drawerList = document.getElementById('dashboardDayBookingsList');

    if (!grid || !monthLabel) return;

    const endpointFromRoot = root && root.dataset ? root.dataset.shortCalendarEndpoint : null;
    const SHORT_DATA_URL = (
      endpointFromRoot ||
      window.__shortCalendarDataUrl ||
      (document.querySelector('meta[name="dashboard-short-calendar-url"]') &&
        document.querySelector('meta[name="dashboard-short-calendar-url"]').getAttribute('content')) ||
      window.location.origin + '/dashboard/api/calendar/short-data/'
    );

    const WEEKDAY_LABELS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
    const MONTH_LABELS = [
      'January', 'February', 'March', 'April', 'May', 'June',
      'July', 'August', 'September', 'October', 'November', 'December'
    ];

    const todayDate = new Date();
    todayDate.setHours(0, 0, 0, 0);
    let viewYear = todayDate.getFullYear();
    let viewMonth = todayDate.getMonth(); // 0..11
    let cachedDays = {};
    let selectedDateIso = null;

    function parseYMD(str) {
      const [y, m, d] = String(str || '').split('-').map(Number);
      if (!y || !m || !d) return new Date(NaN);
      return new Date(y, m - 1, d);
    }

    function formatYMD(d) {
      if (!d || Number.isNaN(d.getTime())) return '';
      const y = d.getFullYear();
      const m = String(d.getMonth() + 1).padStart(2, '0');
      const day = String(d.getDate()).padStart(2, '0');
      return `${y}-${m}-${day}`;
    }

    function formatDisplay(iso) {
      const d = parseYMD(iso);
      if (Number.isNaN(d.getTime())) return iso;
      return `${MONTH_LABELS[d.getMonth()]} ${String(d.getDate()).padStart(2, '0')}, ${d.getFullYear()}`;
    }

    function formatDisplayAr(iso) {
      const d = parseYMD(iso);
      if (Number.isNaN(d.getTime())) return iso;
      try {
        return new Intl.DateTimeFormat('ar-EG', { year: 'numeric', month: 'long', day: '2-digit' }).format(d);
      } catch (_e) {
        return formatDisplay(iso);
      }
    }

    function daysInMonth(year, month /* 0..11 */) {
      return new Date(year, month + 1, 0).getDate();
    }

    // Monday-first offset (0 = Monday, 6 = Sunday)
    function mondayFirstWeekdayIndex(dateObj) {
      const jsDay = dateObj.getDay(); // 0 Sun .. 6 Sat
      return (jsDay + 6) % 7;
    }

    function isSameDayLocal(a, b) {
      if (!a || !b) return false;
      return a.getFullYear() === b.getFullYear() &&
        a.getMonth() === b.getMonth() &&
        a.getDate() === b.getDate();
    }

    async function loadMonthData(year, month /* 0..11 */) {
      const url = `${SHORT_DATA_URL}?year=${encodeURIComponent(year)}&month=${encodeURIComponent(month + 1)}`;
      try {
        const response = await fetch(url, {
          method: 'GET',
          credentials: 'same-origin',
          headers: { 'Accept': 'application/json' },
        });
        if (!response.ok) {
          throw new Error(`HTTP ${response.status}`);
        }
        const data = await response.json();
        cachedDays = data && data.days ? data.days : {};
        return true;
      } catch (error) {
        cachedDays = {};
        drawerList.innerHTML = `<div class="empty-state">تعذّر تحميل بيانات التقويم. ${String(error.message || error)}</div>`;
        return false;
      }
    }

    function renderMonth() {
      monthLabel.textContent = `${MONTH_LABELS[viewMonth]} ${viewYear}`;
      const count = daysInMonth(viewYear, viewMonth);
      const firstDay = new Date(viewYear, viewMonth, 1);
      const leadingBlanks = mondayFirstWeekdayIndex(firstDay);

      const cells = [];
      for (let i = 0; i < leadingBlanks; i += 1) {
        cells.push({ iso: '', muted: true });
      }
      for (let d = 1; d <= count; d += 1) {
        const dateObj = new Date(viewYear, viewMonth, d);
        cells.push({ iso: formatYMD(dateObj), muted: false, dateObj });
      }
      while (cells.length % 7 !== 0) {
        cells.push({ iso: '', muted: true });
      }

      const todayIso = formatYMD(todayDate);
      const html = [];
      cells.forEach((cell) => {
        if (cell.muted) {
          html.push(`<button type="button" class="dashboard-short-day is-muted" disabled></button>`);
          return;
        }
        const classes = ['dashboard-short-day'];
        if (cell.iso === todayIso) classes.push('is-today');
        if (cell.iso === selectedDateIso) classes.push('is-selected');

        const dayInfo = cachedDays[cell.iso];
        const count = dayInfo ? Number(dayInfo.count || 0) : 0;
        if (count > 0) classes.push('has-bookings');

        const badge = count > 0 ? `<span class="booking-count">${count}</span>` : '';
        html.push(
          `<button type="button" class="${classes.join(' ')}" data-date="${cell.iso}"><span class="day-number">${cell.dateObj.getDate()}</span>${badge}</button>`
        );
      });

      grid.innerHTML = html.join('');

      // Attach click listeners to grid via event delegation
      grid.querySelectorAll('.dashboard-short-day[data-date]').forEach((btn) => {
        btn.addEventListener('click', function () {
          const iso = this.getAttribute('data-date');
          if (!iso) return;
          selectedDateIso = iso;
          renderMonth();
          renderDayBookings(iso);
          if (drawer && drawer.scrollIntoView) {
            drawer.scrollIntoView({ behavior: 'smooth', block: 'start' });
          }
        });
      });
    }

    function statusClass(status) {
      const s = String(status || '').toLowerCase();
      if (s === 'pending') return 'is-pending';
      if (s === 'confirmed') return 'is-confirmed';
      if (s === 'completed') return 'is-completed';
      if (s === 'cancelled') return 'is-cancelled';
      return 'is-default';
    }

    function statusLabel(status) {
      const mapping = {
        pending: 'معلق',
        confirmed: 'مؤكد',
        completed: 'مكتمل',
        cancelled: 'ملغي',
      };
      return mapping[String(status || '').toLowerCase()] || String(status || '-');
    }

    function paymentClass(paymentStatus) {
      const s = String(paymentStatus || '').toLowerCase();
      if (s === 'unpaid') return 'is-unpaid';
      if (s === 'paid') return 'is-paid';
      if (s === 'failed') return 'is-failed';
      return 'is-default';
    }

    function paymentLabel(paymentStatus) {
      const mapping = {
        unpaid: 'غير مدفوع',
        paid: 'مدفوع',
        failed: 'فشل الدفع',
        cash: 'نقداً',
        online: 'إلكتروني',
      };
      return mapping[String(paymentStatus || '').toLowerCase()] || String(paymentStatus || '-');
    }

    function renderDayBookings(iso) {
      if (!drawer || !drawerList || !drawerTitle) return;
      const info = cachedDays[iso];
      drawerTitle.textContent = `الحجوزات في ${formatDisplayAr(iso)}`;
      if (!info || !info.bookings || info.bookings.length === 0) {
        drawerList.innerHTML = `<div class="empty-state">لا توجد حجوزات لهذا اليوم.</div>`;
        return;
      }

      const cards = info.bookings.map((b) => {
        const stayEnd = b.check_out;
        // Stay end (for label) = check_out - 1 day
        const co = parseYMD(b.check_out);
        let stayEndLabel = b.check_out;
        if (!Number.isNaN(co.getTime())) {
          co.setDate(co.getDate() - 1);
          stayEndLabel = formatYMD(co);
        }
        const nightsLabel = Number(b.nights_count || 1) === 1
          ? 'ليلة'
          : `${Number(b.nights_count || 1)} ليالي`;
        const statusClasses = `booking-day-status ${statusClass(b.status)}`;
        const paymentClasses = `booking-day-payment ${paymentClass(b.payment_status)}`;
        const safeName = String(b.guest_name || '').replace(/[&<>"]/g, (c) => ({
          '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;',
        })[c]);
        const safePhone = String(b.guest_phone || '').replace(/[&<>"]/g, (c) => ({
          '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;',
        })[c]);
        return `
          <div class="booking-day-card">
            <div class="flex flex-wrap items-start justify-between gap-3">
              <div class="min-w-0 flex-1">
                <div class="flex flex-wrap items-center gap-2">
                  <p class="font-semibold text-slate-900 truncate">${safeName}</p>
                  <span class="${statusClasses}">${statusLabel(b.status)}</span>
                  <span class="${paymentClasses}">${paymentLabel(b.payment_status)}</span>
                </div>
                <p class="mt-1 text-sm text-slate-500 truncate">${safePhone}</p>
              </div>
              <div class="text-right">
                <p class="font-semibold text-slate-900">${String(b.total_price || '0')}</p>
                <p class="mt-1 text-xs text-slate-500">${nightsLabel} · ${Number(b.rooms_count || 1)} غرف · ${Number(b.guests_count || 1)} نزلاء</p>
              </div>
            </div>
            <div class="mt-3 flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 pt-3">
              <p class="text-sm text-slate-600">الإقامة: <span class="text-slate-900 font-medium">${b.check_in}</span> → <span class="text-slate-900 font-medium">${stayEndLabel}</span> <span class="text-slate-400">(المغادرة ${b.check_out})</span></p>
              <a href="${String(b.detail_url || '#')}" class="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 hover:border-indigo-300 hover:text-indigo-600 hover:bg-indigo-50">
                عرض الحجز
                <svg class="h-3.5 w-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M5 12h14M13 6l6 6-6 6"/></svg>
              </a>
            </div>
          </div>
        `;
      }).join('');

      drawerList.innerHTML = cards;
    }

    function setMonth(year, month) {
      let m = month;
      let y = year;
      if (m < 0) { m = 11; y -= 1; }
      if (m > 11) { m = 0; y += 1; }
      if (y < 2000) y = 2000;
      if (y > 2100) y = 2100;
      viewYear = y;
      viewMonth = m;
      loadMonthData(viewYear, viewMonth).then(() => {
        renderMonth();
        if (selectedDateIso) {
          const s = parseYMD(selectedDateIso);
          if (!Number.isNaN(s.getTime()) && s.getFullYear() === viewYear && s.getMonth() === viewMonth) {
            renderDayBookings(selectedDateIso);
          }
        }
      });
    }

    if (prevBtn) prevBtn.addEventListener('click', () => setMonth(viewYear, viewMonth - 1));
    if (nextBtn) nextBtn.addEventListener('click', () => setMonth(viewYear, viewMonth + 1));
    if (drawerClose) {
      drawerClose.addEventListener('click', () => {
        selectedDateIso = null;
        renderMonth();
        if (drawerList) drawerList.innerHTML = `<div class="empty-state">اختر يومًا من التقويم لعرض تفاصيل الحجوزات لهذا اليوم.</div>`;
        if (drawerTitle) drawerTitle.textContent = 'تفاصيل يوم';
      });
    }

    // Initial load
    setMonth(viewYear, viewMonth);
  });
})();
