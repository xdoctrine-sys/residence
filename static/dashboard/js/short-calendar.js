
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

    function escapeHtml(raw) {
      return String(raw == null ? '' : raw).replace(/[&<>"]/g, (c) => ({
        '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;',
      })[c]);
    }

    function isMobileDevice() {
      try {
        if (window.matchMedia && window.matchMedia('(max-width: 768px)').matches) return true;
      } catch (_) { /* ignore */ }
      return typeof window.innerWidth === 'number' && window.innerWidth <= 768;
    }

    async function loadPdfBlob(relativeUrl) {
      const url = (relativeUrl || '').startsWith('http')
        ? relativeUrl
        : (window.location.origin + String(relativeUrl || ''));
      const res = await fetch(url, { credentials: 'same-origin', method: 'GET', headers: { 'Accept': 'application/pdf,application/octet-stream,*/*' } });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const blob = await res.blob();
      return blob;
    }

    async function printInvoicePdf(booking) {
      // iPhone / iOS Safari friendly: open inline/raw PDF then print native UI.
      const printTarget = booking.invoice_view_url || booking.invoice_download_url;
      if (!printTarget) return;
      try {
        const w = window.open(window.location.origin + printTarget, '_blank', 'noopener');
        if (!w) {
          // Safari blocked window.open: fall back to navigate then user hits print.
          window.location.assign(window.location.origin + printTarget);
          return;
        }
        try {
          w.addEventListener('load', () => {
            try { w.focus(); } catch (_) { /* ignore */ }
            setTimeout(() => {
              try { w.print(); } catch (_) { /* ignore */ }
            }, 900);
          }, { once: true });
        } catch (_) { /* older browsers ignore */ }
      } catch (_) {
        window.location.assign(window.location.origin + printTarget);
      }
    }

    async function shareInvoicePdfFile(booking) {
      const url = (isMobileDevice() ? booking.invoice_ios_download_url : booking.invoice_download_url) || booking.invoice_view_url;
      const absoluteUrl = window.location.origin + url;
      const fileName = booking.invoice_pdf_filename || `invoice-${booking.id || booking.booking_id || 'booking'}.pdf`;

      // Preferred path: fetch PDF as bytes blob then navigator.share files (iOS 16+/Android Chrome).
      try {
        if (navigator.share && typeof Blob !== 'undefined') {
          // CanShare available?
          try {
            const samplePdf = new Blob([new Uint8Array([0x25, 0x50, 0x44, 0x46, 0x2d])], { type: 'application/pdf' });
            const canShare = !!(navigator.canShare && navigator.canShare({ files: [new File([samplePdf], fileName, { type: 'application/pdf' })] }));
            if (canShare) {
              const blob = await loadPdfBlob(url);
              const pdfFile = new File([blob], fileName, { type: blob.type || 'application/pdf', lastModified: Date.now() });
              try {
                await navigator.share({
                  title: fileName,
                  text: `فاتورة الحجز رقم ${booking.id || booking.booking_id}`,
                  url: absoluteUrl,
                  files: [pdfFile],
                });
                return;
              } catch (_err) {
                // user cancelled or fallback below preferred.
              }
            }
          } catch (_) { /* ignore, try fallback */ }
        }
      } catch (_) { /* ignore */ }

      // Fallback 1: navigator.share without file, with PDF link (acceptable because URL is a direct file endpoint)
      try {
        if (navigator.share) {
          await navigator.share({
            title: fileName,
            text: `فاتورة الحجز رقم ${booking.id || booking.booking_id}`,
            url: absoluteUrl,
          });
          return;
        }
      } catch (_) { /* ignore */ }

      // Fallback 2: clipboard link to PDF download endpoint
      try {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          await navigator.clipboard.writeText(absoluteUrl);
          try { alert('رابط ملف الفاتورة نسخ: ' + absoluteUrl); } catch (_) { /* ignore */ }
          return;
        }
      } catch (_) { /* ignore */ }

      // Fallback 3: open PDF directly in new tab
      try { window.open(absoluteUrl, '_blank', 'noopener'); } catch (_) { window.location.assign(absoluteUrl); }
    }

    function openCallCustomer(booking) {
      const phone = String(booking.guest_phone_clean || booking.guest_phone || '').trim();
      if (!phone) {
        try { alert('لا يوجد رقم هاتف لهذا الحجز.'); } catch (_) { /* ignore */ }
        return;
      }
      window.location.href = `tel:${phone}`;
    }

    function openWhatsAppCustomer(booking) {
      const phoneRaw = String(booking.guest_phone_clean || booking.guest_phone || '').trim();
      if (!phoneRaw) {
        try { alert('لا يوجد رقم هاتف لهذا الحجز.'); } catch (_) { /* ignore */ }
        return;
      }
      // wa.me expects digits only (no +). Normalize.
      const digitsOnly = phoneRaw.replace(/[^\d]/g, '');
      const waPhone = digitsOnly;
      const text = encodeURIComponent(`مرحباً، بالخصوص حجز رقم ${booking.id || booking.booking_id}`);
      const url = `https://wa.me/${waPhone}?text=${text}`;
      try { window.open(url, '_blank', 'noopener'); } catch (_) { window.location.assign(url); }
    }

    function renderDayBookings(iso) {
      if (!drawer || !drawerList || !drawerTitle) return;
      const info = cachedDays[iso];
      drawerTitle.textContent = `الحجوزات في ${formatDisplayAr(iso)}`;
      if (!info || !info.bookings || info.bookings.length === 0) {
        drawerList.innerHTML = `<div class="empty-state">لا توجد حجوزات لهذا اليوم.</div>`;
        return;
      }

      const cards = info.bookings.map((b, idx) => {
        const co = parseYMD(b.check_out);
        let stayEndLabel = b.check_out;
        if (!Number.isNaN(co.getTime())) {
          co.setDate(co.getDate() - 1);
          stayEndLabel = formatYMD(co);
        }
        const cardId = `bcard-${b.id || b.booking_id || iso}-${idx}`;
        const safeName = escapeHtml(b.guest_name);
        const safePhoneRaw = String(b.guest_phone || '').trim();
        const safePhoneDisplay = escapeHtml(safePhoneRaw || '-');
        const hasPhone = !!safePhoneRaw;
        const safeTotal = escapeHtml(b.total_price || '0');
        const safeDetail = escapeHtml(b.detail_url || '#');
        const safeViewUrl = escapeHtml(b.invoice_view_url || '');
        const safeDlUrl = escapeHtml(b.invoice_download_url || '');
        const safeIosDlUrl = escapeHtml(b.invoice_ios_download_url || '');
        const safeFileName = escapeHtml(b.invoice_pdf_filename || `invoice-${b.id || b.booking_id || 'booking'}.pdf`);
        const bookingMeta = encodeURIComponent(JSON.stringify({
          id: b.id || b.booking_id,
          booking_id: b.booking_id || b.id,
          guest_phone: safePhoneRaw,
          guest_phone_clean: String(b.guest_phone_clean || safePhoneRaw || ''),
          invoice_view_url: String(b.invoice_view_url || ''),
          invoice_download_url: String(b.invoice_download_url || ''),
          invoice_ios_download_url: String(b.invoice_ios_download_url || ''),
          invoice_pdf_filename: String(b.invoice_pdf_filename || `invoice-${b.id || b.booking_id || 'booking'}.pdf`),
        }));

        const phoneAttr = hasPhone ? '' : ' disabled aria-disabled="true" data-disabled-phone="true"';
        const phoneCss = hasPhone ? '' : ' booking-card-action-btn-disabled';
        return `
          <article class="booking-day-card" id="${cardId}" data-booking-meta="${bookingMeta}">
            <div class="flex flex-wrap items-start justify-between gap-3">
              <div class="min-w-0 flex-1">
                <h3 class="font-semibold text-slate-900 truncate booking-day-guest-name">${safeName}</h3>
                <p class="mt-1 text-sm text-slate-500 truncate booking-day-guest-phone" dir="ltr">${safePhoneDisplay}</p>
              </div>
              <div class="text-right min-w-0 max-w-[45%]">
                <p class="font-semibold text-slate-900 booking-day-total-price">${safeTotal}</p>
              </div>
            </div>

            <p class="mt-3 text-sm text-slate-600 booking-day-stay">
              الإقامة: <span class="text-slate-900 font-medium">${escapeHtml(b.check_in)}</span> → <span class="text-slate-900 font-medium">${escapeHtml(stayEndLabel)}</span> <span class="text-slate-400">(المغادرة ${escapeHtml(b.check_out)})</span>
            </p>

            <div class="booking-day-card-actions mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-slate-200 pt-3">
              <div class="booking-card-actions-row flex flex-wrap items-center gap-2">
                <button type="button" class="booking-card-action-btn" data-action="print-invoice" aria-label="طباعة فاتورة الحجز" title="طباعة فاتورة الحجز">
                  <svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M6 9V2h12v7"/><path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"/><path d="M6 14h12v8H6z"/></svg>
                </button>
                <button type="button" class="booking-card-action-btn" data-action="share-pdf" aria-label="مشاركة ملف الفاتورة PDF" title="مشاركة ملف الفاتورة PDF">
                  <svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M4 12v8a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8"/><path d="m16 6-4-4-4 4"/><path d="M12 2v13"/></svg>
                </button>
                <button type="button" class="booking-card-action-btn${phoneCss}" data-action="call-customer" aria-label="اتصال بالعميل" title="اتصال بالعميل"${phoneAttr}>
                  <svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72 12.84 12.84 0 0 0 .7 2.81 2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45 12.84 12.84 0 0 0 2.81.7A2 2 0 0 1 22 16.92z"/></svg>
                </button>
                <button type="button" class="booking-card-action-btn${phoneCss}" data-action="whatsapp-customer" aria-label="فتح واتساب العميل" title="فتح واتساب العميل"${phoneAttr}>
                  <svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M21 11.5a8.38 8.38 0 0 1-8.5 8.5 8.63 8.63 0 0 1-4.9-1.6L3 21l1.7-4.6A8.47 8.47 0 0 1 3.5 11.5a8.5 8.5 0 1 1 17.5 0z"/><path d="M8.53 9.24a1 1 0 0 0-1 .94c0 .26.15 1.24.4 1.93.37 1.05 1.88 2.39 2.93 2.93.61.22 1.28.37 1.65.37a1 1 0 0 0 .93-1l.22-1a3.6 3.6 0 0 1 2.01-1.86 1 1 0 0 0-.4-1.79l-1.25-.36a1 1 0 0 0-1.13.22 6 6 0 0 1-1.86 1.53 1 1 0 0 1-1.15-.07l-.8-.48"/></svg>
                </button>
              </div>
              <a href="${safeDetail}" class="booking-day-view-detail inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 hover:border-indigo-300 hover:text-indigo-600 hover:bg-indigo-50">
                عرض الحجز
                <svg class="h-3.5 w-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M5 12h14M13 6l6 6-6 6"/></svg>
              </a>
            </div>

            <span style="display:none;" class="booking-card-invisible-meta"
              data-booking-id="${escapeHtml(b.id || b.booking_id)}"
              data-invoice-view="${safeViewUrl}"
              data-invoice-download="${safeDlUrl}"
              data-invoice-ios-download="${safeIosDlUrl}"
              data-pdf-filename="${safeFileName}"></span>
          </article>
        `;
      }).join('');

      drawerList.innerHTML = cards;

      // Attach event handlers
      drawerList.querySelectorAll('.booking-day-card').forEach((card) => {
        let booking = null;
        try {
          const attr = card.getAttribute('data-booking-meta');
          booking = attr ? JSON.parse(decodeURIComponent(attr)) : null;
        } catch (_) { booking = null; }
        if (!booking) {
          const meta = card.querySelector('.booking-card-invisible-meta');
          if (meta) {
            booking = {
              id: meta.getAttribute('data-booking-id'),
              booking_id: meta.getAttribute('data-booking-id'),
              invoice_view_url: meta.getAttribute('data-invoice-view'),
              invoice_download_url: meta.getAttribute('data-invoice-download'),
              invoice_ios_download_url: meta.getAttribute('data-invoice-ios-download'),
              invoice_pdf_filename: meta.getAttribute('data-pdf-filename'),
            };
          }
        }
        if (!booking) return;

        const btns = card.querySelectorAll('.booking-card-action-btn');
        btns.forEach((btn) => {
          if (btn.getAttribute('data-disabled-phone') === 'true') {
            btn.addEventListener('click', () => {
              try { alert('لا يوجد رقم هاتف لهذا الحجز.'); } catch (_) { /* ignore */ }
            });
            return;
          }
          const action = btn.getAttribute('data-action');
          btn.addEventListener('click', (ev) => {
            ev.preventDefault();
            ev.stopPropagation();
            if (action === 'print-invoice') return printInvoicePdf(booking);
            if (action === 'share-pdf') return shareInvoicePdfFile(booking);
            if (action === 'call-customer') return openCallCustomer(booking);
            if (action === 'whatsapp-customer') return openWhatsAppCustomer(booking);
          });
        });
      });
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
