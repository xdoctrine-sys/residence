function initBookingModal() {
  const modal = document.getElementById('booking-modal');
  const form = document.getElementById('booking-form');
  if (!modal || !form) return;

  const checkInInput = document.getElementById('checkInInput');
  const checkOutInput = document.getElementById('checkOutInput');
  const roomsInput = form.querySelector('[name="rooms_count"]');
  const guestsInput = form.querySelector('[name="guests_count"]');
  const fullNameInput = form.querySelector('[name="full_name"]');
  const phoneInput = form.querySelector('[name="phone"]');
  const phoneDisplayInput = document.getElementById('booking-phone-display');
  const phoneCountryHint = document.getElementById('booking-phone-country-hint');
  const paymentMethodInputs = Array.from(form.querySelectorAll('[name="payment_method"]'));
  const paymentCards = Array.from(form.querySelectorAll('[data-payment-card]'));
  const totalRooms = Number(modal.dataset.totalRooms || 1);
  const steps = Array.from(modal.querySelectorAll('[data-booking-step]'));
  const stepNodes = Array.from(modal.querySelectorAll('[data-step-node]'));
  const stepCircles = Array.from(modal.querySelectorAll('[data-step-circle]'));
  const stepNodeLabels = Array.from(modal.querySelectorAll('[data-step-node-label]'));
  const title = document.getElementById('booking-step-title');
  const mobileStepLabel = document.getElementById('booking-step-mobile-label');
  const mobileStepShort = document.getElementById('booking-step-mobile-short');
  const mobileProgress = document.getElementById('booking-step-mobile-progress');
  const footer = form.querySelector('.booking-footer');
  const content = form.querySelector('.booking-content');
  const backButton = document.getElementById('booking-back-button');
  const nextButton = document.getElementById('booking-next-button');
  const submitButton = document.getElementById('booking-submit-button');
  const clearDatesButton = document.getElementById('clearBookingDatesBtn');
  const inlineCalendar = document.getElementById('bookingInlineCalendar');
  const datesError = document.getElementById('bookingDatesError');
  const mobileDateSummary = document.getElementById('bookingMobileDateSummary');
  const priceError = document.getElementById('booking-price-error');
  const result = document.getElementById('booking-result');
  const priceCheckIn = document.getElementById('booking-price-check-in');
  const priceCheckOut = document.getElementById('booking-price-check-out');
  const priceNights = document.getElementById('booking-price-nights');
  const priceRooms = document.getElementById('booking-price-rooms');
  const priceDefault = document.getElementById('booking-price-default');
  const priceBreakdown = document.getElementById('booking-price-breakdown');
  const priceTotal = document.getElementById('booking-price-total');
  const successDates = document.getElementById('booking-success-dates');
  const successRooms = document.getElementById('booking-success-rooms');
  const successTotal = document.getElementById('booking-success-total');
  const successPayment = document.getElementById('booking-success-payment');
  const successPaymentNote = document.getElementById('booking-success-payment-note');

  let blockedRanges = [];
  let unavailableDates = new Set();
  let currentStep = 1;
  let pricingState = null;
  let submitPending = false;
  let phoneIntlInstance = null;

  let selectedStartDate = null;
  let selectedEndDate = null;
  let dateSelectionPhase = 'idle';
  // idle | selecting-end | complete

  function getEffectiveEndDate() {
    return selectedEndDate || selectedStartDate;
  }

  const today = new Date();
  today.setHours(0, 0, 0, 0);
  let calendarMonth = today.getMonth();
  let calendarYear = today.getFullYear();

  const stepMeta = {
    1: { title: 'Select your stay day or days', mobile: 'Step 1 of 3', short: 'Dates', progress: 33.333 },
    2: { title: 'Review your price', mobile: 'Step 2 of 3', short: 'Price', progress: 66.666 },
    3: { title: 'Your contact details', mobile: 'Step 3 of 3', short: 'Contact', progress: 100 },
    4: { title: 'Request sent', mobile: 'Request sent', short: 'Done', progress: 100 },
  };

  function lockPageScroll(isLocked) {
    document.body.classList.toggle('booking-modal-open', isLocked);
    document.body.classList.toggle('overflow-hidden', isLocked);
    document.documentElement.classList.toggle('overflow-hidden', isLocked);
  }

  function clampValue(value, min, max = null) {
    const numeric = Number(value || min);
    if (Number.isNaN(numeric)) {
      return min;
    }
    if (max === null) {
      return Math.max(min, numeric);
    }
    return Math.min(max, Math.max(min, numeric));
  }

  function syncStayCounts() {
    roomsInput.value = String(clampValue(roomsInput.value, 1, totalRooms));
    guestsInput.value = String(clampValue(guestsInput.value, 1));
  }

  function formatCurrency(value, currency) {
    return `${value} ${currency}`;
  }

  function getSelectedPaymentMethod() {
    return paymentMethodInputs.find((input) => input.checked)?.value || 'cash';
  }

  function getPaymentMethodLabel(value) {
    return value === 'online' ? 'Online payment' : 'Cash payment';
  }

  function extractRegionFromLocale(locale) {
    const match = String(locale || '').match(/[-_]([A-Za-z]{2})\b/);
    return match ? match[1].toLowerCase() : '';
  }

  function detectPhoneCountryCode() {
    const localeCandidates = [
      ...(Array.isArray(navigator.languages) ? navigator.languages : []),
      navigator.language,
      document.documentElement?.lang,
    ];

    for (const locale of localeCandidates) {
      const region = extractRegionFromLocale(locale);
      if (region) {
        return region;
      }
    }

    const timeZone = Intl.DateTimeFormat().resolvedOptions().timeZone || '';
    const timeZoneMap = {
      'Africa/Casablanca': 'ma',
      'Europe/Paris': 'fr',
      'Europe/Madrid': 'es',
      'Europe/Brussels': 'be',
      'Europe/London': 'gb',
      'Europe/Rome': 'it',
      'Europe/Berlin': 'de',
      'Europe/Amsterdam': 'nl',
      'Europe/Lisbon': 'pt',
      'Europe/Zurich': 'ch',
      'Africa/Algiers': 'dz',
      'Africa/Tunis': 'tn',
      'Africa/Cairo': 'eg',
      'Europe/Istanbul': 'tr',
      'Asia/Dubai': 'ae',
      'Asia/Riyadh': 'sa',
      'America/Toronto': 'ca',
      'America/New_York': 'us',
    };

    return timeZoneMap[timeZone] || 'ma';
  }

  function normalizePhoneNumber(value) {
    return String(value || '')
      .replace(/\D/g, '')
      .replace(/^0+/, '');
  }

  function getSelectedPhoneData() {
    if (!phoneIntlInstance || typeof phoneIntlInstance.getSelectedCountryData !== 'function') {
      return null;
    }
    return phoneIntlInstance.getSelectedCountryData();
  }

  function updatePhoneCountryHint(source = 'manual') {
    if (!phoneCountryHint) {
      return;
    }

    const countryData = getSelectedPhoneData();
    if (!countryData) {
      phoneCountryHint.textContent = 'Selectionnez votre pays puis entrez votre numero.';
      return;
    }

    const dialCode = countryData.dialCode ? `+${countryData.dialCode}` : '';
    if (source === 'auto') {
      phoneCountryHint.textContent = `Pays detecte automatiquement: ${countryData.name} ${dialCode}`.trim();
      return;
    }
    phoneCountryHint.textContent = `Indicatif selectionne: ${dialCode}`.trim();
  }

  function initializePhoneField() {
    if (!phoneDisplayInput) {
      return;
    }

    if (typeof window.intlTelInput !== 'function') {
      if (phoneCountryHint) {
        phoneCountryHint.textContent = 'La liste complete des pays est indisponible pour le moment.';
      }
      return;
    }

    phoneIntlInstance = window.intlTelInput(phoneDisplayInput, {
      initialCountry: detectPhoneCountryCode(),
      preferredCountries: ['ma', 'tn', 'dz', 'fr', 'be', 'es', 'ae', 'sa', 'gb', 'us', 'ca'],
      separateDialCode: true,
      nationalMode: true,
      autoPlaceholder: 'aggressive',
      countrySearch: true,
      utilsScript: 'https://cdn.jsdelivr.net/npm/intl-tel-input@25/build/js/utils.js',
    });

    updatePhoneCountryHint('auto');
    syncPhoneField();
  }

  function syncPhoneField() {
    if (!phoneInput || !phoneDisplayInput) {
      return '';
    }

    const localNumber = normalizePhoneNumber(phoneDisplayInput.value);
    const selectedCountryData = getSelectedPhoneData();
    const fallbackDialCode = selectedCountryData?.dialCode ? `+${selectedCountryData.dialCode}` : '';
    let fullPhone = localNumber ? `${fallbackDialCode}${localNumber}` : '';

    if (phoneIntlInstance && window.intlTelInputUtils && localNumber) {
      const formattedPhone = phoneIntlInstance.getNumber(window.intlTelInputUtils.numberFormat.E164);
      if (formattedPhone) {
        fullPhone = formattedPhone;
      }
    }

    phoneInput.value = fullPhone;
    return fullPhone;
  }

  function clearPhoneValidation() {
    if (!phoneDisplayInput) {
      return;
    }
    phoneDisplayInput.setCustomValidity('');
  }

  function validatePhoneField() {
    if (!phoneDisplayInput) {
      return true;
    }

    syncPhoneField();
    const localNumber = normalizePhoneNumber(phoneDisplayInput.value);
    let errorMessage = '';

    if (!localNumber) {
      errorMessage = 'Please enter your mobile number.';
    } else if (phoneIntlInstance && window.intlTelInputUtils && !phoneIntlInstance.isValidNumber()) {
      errorMessage = 'Please enter a valid mobile number.';
    } else if (localNumber.length < 6) {
      errorMessage = 'Please enter a valid mobile number.';
    }

    phoneDisplayInput.setCustomValidity(errorMessage);
    phoneDisplayInput.reportValidity();
    return !errorMessage;
  }

  function updatePaymentCards() {
    paymentCards.forEach((card) => {
      const input = card.querySelector('input[type="radio"]');
      const isSelected = Boolean(input?.checked);
      card.classList.toggle('border-[var(--booking-accent)]', isSelected);
      card.classList.toggle('bg-[var(--booking-surface)]', true);
      card.classList.toggle('shadow-[0_0_0_1px_rgba(163,230,53,0.15)]', isSelected);
      card.classList.toggle('border-[var(--booking-border)]', !isSelected);
    });
  }

  function parseLocalDate(dateStr) {
    const [year, month, day] = String(dateStr || '').split('-').map(Number);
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

  function toDate(dateStr) {
    return parseLocalDate(dateStr);
  }

  function formatCalendarDate(year, month, day) {
    const mm = String(month + 1).padStart(2, '0');
    const dd = String(day).padStart(2, '0');
    return `${year}-${mm}-${dd}`;
  }

  function formatSummaryDate(dateStr) {
    if (!dateStr) {
      return '';
    }
    const parsed = parseLocalDate(dateStr);
    if (Number.isNaN(parsed.getTime())) {
      return dateStr;
    }
    return new Intl.DateTimeFormat('en-GB', {
      day: '2-digit',
      month: 'short',
      year: 'numeric',
    }).format(parsed);
  }

  function isPastDate(dateStr) {
    const parsed = parseLocalDate(dateStr);
    if (Number.isNaN(parsed.getTime())) return true;
    return parsed.getTime() < today.getTime();
  }

  function getDefaultDatesHelpText() {
    return 'Choose the day or days you want to stay.';
  }

  function syncStayDaysToBookingFields() {
    if (!selectedStartDate) {
      if (checkInInput) checkInInput.value = '';
      if (checkOutInput) checkOutInput.value = '';
      return;
    }

    const effectiveEndDate = getEffectiveEndDate();

    const calculatedCheckIn = selectedStartDate;
    const calculatedCheckOut = addDays(effectiveEndDate, 1);

    if (checkInInput) checkInInput.value = calculatedCheckIn;
    if (checkOutInput) checkOutInput.value = calculatedCheckOut;
  }

  function clearBookingDatesError() {
    if (!datesError) {
      return;
    }
    datesError.textContent = '';
    datesError.classList.add('hidden');
  }

  function showBookingDatesError(message) {
    if (!datesError) {
      return;
    }
    datesError.textContent = message;
    datesError.classList.remove('hidden');
  }

  function clearDatesError() {
    clearBookingDatesError();
  }

  function showDatesError(message) {
    showBookingDatesError(message);
  }

  function updateSelectedStayDaysUI() {
    if (!mobileDateSummary) return;

    if (!selectedStartDate) {
      mobileDateSummary.textContent = getDefaultDatesHelpText();
      return;
    }

    const effectiveEndDate = getEffectiveEndDate();
    const nights = diffDays(selectedStartDate, effectiveEndDate);

    if (selectedStartDate === effectiveEndDate) {
      mobileDateSummary.textContent = `1 selected night · ${formatSummaryDate(selectedStartDate)}`;
    } else {
      mobileDateSummary.textContent = `${nights} selected nights · ${formatSummaryDate(selectedStartDate)} → ${formatSummaryDate(effectiveEndDate)}`;
    }
  }

  function updateSelectedDatesUI() {
    syncStayDaysToBookingFields();
    updateSelectedStayDaysUI();
  }

  function resetPricingSummary() {
    pricingState = null;
    priceCheckIn.textContent = '-';
    priceCheckOut.textContent = '-';
    priceNights.textContent = '-';
    priceRooms.textContent = '-';
    priceDefault.textContent = 'Default price: -';
    priceTotal.textContent = '-';
    priceBreakdown.innerHTML = '<p class="text-white/55">Select valid stay days to load the price breakdown.</p>';
    priceError.textContent = '';
  }

  function groupBreakdown(breakdown) {
    const groups = [];
    breakdown.forEach((item) => {
      const last = groups[groups.length - 1];
      if (
        last
        && last.price === item.price
        && last.source === item.source
        && (last.label || '') === (item.label || '')
      ) {
        last.count += 1;
        return;
      }
      groups.push({
        count: 1,
        price: item.price,
        source: item.source,
        label: item.label || '',
      });
    });
    return groups;
  }

  function renderPricing(pricing) {
    pricingState = pricing;

    if (selectedStartDate) {
      const effectiveEndDate = getEffectiveEndDate();
      priceCheckIn.textContent = formatSummaryDate(selectedStartDate);
      const departure = addDays(effectiveEndDate, 1);
      priceCheckOut.textContent = formatSummaryDate(departure);
    } else {
      priceCheckIn.textContent = checkInInput.value || '-';
      priceCheckOut.textContent = checkOutInput.value || '-';
    }

    priceNights.textContent = pricing.nights_count;
    priceRooms.textContent = pricing.rooms_count;
    priceDefault.textContent = `Default price: ${formatCurrency(pricing.default_price_per_night, pricing.currency)}`;
    priceTotal.textContent = formatCurrency(pricing.total, pricing.currency);

    const breakdownRows = groupBreakdown(pricing.breakdown || []).map((row) => {
      const label = row.source === 'special'
        ? `<span class="text-limeglow">${row.label || 'Special price'}</span>`
        : '<span class="text-white/70">Default price</span>';
      const nightsLabel = row.count === 1 ? 'night' : 'nights';
      return `
        <div class="flex items-center justify-between gap-4 rounded-2xl border border-[var(--booking-border)] bg-[var(--booking-card)] px-4 py-3">
          <div>
            <p class="font-medium text-white">${row.count} ${nightsLabel} x ${formatCurrency(row.price, pricing.currency)}</p>
            <p class="mt-1 text-sm">${label}</p>
          </div>
          <span class="text-sm text-white/75">x ${pricing.rooms_count} room(s)</span>
        </div>
      `;
    });

    breakdownRows.push(`
      <div class="flex items-center justify-between gap-4 rounded-2xl border border-[var(--booking-border)] bg-[var(--booking-card)] px-4 py-3">
        <p class="font-medium text-white">Rooms multiplier</p>
        <span class="text-sm text-white/75">x ${pricing.rooms_count}</span>
      </div>
    `);

    priceBreakdown.innerHTML = breakdownRows.join('');
    priceError.textContent = '';
  }

  function renderSuccess(payload) {
    const paymentMethod = payload.payment_method || getSelectedPaymentMethod();
    if (selectedStartDate) {
      const effectiveEndDate = getEffectiveEndDate();
      const nights = diffDays(selectedStartDate, effectiveEndDate);
      const label = nights === 1 ? 'night' : 'nights';
      const departure = addDays(effectiveEndDate, 1);
      successDates.textContent = `${formatSummaryDate(selectedStartDate)} → ${formatSummaryDate(departure)} · ${nights} ${label}`;
    } else {
      successDates.textContent = `${checkInInput.value || '-'} to ${checkOutInput.value || '-'}`;
    }
    successRooms.textContent = `${roomsInput.value} room(s)`;
    successTotal.textContent = pricingState ? formatCurrency(pricingState.total, pricingState.currency) : '-';
    successPayment.textContent = payload.payment_method_label || getPaymentMethodLabel(paymentMethod);
    successPaymentNote.textContent = paymentMethod === 'online'
      ? 'Online payment is not configured yet. The owner will contact you.'
      : 'Payment method: Cash payment.';
  }

  function selectionOverlapsBlocked(startStr, endStr) {
    if (!startStr || !endStr) {
      return false;
    }
    const start = parseLocalDate(startStr);
    const end = parseLocalDate(addDays(endStr, 1));
    if (Number.isNaN(start.getTime()) || Number.isNaN(end.getTime())) return false;
    return blockedRanges.some((range) => start < range.end && end > range.start);
  }

  function rangeContainsUnavailableDate(startStr, endStr) {
    if (!startStr || !endStr) {
      return false;
    }
    const cursor = parseLocalDate(startStr);
    const end = parseLocalDate(endStr);
    if (Number.isNaN(cursor.getTime()) || Number.isNaN(end.getTime())) return false;
    if (end < cursor) return false;

    while (cursor <= end) {
      const cursorIso = formatLocalDate(cursor);
      if (unavailableDates.has(cursorIso)) {
        return true;
      }
      cursor.setDate(cursor.getDate() + 1);
    }
    return false;
  }

  function syncCalendarCursorToSelection() {
    const anchorDate = selectedStartDate ? parseLocalDate(selectedStartDate) : new Date(today);
    calendarMonth = anchorDate.getMonth();
    calendarYear = anchorDate.getFullYear();
  }

  function renderCalendarDayCell(cell) {
    if (cell.muted || !cell.dateStr) {
      return `<button type="button" class="booking-calendar-day is-muted" disabled>${cell.day}</button>`;
    }

    const classes = ['booking-calendar-day'];
    const isDisabled = isPastDate(cell.dateStr);
    const isUnavailable = unavailableDates.has(cell.dateStr);
    const effectiveEndDate = getEffectiveEndDate();

    let isSingle = false;
    let isStart = false;
    let isEnd = false;
    let isInRange = false;

    if (selectedStartDate && !selectedEndDate && cell.dateStr === selectedStartDate) {
      isSingle = true;
    }

    if (selectedStartDate && selectedEndDate) {
      if (cell.dateStr === selectedStartDate) isStart = true;
      if (cell.dateStr === selectedEndDate) isEnd = true;
      if (cell.dateStr > selectedStartDate && cell.dateStr < selectedEndDate) {
        isInRange = true;
      }
    } else if (!isSingle && selectedStartDate && cell.dateStr === effectiveEndDate) {
      // effective end = start for single, covered by isSingle above
    }

    if (isDisabled) classes.push('is-disabled');
    if (isUnavailable) classes.push('is-unavailable');
    if (isSingle) classes.push('is-single');
    if (isStart && !isSingle) classes.push('is-start');
    if (isEnd && !isSingle) classes.push('is-end');
    if (isInRange) classes.push('is-in-range');

    return `
      <button
        type="button"
        class="${classes.join(' ')}"
        data-date="${cell.dateStr}"
        ${isDisabled ? 'disabled' : ''}
      >
        ${cell.day}
      </button>
    `;
  }

  function renderInlineBookingCalendar() {
    if (!inlineCalendar) {
      return;
    }

    const monthDate = new Date(calendarYear, calendarMonth, 1);
    const monthName = monthDate.toLocaleString('en-US', { month: 'long' });
    const firstDayIndex = (monthDate.getDay() + 6) % 7;
    const daysInMonth = new Date(calendarYear, calendarMonth + 1, 0).getDate();
    const prevMonthDays = new Date(calendarYear, calendarMonth, 0).getDate();
    const isCurrentMonthView = calendarYear === today.getFullYear() && calendarMonth === today.getMonth();
    const cells = [];

    for (let index = firstDayIndex - 1; index >= 0; index -= 1) {
      cells.push({ day: prevMonthDays - index, muted: true, dateStr: null });
    }

    for (let day = 1; day <= daysInMonth; day += 1) {
      cells.push({
        day,
        muted: false,
        dateStr: formatCalendarDate(calendarYear, calendarMonth, day),
      });
    }

    while (cells.length % 7 !== 0) {
      const day = cells.length - firstDayIndex - daysInMonth + 1;
      cells.push({ day, muted: true, dateStr: null });
    }

    inlineCalendar.innerHTML = `
      <div class="booking-calendar-header">
        <button type="button" class="booking-calendar-nav" data-calendar-prev ${isCurrentMonthView ? 'disabled' : ''}>‹</button>
        <div class="booking-calendar-month">${monthName} ${calendarYear}</div>
        <button type="button" class="booking-calendar-nav" data-calendar-next>›</button>
      </div>

      <div class="booking-calendar-weekdays">
        ${['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'].map((day) => `
          <div class="booking-calendar-weekday">${day}</div>
        `).join('')}
      </div>

      <div class="booking-calendar-grid">
        ${cells.map((cell) => renderCalendarDayCell(cell)).join('')}
      </div>

      <div class="booking-calendar-legend">
        <div class="booking-calendar-legend-item">
          <span class="booking-calendar-legend-swatch is-start"></span>
          <span>Start / End</span>
        </div>
        <div class="booking-calendar-legend-item">
          <span class="booking-calendar-legend-swatch is-in-range"></span>
          <span>Stay days</span>
        </div>
        <div class="booking-calendar-legend-item">
          <span class="booking-calendar-legend-swatch is-unavailable"></span>
          <span>Unavailable</span>
        </div>
      </div>
    `;

    inlineCalendar.querySelector('[data-calendar-prev]')?.addEventListener('click', () => {
      if (calendarYear === today.getFullYear() && calendarMonth === today.getMonth()) {
        return;
      }
      calendarMonth -= 1;
      if (calendarMonth < 0) {
        calendarMonth = 11;
        calendarYear -= 1;
      }
      renderInlineBookingCalendar();
    });

    inlineCalendar.querySelector('[data-calendar-next]')?.addEventListener('click', () => {
      calendarMonth += 1;
      if (calendarMonth > 11) {
        calendarMonth = 0;
        calendarYear += 1;
      }
      renderInlineBookingCalendar();
    });

    inlineCalendar.querySelectorAll('[data-date]').forEach((button) => {
      button.addEventListener('click', () => {
        handleCalendarDateTap(button.dataset.date);
      });
    });
  }

  function clearPriceState() {
    resetPricingSummary();
  }

  function clearSelectedDates() {
    selectedStartDate = null;
    selectedEndDate = null;
    dateSelectionPhase = 'idle';

    if (checkInInput) checkInInput.value = '';
    if (checkOutInput) checkOutInput.value = '';

    result.textContent = '';
    priceError.textContent = '';
    clearBookingDatesError();
    clearPriceState();
    updateSelectedStayDaysUI();
    renderInlineBookingCalendar();
    if (mobileDateSummary) {
      mobileDateSummary.textContent = getDefaultDatesHelpText();
    }
  }

  function handleCalendarDateTap(dateStr) {
    if (!dateStr) return;

    if (isPastDate(dateStr)) {
      showBookingDatesError('This day is not available.');
      return;
    }

    if (unavailableDates.has(dateStr)) {
      showBookingDatesError('This day is not available.');
      return;
    }

    if (!selectedStartDate || dateSelectionPhase === 'idle' || dateSelectionPhase === 'complete') {
      selectedStartDate = dateStr;
      selectedEndDate = null;
      dateSelectionPhase = 'selecting-end';

      clearBookingDatesError();
      syncStayDaysToBookingFields();
      updateSelectedStayDaysUI();
      clearPriceState();
      renderInlineBookingCalendar();
      return;
    }

    if (dateSelectionPhase === 'selecting-end') {
      if (dateStr === selectedStartDate) {
        selectedEndDate = null;
        dateSelectionPhase = 'selecting-end';

        clearBookingDatesError();
        syncStayDaysToBookingFields();
        updateSelectedStayDaysUI();
        clearPriceState();
        renderInlineBookingCalendar();
        return;
      }

      if (dateStr < selectedStartDate) {
        selectedStartDate = dateStr;
        selectedEndDate = null;
        dateSelectionPhase = 'selecting-end';

        clearBookingDatesError();
        syncStayDaysToBookingFields();
        updateSelectedStayDaysUI();
        clearPriceState();
        renderInlineBookingCalendar();
        return;
      }

      selectedEndDate = dateStr;

      if (rangeContainsUnavailableDate(selectedStartDate, selectedEndDate)) {
        showBookingDatesError('This selection includes unavailable days.');
        selectedStartDate = null;
        selectedEndDate = null;
        dateSelectionPhase = 'idle';
      } else {
        dateSelectionPhase = 'complete';
        clearBookingDatesError();
      }

      syncStayDaysToBookingFields();
      updateSelectedStayDaysUI();
      clearPriceState();
      renderInlineBookingCalendar();
    }
  }

  function extractBlockedRanges(events) {
    return (events || [])
      .filter((event) => event.extendedProps && event.extendedProps.blocks)
      .map((event) => ({ start: parseLocalDate(event.start), end: parseLocalDate(event.end) }));
  }

  function extractUnavailableDates(events) {
    return new Set(
      (events || [])
        .filter((event) => event.extendedProps && event.extendedProps.blocks)
        .map((event) => event.start)
    );
  }

  async function loadPricing(force = false) {
    syncStayCounts();
    syncStayDaysToBookingFields();
    if (!checkInInput.value || !checkOutInput.value) {
      resetPricingSummary();
      priceError.textContent = 'Please choose at least one stay day first.';
      return false;
    }

    const requestKey = `${checkInInput.value}|${checkOutInput.value}|${roomsInput.value}`;
    if (!force && pricingState && pricingState.requestKey === requestKey) {
      return true;
    }

    try {
      const response = await fetch(`/api/price/?check_in=${encodeURIComponent(checkInInput.value)}&check_out=${encodeURIComponent(checkOutInput.value)}&rooms_count=${encodeURIComponent(roomsInput.value)}`);
      const data = await response.json();
      if (!response.ok || !data.ok) {
        throw new Error(data.error || 'Unable to calculate the booking price.');
      }
      data.requestKey = requestKey;
      renderPricing(data);
      return true;
    } catch (error) {
      resetPricingSummary();
      priceError.textContent = error.message || 'Unable to calculate the booking price.';
      return false;
    }
  }

  async function parseJsonResponse(response) {
    const rawText = await response.text();
    if (!rawText) {
      return {};
    }

    try {
      return JSON.parse(rawText);
    } catch (error) {
      return {
        success: false,
        errors: {
          __all__: [`Unexpected server response (${response.status}).`],
        },
      };
    }
  }

  async function fetchAvailability() {
    syncStayCounts();
    const roomsCount = Number(roomsInput.value || 1);

    try {
      const response = await fetch(`/api/availability/?rooms_count=${encodeURIComponent(roomsCount)}`);
      const data = await response.json();
      blockedRanges = extractBlockedRanges(data.events || []);
      unavailableDates = extractUnavailableDates(data.events || []);

      if (selectedStartDate && selectedEndDate) {
        if (rangeContainsUnavailableDate(selectedStartDate, selectedEndDate) || selectionOverlapsBlocked(selectedStartDate, selectedEndDate)) {
          clearSelectedDates();
          showBookingDatesError('This selection includes unavailable days. Please choose another period.');
          return;
        }
      } else if (selectedStartDate && unavailableDates.has(selectedStartDate)) {
        clearSelectedDates();
        showBookingDatesError('This day is no longer available. Please choose another day.');
        return;
      }

      clearBookingDatesError();
      renderInlineBookingCalendar();
    } catch (error) {
      showBookingDatesError('Unable to load live availability right now.');
      renderInlineBookingCalendar();
    }

    if (currentStep >= 3 && checkInInput.value && checkOutInput.value) {
      await loadPricing(true);
    }
  }

  function validateDatesStep() {
    if (!selectedStartDate) {
      showBookingDatesError('Please choose at least one stay day.');
      return false;
    }

    if (isPastDate(selectedStartDate)) {
      showBookingDatesError('Arrival date cannot be in the past. Please choose today or a future date.');
      clearDatesSelection();
      return false;
    }

    const effectiveEndDate = getEffectiveEndDate();

    if (rangeContainsUnavailableDate(selectedStartDate, effectiveEndDate)) {
      showBookingDatesError('This selection includes unavailable days.');
      return false;
    }

    if (selectionOverlapsBlocked(selectedStartDate, effectiveEndDate)) {
      showBookingDatesError('This selection includes unavailable days.');
      return false;
    }

    syncStayDaysToBookingFields();
    clearBookingDatesError();
    return true;
  }

  function openModal() {
    modal.classList.remove('pointer-events-none', 'opacity-0');
    modal.classList.add('opacity-100');
    lockPageScroll(true);
    if (currentStep === 4) {
      resetFlow();
    }
    syncCalendarCursorToSelection();
    renderInlineBookingCalendar();
    fetchAvailability();
  }

  function closeModal() {
    modal.classList.add('pointer-events-none', 'opacity-0');
    modal.classList.remove('opacity-100');
    lockPageScroll(false);
    if (currentStep === 4) {
      window.setTimeout(() => {
        resetFlow();
      }, 200);
    }
  }

  function updateProgress() {
    const meta = stepMeta[currentStep];
    title.textContent = meta.title;
    mobileStepLabel.textContent = meta.mobile;
    mobileStepShort.textContent = meta.short;
    mobileProgress.style.width = `${meta.progress}%`;

    steps.forEach((stepElement) => {
      stepElement.classList.toggle('hidden', Number(stepElement.dataset.bookingStep) !== currentStep);
    });

    stepNodes.forEach((node, index) => {
      const stepNumber = index + 1;
      const isCurrent = stepNumber === currentStep;
      const isComplete = stepNumber < currentStep;
      const circle = stepCircles[index];
      const label = stepNodeLabels[index];

      if (!circle || !label) {
        return;
      }

      circle.textContent = isComplete ? '✓' : String(stepNumber);
      circle.classList.toggle('border-[var(--booking-accent)]', isCurrent || isComplete);
      circle.classList.toggle('bg-[var(--booking-accent)]', isCurrent);
      circle.classList.toggle('text-[#07111f]', isCurrent);
      circle.classList.toggle('bg-white/5', !isCurrent && !isComplete);
      circle.classList.toggle('text-white/75', !isCurrent && !isComplete);
      circle.classList.toggle('text-white', isComplete && !isCurrent);
      label.classList.toggle('text-white', isCurrent);
      label.classList.toggle('text-white/80', isComplete && !isCurrent);
      label.classList.toggle('text-white/65', !isCurrent && !isComplete);
      node.classList.toggle('opacity-100', true);
    });

    backButton.classList.toggle('invisible', currentStep === 1 || currentStep === 4);
    nextButton.classList.toggle('hidden', currentStep >= 3);
    submitButton.classList.toggle('hidden', currentStep !== 3);
    footer.classList.toggle('hidden', currentStep === 4);
    content.scrollTop = 0;

    if (currentStep === 1) {
      requestAnimationFrame(() => {
        syncCalendarCursorToSelection();
        renderInlineBookingCalendar();
      });
    }
  }

  function validateStep(stepNumber) {
    syncStayCounts();
    priceError.textContent = '';

    if (stepNumber === 1) {
      return validateDatesStep();
    }

    if (stepNumber === 2) {
      if (!pricingState) {
        priceError.textContent = 'Please load the booking price before continuing.';
        return false;
      }
      return true;
    }

    if (stepNumber === 3) {
      clearPhoneValidation();
      const areFieldsValid = [fullNameInput].every((field) => field.reportValidity());
      return areFieldsValid && validatePhoneField() && Boolean(getSelectedPaymentMethod());
    }

    return true;
  }

  async function goToStep(stepNumber) {
    if (stepNumber === 2) {
      const loaded = await loadPricing(true);
      if (!loaded) {
        return;
      }
    }

    currentStep = stepNumber;
    updateProgress();
  }

  function resetFlow() {
    form.reset();
    roomsInput.value = '1';
    guestsInput.value = '1';
    result.textContent = '';
    selectedStartDate = null;
    selectedEndDate = null;
    dateSelectionPhase = 'idle';
    if (checkInInput) checkInInput.value = '';
    if (checkOutInput) checkOutInput.value = '';
    clearBookingDatesError();
    resetPricingSummary();
    updateSelectedStayDaysUI();
    paymentMethodInputs.forEach((input) => {
      input.checked = input.value === 'cash';
    });
    updatePaymentCards();
    successDates.textContent = '-';
    successRooms.textContent = '-';
    successTotal.textContent = '-';
    successPayment.textContent = '-';
    successPaymentNote.textContent = '';
    currentStep = 1;
    submitPending = false;
    submitButton.disabled = false;
    submitButton.textContent = 'Submit request';
    if (phoneIntlInstance) {
      phoneIntlInstance.setCountry(detectPhoneCountryCode());
    }
    if (phoneDisplayInput) {
      phoneDisplayInput.value = '';
    }
    updatePhoneCountryHint('auto');
    clearPhoneValidation();
    syncPhoneField();
    syncCalendarCursorToSelection();
    renderInlineBookingCalendar();
    updateProgress();
  }

  document.querySelectorAll('.js-open-booking').forEach((button) => {
    button.addEventListener('click', () => openModal());
  });

  modal.querySelectorAll('[data-booking-close]').forEach((element) => {
    element.addEventListener('click', closeModal);
  });

  paymentMethodInputs.forEach((input) => {
    input.addEventListener('change', updatePaymentCards);
  });

  phoneDisplayInput?.addEventListener('input', () => {
    clearPhoneValidation();
    syncPhoneField();
  });

  phoneDisplayInput?.addEventListener('blur', () => {
    syncPhoneField();
  });

  phoneDisplayInput?.addEventListener('countrychange', () => {
    clearPhoneValidation();
    updatePhoneCountryHint('manual');
    syncPhoneField();
  });

  clearDatesButton?.addEventListener('click', () => {
    clearSelectedDates();
  });

  backButton.addEventListener('click', () => {
    if (currentStep > 1 && currentStep < 5) {
      currentStep -= 1;
      updateProgress();
    }
  });

  nextButton.addEventListener('click', async () => {
    if (!validateStep(currentStep)) {
      return;
    }
    await goToStep(currentStep + 1);
  });

  window.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && !modal.classList.contains('pointer-events-none')) {
      closeModal();
    }
  });

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    if (submitPending || currentStep !== 3) {
      return;
    }
    if (!validateStep(3)) {
      return;
    }

    syncStayDaysToBookingFields();
    const priceLoaded = await loadPricing(true);
    if (!priceLoaded) {
      await goToStep(2);
      return;
    }

    submitPending = true;
    submitButton.disabled = true;
    submitButton.textContent = 'Sending...';
    result.textContent = '';

    try {
      const csrfToken = typeof getCsrfToken === 'function' ? getCsrfToken() : '';
      const response = await fetch(form.action, {
        method: 'POST',
        headers: {
          'X-CSRFToken': csrfToken,
          'Accept': 'application/json',
        },
        body: new FormData(form),
      });
      const data = await parseJsonResponse(response);
      if (response.ok && data.success) {
        renderSuccess(data);
        currentStep = 4;
        updateProgress();
        await fetchAvailability();
        return;
      }

      const messages = [];
      Object.values(data.errors || {}).forEach((items) => {
        const entries = Array.isArray(items) ? items : [items];
        entries.forEach((item) => {
          messages.push(item?.message || item);
        });
      });
      result.textContent = messages[0] || data.message || 'Unable to submit booking. Please review the form.';
    } catch (error) {
      result.textContent = error?.message || 'Unable to submit booking right now. Please try again.';
    } finally {
      submitPending = false;
      submitButton.disabled = false;
      submitButton.textContent = 'Submit request';
    }
  });

  syncCalendarCursorToSelection();
  initializePhoneField();
  syncPhoneField();
  updateSelectedStayDaysUI();
  resetPricingSummary();
  clearBookingDatesError();
  updatePaymentCards();
  renderInlineBookingCalendar();
  updateProgress();
}
