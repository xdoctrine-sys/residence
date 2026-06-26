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
  const phoneCountryCodeInput = document.getElementById('booking-phone-country-code');
  const phoneCountryButton = document.getElementById('booking-phone-country-button');
  const phoneCountryPanel = document.getElementById('booking-phone-country-panel');
  const phoneCountrySearchInput = document.getElementById('booking-phone-country-search');
  const phoneCountryResults = document.getElementById('booking-phone-country-results');
  const phoneCountryFlag = document.getElementById('booking-phone-country-flag');
  const phoneCountryName = document.getElementById('booking-phone-country-name');
  const phoneCountryDial = document.getElementById('booking-phone-country-dial');
  const phoneCountryHint = document.getElementById('booking-phone-country-hint');
  const phoneNumberInput = document.getElementById('booking-phone-number');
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
  const phoneCountries = [
    { code: 'MA', name: 'Maroc', flag: '🇲🇦', dial: '+212', search: 'maroc morocco المغرب' },
    { code: 'FR', name: 'France', flag: '🇫🇷', dial: '+33', search: 'france francais french' },
    { code: 'BE', name: 'Belgique', flag: '🇧🇪', dial: '+32', search: 'belgique belgium belge' },
    { code: 'CH', name: 'Suisse', flag: '🇨🇭', dial: '+41', search: 'suisse switzerland swiss' },
    { code: 'ES', name: 'Espagne', flag: '🇪🇸', dial: '+34', search: 'espagne spain espana' },
    { code: 'IT', name: 'Italie', flag: '🇮🇹', dial: '+39', search: 'italie italy italia' },
    { code: 'DE', name: 'Allemagne', flag: '🇩🇪', dial: '+49', search: 'allemagne germany deutschland' },
    { code: 'NL', name: 'Pays-Bas', flag: '🇳🇱', dial: '+31', search: 'pays bas netherlands holland' },
    { code: 'GB', name: 'Royaume-Uni', flag: '🇬🇧', dial: '+44', search: 'uk united kingdom angleterre britain' },
    { code: 'PT', name: 'Portugal', flag: '🇵🇹', dial: '+351', search: 'portugal portugues' },
    { code: 'US', name: 'Etats-Unis', flag: '🇺🇸', dial: '+1', search: 'usa us united states amerique america' },
    { code: 'CA', name: 'Canada', flag: '🇨🇦', dial: '+1', search: 'canada canadian' },
    { code: 'TR', name: 'Turquie', flag: '🇹🇷', dial: '+90', search: 'turquie turkey turkiye' },
    { code: 'AE', name: 'Emirats arabes unis', flag: '🇦🇪', dial: '+971', search: 'uae emirats dubai abu dhabi' },
    { code: 'SA', name: 'Arabie saoudite', flag: '🇸🇦', dial: '+966', search: 'arabie saudi saudi arabia ksa' },
    { code: 'QA', name: 'Qatar', flag: '🇶🇦', dial: '+974', search: 'qatar doha' },
    { code: 'KW', name: 'Koweit', flag: '🇰🇼', dial: '+965', search: 'koweit kuwait' },
    { code: 'DZ', name: 'Algerie', flag: '🇩🇿', dial: '+213', search: 'algerie algeria dz' },
    { code: 'TN', name: 'Tunisie', flag: '🇹🇳', dial: '+216', search: 'tunisie tunisia tn' },
    { code: 'EG', name: 'Egypte', flag: '🇪🇬', dial: '+20', search: 'egypte egypt cairo' },
    { code: 'SN', name: 'Senegal', flag: '🇸🇳', dial: '+221', search: 'senegal dakar' },
    { code: 'CI', name: 'Cote d Ivoire', flag: '🇨🇮', dial: '+225', search: 'cote ivoire ivory coast abidjan' },
  ];

  let blockedRanges = [];
  let unavailableDates = new Set();
  let currentStep = 1;
  let pricingState = null;
  let submitPending = false;
  let selectedPhoneCountry = null;
  let selectedCheckIn = checkInInput?.value || null;
  let selectedCheckOut = checkOutInput?.value || null;

  const today = new Date();
  today.setHours(0, 0, 0, 0);
  let calendarMonth = today.getMonth();
  let calendarYear = today.getFullYear();

  const stepMeta = {
    1: { title: 'Choose your dates', mobile: 'Step 1 of 3', short: 'Dates', progress: 33.333 },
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

  function getPhoneCountryByCode(code) {
    return phoneCountries.find((country) => country.code === code) || phoneCountries[0];
  }

  function extractRegionFromLocale(locale) {
    const match = String(locale || '').match(/[-_]([A-Za-z]{2})\b/);
    return match ? match[1].toUpperCase() : '';
  }

  function detectPhoneCountryCode() {
    const localeCandidates = [
      ...(Array.isArray(navigator.languages) ? navigator.languages : []),
      navigator.language,
      document.documentElement?.lang,
    ];

    for (const locale of localeCandidates) {
      const region = extractRegionFromLocale(locale);
      if (region && phoneCountries.some((country) => country.code === region)) {
        return region;
      }
    }

    const timeZone = Intl.DateTimeFormat().resolvedOptions().timeZone || '';
    const timeZoneMap = {
      'Africa/Casablanca': 'MA',
      'Europe/Paris': 'FR',
      'Europe/Madrid': 'ES',
      'Europe/Brussels': 'BE',
      'Europe/London': 'GB',
      'Europe/Rome': 'IT',
      'Europe/Berlin': 'DE',
      'Europe/Amsterdam': 'NL',
      'Europe/Lisbon': 'PT',
      'Europe/Zurich': 'CH',
      'Africa/Algiers': 'DZ',
      'Africa/Tunis': 'TN',
      'Africa/Cairo': 'EG',
      'Europe/Istanbul': 'TR',
      'Asia/Dubai': 'AE',
      'Asia/Riyadh': 'SA',
      'America/Toronto': 'CA',
      'America/New_York': 'US',
    };

    return timeZoneMap[timeZone] || 'MA';
  }

  function normalizePhoneNumber(value) {
    return String(value || '')
      .replace(/\D/g, '')
      .replace(/^0+/, '');
  }

  function updatePhoneCountryUI(country, source = 'manual') {
    if (!country) {
      return;
    }

    if (phoneCountryCodeInput) {
      phoneCountryCodeInput.value = country.code;
    }
    if (phoneCountryFlag) {
      phoneCountryFlag.textContent = country.flag;
    }
    if (phoneCountryName) {
      phoneCountryName.textContent = country.name;
    }
    if (phoneCountryDial) {
      phoneCountryDial.textContent = country.dial;
    }
    if (phoneCountryHint) {
      phoneCountryHint.textContent = source === 'auto'
        ? `Pays detecte automatiquement: ${country.name}`
        : `Indicatif selectionne: ${country.dial}`;
    }
  }

  function getPhoneSearchTerm() {
    return String(phoneCountrySearchInput?.value || '').trim().toLowerCase();
  }

  function getFilteredPhoneCountries(term = getPhoneSearchTerm()) {
    if (!term) {
      return phoneCountries;
    }

    return phoneCountries.filter((country) => {
      const haystack = `${country.name} ${country.code} ${country.dial} ${country.search}`.toLowerCase();
      return haystack.includes(term);
    });
  }

  function renderPhoneCountryResults() {
    if (!phoneCountryResults) {
      return;
    }

    const filteredCountries = getFilteredPhoneCountries();
    if (!filteredCountries.length) {
      phoneCountryResults.innerHTML = '<p class="px-3 py-4 text-sm text-white/55">Aucun pays trouve.</p>';
      return;
    }

    phoneCountryResults.innerHTML = filteredCountries.map((country) => {
      const isSelected = selectedPhoneCountry?.code === country.code;
      const selectedClasses = isSelected
        ? 'border-[var(--booking-accent)] bg-[var(--booking-card)] text-white'
        : 'border-transparent bg-transparent text-white/80 hover:border-white/10 hover:bg-white/5';

      return `
        <button
          type="button"
          class="mb-1 flex w-full items-center justify-between gap-3 rounded-2xl border px-3 py-3 text-left transition ${selectedClasses}"
          data-phone-country-option="${country.code}"
          role="option"
          aria-selected="${isSelected ? 'true' : 'false'}"
        >
          <span class="flex min-w-0 items-center gap-3">
            <span class="text-xl leading-none">${country.flag}</span>
            <span class="min-w-0">
              <span class="block truncate text-sm font-medium">${country.name}</span>
              <span class="block text-xs text-white/45">${country.code}</span>
            </span>
          </span>
          <span class="text-sm font-medium">${country.dial}</span>
        </button>
      `;
    }).join('');

    phoneCountryResults.querySelectorAll('[data-phone-country-option]').forEach((button) => {
      button.addEventListener('click', () => {
        const nextCountry = getPhoneCountryByCode(button.dataset.phoneCountryOption);
        selectedPhoneCountry = nextCountry;
        updatePhoneCountryUI(nextCountry, 'manual');
        syncPhoneField();
        closePhoneCountryPanel();
      });
    });
  }

  function openPhoneCountryPanel() {
    if (!phoneCountryPanel || !phoneCountryButton) {
      return;
    }

    phoneCountryPanel.classList.remove('hidden');
    phoneCountryButton.setAttribute('aria-expanded', 'true');
    renderPhoneCountryResults();
    window.setTimeout(() => {
      phoneCountrySearchInput?.focus();
      phoneCountrySearchInput?.select();
    }, 0);
  }

  function closePhoneCountryPanel() {
    if (!phoneCountryPanel || !phoneCountryButton) {
      return;
    }

    phoneCountryPanel.classList.add('hidden');
    phoneCountryButton.setAttribute('aria-expanded', 'false');
    if (phoneCountrySearchInput) {
      phoneCountrySearchInput.value = '';
    }
    renderPhoneCountryResults();
  }

  function togglePhoneCountryPanel() {
    if (!phoneCountryPanel) {
      return;
    }

    if (phoneCountryPanel.classList.contains('hidden')) {
      openPhoneCountryPanel();
      return;
    }
    closePhoneCountryPanel();
  }

  function initializePhoneCountry(source = 'auto') {
    const preferredCode = source === 'auto'
      ? detectPhoneCountryCode()
      : (phoneCountryCodeInput?.value || detectPhoneCountryCode());
    selectedPhoneCountry = getPhoneCountryByCode(preferredCode);
    updatePhoneCountryUI(selectedPhoneCountry, source);
    renderPhoneCountryResults();
    syncPhoneField();
  }

  function syncPhoneField() {
    if (!phoneInput || !selectedPhoneCountry || !phoneNumberInput) {
      return '';
    }

    const localNumber = normalizePhoneNumber(phoneNumberInput.value);
    const fullPhone = localNumber ? `${selectedPhoneCountry.dial}${localNumber}` : '';
    phoneInput.value = fullPhone;
    return fullPhone;
  }

  function clearPhoneValidation() {
    if (!phoneNumberInput) {
      return;
    }
    phoneNumberInput.setCustomValidity('');
  }

  function validatePhoneField() {
    if (!phoneNumberInput || !selectedPhoneCountry) {
      return true;
    }

    const fullPhone = syncPhoneField();
    const localNumber = normalizePhoneNumber(phoneNumberInput.value);
    let errorMessage = '';

    if (!localNumber) {
      errorMessage = 'Please enter your mobile number.';
    } else if (localNumber.length < 6) {
      errorMessage = 'Please enter a valid mobile number.';
    } else if (!fullPhone.startsWith(selectedPhoneCountry.dial)) {
      errorMessage = 'Please choose a valid country code.';
    }

    phoneNumberInput.setCustomValidity(errorMessage);
    phoneNumberInput.reportValidity();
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

  function getTodayIso() {
    return today.toISOString().slice(0, 10);
  }

  function toDate(dateStr) {
    return new Date(`${dateStr}T00:00:00`);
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
    const parsed = toDate(dateStr);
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
    return toDate(dateStr).getTime() < today.getTime();
  }

  function getDefaultDatesHelpText() {
    return 'Select your check-in and check-out dates.';
  }

  function clearDatesError() {
    if (!datesError) {
      return;
    }
    datesError.textContent = '';
    datesError.classList.add('hidden');
  }

  function showDatesError(message) {
    if (!datesError) {
      return;
    }
    datesError.textContent = message;
    datesError.classList.remove('hidden');
  }

  function updateSelectedDatesUI() {
    if (checkInInput) checkInInput.value = selectedCheckIn || '';
    if (checkOutInput) checkOutInput.value = selectedCheckOut || '';

    if (!mobileDateSummary) {
      return;
    }

    if (selectedCheckIn && selectedCheckOut) {
      mobileDateSummary.textContent = `${formatSummaryDate(selectedCheckIn)} → ${formatSummaryDate(selectedCheckOut)}`;
      return;
    }

    if (selectedCheckIn) {
      mobileDateSummary.textContent = `${formatSummaryDate(selectedCheckIn)} → Select check-out`;
      return;
    }

    mobileDateSummary.textContent = getDefaultDatesHelpText();
  }

  function resetPricingSummary() {
    pricingState = null;
    priceCheckIn.textContent = '-';
    priceCheckOut.textContent = '-';
    priceNights.textContent = '-';
    priceRooms.textContent = '-';
    priceDefault.textContent = 'Default price: -';
    priceTotal.textContent = '-';
    priceBreakdown.innerHTML = '<p class="text-white/55">Select valid dates to load the price breakdown.</p>';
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
    priceCheckIn.textContent = checkInInput.value;
    priceCheckOut.textContent = checkOutInput.value;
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
    successDates.textContent = `${checkInInput.value} to ${checkOutInput.value}`;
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
    const start = toDate(startStr);
    const end = toDate(endStr);
    return blockedRanges.some((range) => start < range.end && end > range.start);
  }

  function rangeContainsUnavailableDate(startStr, endStr) {
    if (!startStr || !endStr || endStr <= startStr) {
      return false;
    }
    const cursor = toDate(startStr);
    const end = toDate(endStr);

    while (cursor < end) {
      const cursorIso = cursor.toISOString().slice(0, 10);
      if (unavailableDates.has(cursorIso)) {
        return true;
      }
      cursor.setDate(cursor.getDate() + 1);
    }
    return false;
  }

  function syncCalendarCursorToSelection() {
    const anchorDate = selectedCheckIn ? toDate(selectedCheckIn) : new Date(today);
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

    if (isDisabled) classes.push('is-disabled');
    if (isUnavailable) classes.push('is-unavailable');
    if (selectedCheckIn === cell.dateStr) classes.push('is-start');
    if (selectedCheckOut === cell.dateStr) classes.push('is-end');
    if (selectedCheckIn && selectedCheckOut && cell.dateStr > selectedCheckIn && cell.dateStr < selectedCheckOut) {
      classes.push('is-in-range');
    }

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

  function clearSelectedDates(message = getDefaultDatesHelpText()) {
    selectedCheckIn = null;
    selectedCheckOut = null;
    result.textContent = '';
    priceError.textContent = '';
    clearDatesError();
    resetPricingSummary();
    updateSelectedDatesUI();
    renderInlineBookingCalendar();
    if (mobileDateSummary) {
      mobileDateSummary.textContent = message;
    }
  }

  async function handleCalendarDateTap(dateStr) {
    if (!dateStr || isPastDate(dateStr)) {
      return;
    }

    if (!selectedCheckIn || selectedCheckOut) {
      if (unavailableDates.has(dateStr)) {
        showDatesError('This date is not available.');
        return;
      }
      selectedCheckIn = dateStr;
      selectedCheckOut = null;
      clearDatesError();
    } else if (dateStr === selectedCheckIn) {
      clearSelectedDates();
      return;
    } else if (dateStr < selectedCheckIn) {
      if (unavailableDates.has(dateStr)) {
        showDatesError('This date is not available.');
        return;
      }
      selectedCheckIn = dateStr;
      selectedCheckOut = null;
      clearDatesError();
    } else {
      if (rangeContainsUnavailableDate(selectedCheckIn, dateStr) || selectionOverlapsBlocked(selectedCheckIn, dateStr)) {
        showDatesError('This period includes unavailable dates.');
        return;
      }
      selectedCheckOut = dateStr;
      clearDatesError();
    }

    result.textContent = '';
    priceError.textContent = '';
    resetPricingSummary();
    updateSelectedDatesUI();
    renderInlineBookingCalendar();

    if (currentStep >= 3 && selectedCheckIn && selectedCheckOut) {
      await loadPricing(true);
    }
  }

  function extractBlockedRanges(events) {
    return (events || [])
      .filter((event) => event.extendedProps && event.extendedProps.blocks)
      .map((event) => ({ start: toDate(event.start), end: toDate(event.end) }));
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
    if (!checkInInput.value || !checkOutInput.value) {
      resetPricingSummary();
      priceError.textContent = 'Please choose your check-in and check-out dates first.';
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

      if (selectedCheckIn && !selectedCheckOut && unavailableDates.has(selectedCheckIn)) {
        clearSelectedDates();
        showDatesError('This date is no longer available. Please choose another date.');
        return;
      }

      if (
        selectedCheckIn
        && selectedCheckOut
        && (rangeContainsUnavailableDate(selectedCheckIn, selectedCheckOut) || selectionOverlapsBlocked(selectedCheckIn, selectedCheckOut))
      ) {
        clearSelectedDates();
        showDatesError('This period includes unavailable dates. Please choose another period.');
      } else {
        clearDatesError();
        renderInlineBookingCalendar();
      }
    } catch (error) {
      showDatesError('Unable to load live availability right now.');
      renderInlineBookingCalendar();
    }

    if (currentStep >= 3 && checkInInput.value && checkOutInput.value) {
      await loadPricing(true);
    }
  }

  function validateDatesStep() {
    if (!selectedCheckIn || !selectedCheckOut) {
      showDatesError('Please select your check-in and check-out dates.');
      return false;
    }

    if (selectedCheckOut <= selectedCheckIn) {
      showDatesError('Check-out must be after check-in.');
      return false;
    }

    if (rangeContainsUnavailableDate(selectedCheckIn, selectedCheckOut) || selectionOverlapsBlocked(selectedCheckIn, selectedCheckOut)) {
      showDatesError('This period includes unavailable dates.');
      return false;
    }

    clearDatesError();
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
    closePhoneCountryPanel();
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
    selectedCheckIn = null;
    selectedCheckOut = null;
    clearDatesError();
    resetPricingSummary();
    updateSelectedDatesUI();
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
    closePhoneCountryPanel();
    initializePhoneCountry('auto');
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

  phoneCountryButton?.addEventListener('click', () => {
    togglePhoneCountryPanel();
  });

  phoneCountrySearchInput?.addEventListener('input', () => {
    renderPhoneCountryResults();
  });

  phoneNumberInput?.addEventListener('input', () => {
    clearPhoneValidation();
    syncPhoneField();
  });

  phoneNumberInput?.addEventListener('blur', () => {
    const normalizedNumber = normalizePhoneNumber(phoneNumberInput.value);
    if (normalizedNumber) {
      phoneNumberInput.value = normalizedNumber;
    }
    syncPhoneField();
  });

  document.addEventListener('click', (event) => {
    if (
      phoneCountryPanel
      && !phoneCountryPanel.classList.contains('hidden')
      && !phoneCountryPanel.contains(event.target)
      && !phoneCountryButton?.contains(event.target)
    ) {
      closePhoneCountryPanel();
    }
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
    if (event.key === 'Escape' && phoneCountryPanel && !phoneCountryPanel.classList.contains('hidden')) {
      closePhoneCountryPanel();
      phoneCountryButton?.focus();
      return;
    }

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
  initializePhoneCountry('auto');
  syncPhoneField();
  updateSelectedDatesUI();
  resetPricingSummary();
  clearDatesError();
  updatePaymentCards();
  renderInlineBookingCalendar();
  updateProgress();
}
