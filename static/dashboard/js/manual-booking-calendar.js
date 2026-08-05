
(function () {
  'use strict';

  function safeInit(fn, label) {
    try {
      return fn();
    } catch (error) {
      console.error('[manual-booking] ' + label, error);
      return null;
    }
  }

  document.addEventListener('DOMContentLoaded', function () {
    const container = document.getElementById('dashboardManualBookingCalendar');
    const summary = document.getElementById('dashboardStayDaysSummary');
    const errorEl = document.getElementById('dashboardStayDaysError');
    const clearBtn = document.getElementById('dashboardClearStayDaysBtn');
    const form = document.getElementById('booking-form');
    const checkInInput = document.getElementById('dashboardCheckInInput');
    const checkOutInput = document.getElementById('dashboardCheckOutInput');
    const roomsCountInput = document.querySelector('[name="rooms_count"]');
    const pricePreview = document.getElementById('dashboardPricePreview');
    const pricePreviewBody = document.getElementById('dashboardPricePreviewBody');
    const pricePreviewError = document.getElementById('dashboardPricePreviewError');
    const refreshPriceBtn = document.getElementById('dashboardRefreshPriceBtn');
    const manualNightInput = document.querySelector('[name="manual_price_per_night"]');
    const advanceInput = document.querySelector('[name="advance_amount"]');

    if (!container) {
      console.warn('[manual-booking] #dashboardManualBookingCalendar not found. Skipping.');
      return;
    }
    if (!checkInInput || !checkOutInput || !form) {
      console.warn('[manual-booking] required DOM missing (check_in/check_out/form). Skipping.');
      return;
    }

    const AVAILABILITY_URL = '/api/availability/';
    const PRICE_URL = '/api/price/';
    const WEEKDAY_LABELS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
    const MONTH_LABELS = [
      'January', 'February', 'March', 'April', 'May', 'June',
      'July', 'August', 'September', 'October', 'November', 'December'
    ];

    let selectedStartDate = null;
    let selectedEndDate = null;
    let dateSelectionPhase = 'idle'; // idle | selecting-end | complete
    let viewYear;
    let viewMonth;
    let availabilitySet = new Set();
    let unavailableSet = new Set();
    let dashboardManualBookingSystemPricePerNight = 0;
    let dashboardManualBookingCurrency = '';

    (function initViewDate() {
      const today = new Date();
      today.setHours(0, 0, 0, 0);
      viewYear = today.getFullYear();
      viewMonth = today.getMonth();
    })();

    function debounce(fn, delay) {
      delay = typeof delay === 'number' && delay >= 0 ? delay : 700;
      let timer = null;
      return function (...args) {
        if (timer) clearTimeout(timer);
        timer = setTimeout(() => {
          timer = null;
          fn.apply(this, args);
        }, delay);
      };
    }

    function parseDecimalInput(value) {
      if (value === null || value === undefined) return 0;
      let normalized = String(value)
        .replace(/[٠-٩]/g, (d) => String('٠١٢٣٤٥٦٧٨٩'.indexOf(d)))
        .replace(/[۰-۹]/g, (d) => String('۰۱۲۳۴۵۶۷۸۹'.indexOf(d)))
        .replace(/,/g, '.')
        .trim();
      if (!normalized) return 0;
      const number = parseFloat(normalized);
      return Number.isFinite(number) ? number : 0;
    }

    function parseLocalDate(dateStr) {
      if (!dateStr) return new Date(NaN);
      const [year, month, day] = String(dateStr).split('-').map(Number);
      if (!year || !month || !day) return new Date(NaN);
      return new Date(year, month - 1, day);
    }

    function formatLocalDate(date) {
      if (!date || Number.isNaN(date.getTime())) return '';
      const year = date.getFullYear();
      const month = String(date.getMonth() + 1).padStart(2, '0');
      const day = String(date.getDate()).padStart(2, '0');
      return `${year}-${month}-${day}`;
    }

    function addDays(dateStr, days) {
      const date = parseLocalDate(dateStr);
      if (Number.isNaN(date.getTime())) return '';
      date.setDate(date.getDate() + Number(days || 0));
      return formatLocalDate(date);
    }

    function diffDays(startDateStr, endDateStr) {
      const start = parseLocalDate(startDateStr);
      const end = parseLocalDate(endDateStr);
      if (Number.isNaN(start.getTime()) || Number.isNaN(end.getTime())) return 0;
      return Math.round((end - start) / 86400000) + 1;
    }

    function getEffectiveEndDate() {
      return selectedEndDate || selectedStartDate;
    }

    function isSameDayLocal(a, b) {
      if (!a || !b) return false;
      if (Number.isNaN(a.getTime()) || Number.isNaN(b.getTime())) return false;
      return a.getFullYear() === b.getFullYear() &&
        a.getMonth() === b.getMonth() &&
        a.getDate() === b.getDate();
    }

    function mondayFirstIndex(dateObj) {
      const jsDay = dateObj.getDay();
      return (jsDay + 6) % 7;
    }

    function daysInMonth(year, month) {
      return new Date(year, month + 1, 0).getDate();
    }

    function isInSelectedRange(dateIso) {
      if (!selectedStartDate) return false;
      const effectiveEnd = getEffectiveEndDate();
      if (!effectiveEnd) return false;
      return dateIso >= selectedStartDate && dateIso <= effectiveEnd;
    }

    function selectedRangeContainsUnavailable() {
      if (!selectedStartDate) return false;
      const start = parseLocalDate(selectedStartDate);
      const end = parseLocalDate(getEffectiveEndDate());
      if (Number.isNaN(start.getTime()) || Number.isNaN(end.getTime())) return false;
      const cursor = new Date(start);
      while (cursor <= end) {
        if (unavailableSet.has(formatLocalDate(cursor))) return true;
        cursor.setDate(cursor.getDate() + 1);
      }
      return false;
    }

    function showError(msg) {
      if (!errorEl) return;
      if (!msg) {
        errorEl.classList.add('hidden');
        errorEl.textContent = '';
        return;
      }
      errorEl.textContent = msg;
      errorEl.classList.remove('hidden');
    }

    function syncDashboardStayDaysToFields() {
      if (!selectedStartDate) {
        checkInInput.value = '';
        checkOutInput.value = '';
        return;
      }
      const effectiveEndDate = getEffectiveEndDate();
      checkInInput.value = selectedStartDate;
      checkOutInput.value = addDays(effectiveEndDate, 1);
    }

    function updateDashboardStayDaysUI() {
      if (!summary) return;
      if (!selectedStartDate) {
        summary.textContent = 'اختر اليوم أو الأيام التي سيتم فيها الحجز.';
        return;
      }
      const effectiveEndDate = getEffectiveEndDate();
      const nights = diffDays(selectedStartDate, effectiveEndDate);
      try {
        const startAr = new Intl.DateTimeFormat('ar-EG', { year: 'numeric', month: 'short', day: '2-digit' }).format(parseLocalDate(selectedStartDate));
        if (selectedStartDate === effectiveEndDate) {
          summary.textContent = `ليلة واحدة محددة · ${startAr} (${selectedStartDate})`;
        } else {
          const endAr = new Intl.DateTimeFormat('ar-EG', { year: 'numeric', month: 'short', day: '2-digit' }).format(parseLocalDate(effectiveEndDate));
          summary.textContent = `${nights} ليالي محددة · من ${startAr} إلى ${endAr} (${selectedStartDate} → ${effectiveEndDate})`;
        }
      } catch (_e) {
        if (selectedStartDate === effectiveEndDate) {
          summary.textContent = `1 selected night · ${selectedStartDate}`;
        } else {
          summary.textContent = `${nights} selected nights · ${selectedStartDate} → ${effectiveEndDate}`;
        }
      }
    }

    function clearDashboardStayDays() {
      selectedStartDate = null;
      selectedEndDate = null;
      dateSelectionPhase = 'idle';
      syncDashboardStayDaysToFields();
      updateDashboardStayDaysUI();
      hidePricePreview();
      renderDashboardManualCalendar();
    }

    function validateDashboardManualBookingDates() {
      const today = new Date(); today.setHours(0, 0, 0, 0);
      const todayIso = formatLocalDate(today);
      if (!selectedStartDate) {
        return { ok: false, error: 'يرجى اختيار يوم واحد على الأقل للحجز.' };
      }
      if (selectedStartDate < todayIso) {
        showError('لا يمكن أن يكون تاريخ الدخول في الماضي. الرجاء اختيار يوم من اليوم فما بعد.');
        if (summary) summary.scrollIntoView({ behavior: 'smooth', block: 'start' });
        clearDashboardStayDays();
        return { ok: false, error: 'تاريخ الدخول في الماضي غير مسموح.' };
      }
      if (selectedRangeContainsUnavailable()) {
        return { ok: false, error: 'الفترة المحددة تحتوي على أيام غير متوفرة. الرجاء تعديل التحديد.' };
      }
      syncDashboardStayDaysToFields();
      const inValue = checkInInput.value;
      const outValue = checkOutInput.value;
      if (!inValue || !outValue) {
        return { ok: false, error: 'تعذّر استخراج التواريخ من التحديد.' };
      }
      return { ok: true };
    }

    function getManualPriceAsNumber() {
      if (!manualNightInput) return 0;
      const n = parseDecimalInput(manualNightInput.value);
      return n < 0 ? 0 : n;
    }

    function getAdvanceAsNumber() {
      if (!advanceInput) return 0;
      const n = parseDecimalInput(advanceInput.value);
      return n < 0 ? 0 : n;
    }

    function getCurrentNights() {
      if (!selectedStartDate) return 0;
      const effectiveEndDate = getEffectiveEndDate();
      if (!effectiveEndDate) return 0;
      return diffDays(selectedStartDate, effectiveEndDate);
    }

    function renderPricePreviewRows({ nights, defaultPricePerNight, pricePerNightUsed, isManualOverride, total, advance, remaining, currency, advanceError }) {
      const rows = [];
      rows.push({ label: 'عدد الليالي', value: `${String(nights || 0)} ليالي`, cls: '' });
      if (isManualOverride) {
        rows.push({
          label: 'السعر لكل ليلة (يدوي)',
          value: `${String(Number(pricePerNightUsed || 0).toFixed(3))} ${String(currency || '')}`,
          cls: '',
          note: 'تجاهل السعر الافتراضي واستخدام السعر اليدوي لهذا الحجز فقط.',
        });
      } else {
        rows.push({
          label: 'السعر لكل ليلة (افتراضي)',
          value: `${String(Number(defaultPricePerNight || 0).toFixed(3))} ${String(currency || '')}`,
          cls: '',
        });
      }
      rows.push({ label: 'الإجمالي', value: `${String(Number(total || 0).toFixed(3))} ${String(currency || '')}`, cls: 'is-total' });
      rows.push({
        label: 'المبلغ المدفوع مقدماً',
        value: `${String(Number(advance || 0).toFixed(3))} ${String(currency || '')}`,
        cls: advanceError ? 'is-error' : 'is-advance',
        note: advanceError || '',
      });
      rows.push({
        label: 'المبلغ المتبقي',
        value: `${String(Number(remaining || 0).toFixed(3))} ${String(currency || '')}`,
        cls: 'is-remaining',
      });
      pricePreviewBody.innerHTML = rows.map((r) => {
        const cls = r.cls ? `preview-row ${r.cls}` : 'preview-row';
        const note = r.note
          ? `<p class="col-span-2 text-[11px] leading-5 text-slate-500">${r.note}</p>`
          : '';
        const labelHtml = `<span>${r.label}</span><span>${r.value}</span>`;
        if (note) {
          return `<div class="${cls} col-span-2 flex flex-col gap-1">
            <div class="flex items-start justify-between gap-3">${labelHtml}</div>
            <div>${note}</div>
          </div>`;
        }
        return `<div class="${cls}"><span>${r.label}</span><span>${r.value}</span></div>`;
      }).join('');
    }

    function hidePricePreview() {
      if (pricePreview) pricePreview.classList.add('hidden');
      if (pricePreviewBody) pricePreviewBody.innerHTML = '';
      if (pricePreviewError) {
        pricePreviewError.classList.add('hidden');
        pricePreviewError.textContent = '';
      }
    }

    function recalculateDashboardManualPrice() {
      if (!pricePreview) return;
      syncDashboardStayDaysToFields();
      const nights = getCurrentNights() || 1;
      const manualPrice = getManualPriceAsNumber();
      const advance = getAdvanceAsNumber();
      const systemPrice = Number(dashboardManualBookingSystemPricePerNight || 0);
      const isManualOverride = manualPrice > 0;
      const pricePerNightUsed = isManualOverride ? manualPrice : systemPrice;
      const total = nights * pricePerNightUsed;
      let remaining = Math.max(total - advance, 0);
      let advanceError = '';
      if (advance > total + 0.0005) {
        advanceError = 'المبلغ المدفوع مقدماً لا يمكن أن يكون أكبر من الإجمالي. / Advance amount cannot exceed the total.';
      }
      renderPricePreviewRows({
        nights,
        defaultPricePerNight: systemPrice,
        pricePerNightUsed,
        isManualOverride,
        total,
        advance,
        remaining,
        currency: dashboardManualBookingCurrency,
        advanceError,
      });
      if (advanceError) {
        if (pricePreviewError) {
          pricePreviewError.textContent = advanceError;
          pricePreviewError.classList.remove('hidden');
        }
      } else if (pricePreviewError) {
        pricePreviewError.classList.add('hidden');
        pricePreviewError.textContent = '';
      }
      pricePreview.classList.remove('hidden');
    }

    async function ensureSystemPriceAndRefresh(forceClientRecalc) {
      if (!pricePreview) return;
      hidePricePreview();
      const validation = validateDashboardManualBookingDates();
      if (!validation.ok) {
        return;
      }
      const roomsCount = Number((roomsCountInput && roomsCountInput.value) || 0) || 1;
      try {
        const url = `${PRICE_URL}?check_in=${encodeURIComponent(checkInInput.value)}&check_out=${encodeURIComponent(checkOutInput.value)}&rooms_count=${encodeURIComponent(roomsCount)}`;
        const response = await fetch(url, { method: 'GET', credentials: 'same-origin', headers: { 'Accept': 'application/json' } });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = await response.json();
        if (!data || !data.ok) {
          if (pricePreviewError) {
            pricePreviewError.textContent = (data && data.error) ? String(data.error) : 'تعذّر حساب السعر للفترة المحددة.';
            pricePreviewError.classList.remove('hidden');
          }
          pricePreview.classList.remove('hidden');
          return;
        }
        dashboardManualBookingSystemPricePerNight = Number(data.default_price_per_night || 0);
        dashboardManualBookingCurrency = String(data.currency || '');
        recalculateDashboardManualPrice();
      } catch (err) {
        if (pricePreviewError) {
          pricePreviewError.textContent = `تعذّر الاتصال للحصول على السعر: ${String(err.message || err)}`;
          pricePreviewError.classList.remove('hidden');
        }
        pricePreview.classList.remove('hidden');
      }
    }

    async function loadAvailability() {
      const roomsCount = Number((roomsCountInput && roomsCountInput.value) || 0) || 1;
      unavailableSet = new Set();
      try {
        const url = `${AVAILABILITY_URL}?rooms_count=${encodeURIComponent(roomsCount)}`;
        const response = await fetch(url, { method: 'GET', credentials: 'same-origin', headers: { 'Accept': 'application/json' } });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = await response.json();
        const events = Array.isArray(data && data.events) ? data.events : [];
        const eventsSet = new Set();
        events.forEach((ev) => {
          const startStr = (ev && (ev.start || ev.start_date)) ? String(ev.start || ev.start_date) : '';
          const endStr = (ev && (ev.end || ev.end_date)) ? String(ev.end || ev.end_date) : '';
          if (!startStr || !endStr) return;
          const s = parseLocalDate(startStr);
          let e = parseLocalDate(endStr);
          if (Number.isNaN(s.getTime()) || Number.isNaN(e.getTime())) return;
          e = new Date(e);
          e.setDate(e.getDate() - 1);
          const cursor = new Date(s);
          while (cursor <= e) {
            eventsSet.add(formatLocalDate(cursor));
            cursor.setDate(cursor.getDate() + 1);
          }
        });
        availabilitySet = new Set();
        unavailableSet = eventsSet;
      } catch (_err) {
        availabilitySet = new Set();
        unavailableSet = new Set();
      }
      if (selectedRangeContainsUnavailable()) {
        showError('الفترة المحددة أصبحت تحتوي على أيام غير متوفرة بعد تحديث التوفر.');
      } else {
        showError('');
      }
      renderDashboardManualCalendar();
    }

    function handleDashboardCalendarDateTap(dateIso) {
      if (!dateIso) return;
      if (unavailableSet.has(dateIso)) {
        showError('هذا اليوم غير متوفر للحجز.');
        return;
      }
      showError('');
      const today = new Date(); today.setHours(0, 0, 0, 0);
      const todayIso = formatLocalDate(today);
      if (dateIso < todayIso) {
        showError('لا يمكن اختيار أيام في الماضي. الرجاء اختيار يوم من اليوم فما بعد.');
        return;
      }
      const chosen = parseLocalDate(dateIso);

      if (dateSelectionPhase === 'idle' || dateSelectionPhase === 'complete') {
        selectedStartDate = dateIso;
        selectedEndDate = null;
        dateSelectionPhase = 'selecting-end';
      } else if (dateSelectionPhase === 'selecting-end') {
        if (!selectedStartDate) {
          selectedStartDate = dateIso;
          selectedEndDate = null;
          dateSelectionPhase = 'selecting-end';
        } else if (dateIso === selectedStartDate) {
          selectedEndDate = null;
          dateSelectionPhase = 'complete';
        } else if (dateIso < selectedStartDate) {
          if (selectedStartDate < todayIso) {
            showError('لا يمكن اختيار أيام في الماضي. تم مسح التحديد.');
            clearDashboardStayDays();
            return;
          }
          selectedStartDate = dateIso;
          selectedEndDate = null;
          dateSelectionPhase = 'selecting-end';
        } else {
          const startObj = parseLocalDate(selectedStartDate);
          let cursor = new Date(startObj);
          cursor.setDate(cursor.getDate() + 1);
          let hitUnavailable = false;
          while (cursor < chosen) {
            if (unavailableSet.has(formatLocalDate(cursor))) {
              hitUnavailable = true;
              break;
            }
            cursor.setDate(cursor.getDate() + 1);
          }
          if (hitUnavailable) {
            showError('لا يمكن إنشاء فترة تحتوي على أيام غير متوفرة في الوسط.');
            renderDashboardManualCalendar();
            return;
          }
          selectedEndDate = dateIso;
          dateSelectionPhase = 'complete';
        }
      }

      syncDashboardStayDaysToFields();
      updateDashboardStayDaysUI();
      renderDashboardManualCalendar();
      if (selectedStartDate) {
        ensureSystemPriceAndRefresh(true);
      } else {
        hidePricePreview();
      }
    }

    function renderDashboardManualCalendar() {
      if (!container) return;
      const today = new Date(); today.setHours(0, 0, 0, 0);
      const todayIso = formatLocalDate(today);
      const count = daysInMonth(viewYear, viewMonth);
      const firstDay = new Date(viewYear, viewMonth, 1);
      const leadingBlanks = mondayFirstIndex(firstDay);

      let monthTitle;
      try {
        monthTitle = new Intl.DateTimeFormat('ar-EG', { year: 'numeric', month: 'long' }).format(new Date(viewYear, viewMonth, 1));
      } catch (_e) {
        monthTitle = `${MONTH_LABELS[viewMonth]} ${viewYear}`;
      }

      const cells = [];
      for (let i = 0; i < leadingBlanks; i += 1) cells.push({ iso: '', muted: true });
      for (let d = 1; d <= count; d += 1) {
        const dateObj = new Date(viewYear, viewMonth, d);
        const iso = formatLocalDate(dateObj);
        const isPast = iso < todayIso;
        cells.push({ iso, dateObj, muted: false, isPast });
      }
      while (cells.length % 7 !== 0) cells.push({ iso: '', muted: true });

      const cellsHtml = cells.map((cell) => {
        if (cell.muted) return `<button type="button" class="dashboard-manual-calendar-day is-muted" disabled></button>`;
        const classes = ['dashboard-manual-calendar-day'];
        if (isSameDayLocal(cell.dateObj, today)) classes.push('is-today');
        if (cell.isPast) classes.push('is-past');
        if (unavailableSet.has(cell.iso)) classes.push('is-unavailable');
        if (isInSelectedRange(cell.iso)) {
          if (selectedStartDate === cell.iso && getEffectiveEndDate() === cell.iso) {
            classes.push('is-single');
          } else if (selectedStartDate === cell.iso) {
            classes.push('is-start');
          } else if (getEffectiveEndDate() === cell.iso) {
            classes.push('is-end');
          } else {
            classes.push('is-in-range');
          }
        }
        const disabledAttr = cell.isPast ? ' disabled aria-disabled="true" title="لا يمكن اختيار أيام في الماضي."' : '';
        return `<button type="button" class="${classes.join(' ')}" data-date="${cell.iso}"${disabledAttr}>${cell.dateObj.getDate()}</button>`;
      }).join('');

      container.innerHTML = `
        <div class="dashboard-manual-calendar-header">
          <button type="button" class="dashboard-manual-calendar-nav" data-dashboard-calendar-prev aria-label="الشهر السابق">
            <svg class="h-4 w-4 rtl:rotate-180" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="m15 6-6 6 6 6"/></svg>
          </button>
          <h3 class="dashboard-manual-calendar-month">${monthTitle}</h3>
          <button type="button" class="dashboard-manual-calendar-nav" data-dashboard-calendar-next aria-label="الشهر التالي">
            <svg class="h-4 w-4 rtl:rotate-180" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="m9 6 6 6-6 6"/></svg>
          </button>
        </div>
        <div class="dashboard-manual-calendar-weekdays">
          ${WEEKDAY_LABELS.map((l) => `<span>${l}</span>`).join('')}
        </div>
        <div class="dashboard-manual-calendar-grid">${cellsHtml}</div>
      `;

      const prevBtn = container.querySelector('[data-dashboard-calendar-prev]');
      const nextBtn = container.querySelector('[data-dashboard-calendar-next]');
      if (prevBtn) prevBtn.addEventListener('click', (e) => { e.preventDefault(); shiftMonth(-1); });
      if (nextBtn) nextBtn.addEventListener('click', (e) => { e.preventDefault(); shiftMonth(1); });
      container.querySelectorAll('.dashboard-manual-calendar-day[data-date]').forEach((btn) => {
        btn.addEventListener('click', (e) => {
          e.preventDefault();
          const iso = btn.getAttribute('data-date');
          handleDashboardCalendarDateTap(iso);
        });
      });
    }

    function shiftMonth(delta) {
      let m = viewMonth + Number(delta || 0);
      let y = viewYear;
      if (m < 0) { m = 11; y -= 1; }
      if (m > 11) { m = 0; y += 1; }
      if (y < 2000) y = 2000;
      if (y > 2100) y = 2100;
      viewMonth = m;
      viewYear = y;
      renderDashboardManualCalendar();
    }

    function validateManualBookingPayment() {
      const total = (getCurrentNights() || 1) * (getManualPriceAsNumber() || dashboardManualBookingSystemPricePerNight || 0);
      const adv = getAdvanceAsNumber();
      if (adv > total + 0.0005) {
        if (pricePreviewError) {
          pricePreviewError.textContent = 'المبلغ المدفوع مقدماً أكبر من إجمالي سعر الحجز. / Advance amount cannot exceed the booking total.';
          pricePreviewError.classList.remove('hidden');
        }
        return false;
      }
      return true;
    }

    function scrollToDashboardPhoneField() {
      const phoneInput = document.getElementById('dashboardManualBookingPhoneInput');
      if (!phoneInput) return;
      phoneInput.scrollIntoView({ behavior: 'smooth', block: 'center', inline: 'nearest' });
      setTimeout(() => {
        try {
          phoneInput.focus({ preventScroll: true });
        } catch (e) {
          try { phoneInput.focus(); } catch (_) { /* noop */ }
        }
      }, 350);
    }

    function clearDashboardManualBookingPhoneError() {
      const phoneInput = document.getElementById('dashboardManualBookingPhoneInput');
      const phoneError = document.getElementById('dashboardManualBookingPhoneError');
      if (phoneError) phoneError.classList.add('hidden');
      if (phoneInput) {
        phoneInput.classList.remove('is-invalid');
        phoneInput.removeAttribute('aria-invalid');
      }
    }

    function validateDashboardManualBookingPhone() {
      const phoneInput = document.getElementById('dashboardManualBookingPhoneInput');
      const phoneError = document.getElementById('dashboardManualBookingPhoneError');
      if (!phoneInput) return true;
      const value = String(phoneInput.value || '').trim();
      if (!value) {
        if (phoneError) {
          phoneError.textContent = 'رقم الهاتف مطلوب.';
          phoneError.classList.remove('hidden');
        }
        phoneInput.classList.add('is-invalid');
        phoneInput.setAttribute('aria-invalid', 'true');
        scrollToDashboardPhoneField();
        return false;
      }
      clearDashboardManualBookingPhoneError();
      return true;
    }

    form.addEventListener('submit', function (event) {
      syncDashboardStayDaysToFields();
      const validation = validateDashboardManualBookingDates();
      if (!validation.ok) {
        event.preventDefault();
        showError(validation.error);
        if (summary) summary.scrollIntoView({ behavior: 'smooth', block: 'start' });
        return;
      }
      showError('');
      if (!validateDashboardManualBookingPhone()) {
        event.preventDefault();
        return;
      }
      if (!validateManualBookingPayment()) {
        event.preventDefault();
        if (pricePreview) pricePreview.scrollIntoView({ behavior: 'smooth', block: 'center' });
        return;
      }
    });

    if (clearBtn) clearBtn.addEventListener('click', function (e) {
      e.preventDefault();
      clearDashboardStayDays();
    });
    if (refreshPriceBtn) {
      refreshPriceBtn.setAttribute('type', 'button');
      refreshPriceBtn.addEventListener('click', function (e) {
        e.preventDefault();
        if (!selectedStartDate) {
          hidePricePreview();
          return;
        }
        ensureSystemPriceAndRefresh(true);
      });
    }

    const debouncedManualPriceRecalculate = debounce(() => {
      if (!selectedStartDate) return;
      if (dashboardManualBookingSystemPricePerNight > 0) {
        recalculateDashboardManualPrice();
      } else {
        ensureSystemPriceAndRefresh(true);
      }
    }, 700);

    if (manualNightInput) {
      manualNightInput.id = 'dashboardManualNightPriceInput';
      if (!manualNightInput.getAttribute('inputmode')) manualNightInput.setAttribute('inputmode', 'decimal');
      if (!manualNightInput.getAttribute('autocomplete')) manualNightInput.setAttribute('autocomplete', 'off');
      manualNightInput.setAttribute('placeholder', 'السعر لكل ليلة (يدوي)');
      manualNightInput.addEventListener('input', (e) => {
        e.stopPropagation();
        debouncedManualPriceRecalculate();
      });
      manualNightInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') {
          e.preventDefault();
          e.stopPropagation();
        }
      });
    }
    if (advanceInput) {
      advanceInput.id = 'dashboardAdvanceAmountInput';
      if (!advanceInput.getAttribute('inputmode')) advanceInput.setAttribute('inputmode', 'decimal');
      if (!advanceInput.getAttribute('autocomplete')) advanceInput.setAttribute('autocomplete', 'off');
      advanceInput.setAttribute('placeholder', 'المبلغ المدفوع مقدماً');
      const advVal = String(advanceInput.value || '').trim();
      if (advVal === '') advanceInput.value = '0';
      advanceInput.addEventListener('input', (e) => {
        e.stopPropagation();
        debouncedManualPriceRecalculate();
      });
      advanceInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') {
          e.preventDefault();
          e.stopPropagation();
        }
      });
    }

    // Phone field UX: clear validation errors as soon as the user starts typing
    const dashboardManualBookingPhoneInput = document.getElementById('dashboardManualBookingPhoneInput');
    if (dashboardManualBookingPhoneInput) {
      dashboardManualBookingPhoneInput.addEventListener('input', function () {
        if (String(this.value || '').trim()) {
          clearDashboardManualBookingPhoneError();
        }
      });
      dashboardManualBookingPhoneInput.addEventListener('keydown', function (e) {
        if (e.key === 'Enter') {
          e.preventDefault();
          e.stopPropagation();
          // Avoid accidental form submit when pressing Enter inside phone
        }
      });
      dashboardManualBookingPhoneInput.addEventListener('blur', function () {
        // Re-validate on blur only to toggle error state (no scroll)
        const value = String(this.value || '').trim();
        const phoneError = document.getElementById('dashboardManualBookingPhoneError');
        if (!value) {
          if (phoneError) {
            phoneError.textContent = 'رقم الهاتف مطلوب.';
            phoneError.classList.remove('hidden');
          }
          this.classList.add('is-invalid');
          this.setAttribute('aria-invalid', 'true');
        } else {
          clearDashboardManualBookingPhoneError();
        }
      });
    }

    if (roomsCountInput) {
      safeInit(() => {
        roomsCountInput.addEventListener('change', function () {
          loadAvailability().then(() => {
            if (selectedStartDate) ensureSystemPriceAndRefresh(true); else hidePricePreview();
          });
        });
        roomsCountInput.addEventListener('input', function () {
          if (!selectedStartDate) return;
          clearTimeout(window.__dashRoomAvailTimer);
          window.__dashRoomAvailTimer = setTimeout(() => {
            loadAvailability().then(() => {
              if (selectedStartDate) ensureSystemPriceAndRefresh(true); else hidePricePreview();
            });
          }, 280);
        });
      }, 'rooms count listeners setup failed');
    }

    safeInit(() => renderDashboardManualCalendar(), 'calendar render failed');
    safeInit(() => updateDashboardStayDaysUI(), 'stay days UI update failed');
    safeInit(() => syncDashboardStayDaysToFields(), 'stay fields sync failed');
    safeInit(() => loadAvailability(), 'availability load failed');
  });
})();
