
function getCsrfToken() {
  const match = document.cookie.match(/csrftoken=([^;]+)/);
  return match ? match[1] : '';
}

document.addEventListener('DOMContentLoaded', () => {
  initHeroSlider();
  initBookingModal();
  initReadonlyCalendars();
});

function initHeroSlider() {
  const slides = document.querySelectorAll('.js-hero-slide');
  const dots = document.querySelectorAll('.hero-dot');
  if (!slides.length) return;
  let current = 0;

  function activate(index) {
    slides.forEach((slide, idx) => slide.classList.toggle('hidden', idx !== index));
    dots.forEach((dot, idx) => {
      dot.classList.toggle('bg-limeglow', idx === index);
      dot.classList.toggle('bg-white/20', idx !== index);
    });
    current = index;
  }

  dots.forEach((dot) => {
    dot.addEventListener('click', () => activate(Number(dot.dataset.dotIndex)));
  });

  setInterval(() => activate((current + 1) % slides.length), 5000);
}

function initBookingModal() {
  const modal = document.getElementById('booking-modal');
  const form = document.getElementById('booking-form');
  if (!modal || !form) return;

  const checkInInput = form.querySelector('[name="check_in"]');
  const checkOutInput = form.querySelector('[name="check_out"]');
  const roomsInput = form.querySelector('[name="rooms_count"]');
  const guestsInput = form.querySelector('[name="guests_count"]');
  const fullNameInput = form.querySelector('[name="full_name"]');
  const phoneInput = form.querySelector('[name="phone"]');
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
  const footer = form.querySelector('footer');
  const backButton = document.getElementById('booking-back-button');
  const nextButton = document.getElementById('booking-next-button');
  const submitButton = document.getElementById('booking-submit-button');
  const stayError = document.getElementById('booking-stay-error');
  const datesHelp = document.getElementById('booking-dates-help');
  const priceError = document.getElementById('booking-price-error');
  const result = document.getElementById('booking-result');
  const checkInDisplay = document.getElementById('booking-check-in-display');
  const checkOutDisplay = document.getElementById('booking-check-out-display');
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
  let availabilityCalendar = null;
  let blockedRanges = [];
  let currentStep = 1;
  let pricingState = null;
  let submitPending = false;

  const stepMeta = {
    1: { title: 'Tell us about your stay', mobile: 'Step 1 of 4', short: 'Stay', progress: 25 },
    2: { title: 'Choose your dates', mobile: 'Step 2 of 4', short: 'Dates', progress: 50 },
    3: { title: 'Review your price', mobile: 'Step 3 of 4', short: 'Price', progress: 75 },
    4: { title: 'Your contact details', mobile: 'Step 4 of 4', short: 'Contact', progress: 100 },
    5: { title: 'Request sent', mobile: 'Request sent', short: 'Done', progress: 100 }
  };

  function lockPageScroll(isLocked) {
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

  function updateDateDisplays() {
    checkInDisplay.textContent = checkInInput.value || 'Not selected';
    checkOutDisplay.textContent = checkOutInput.value || 'Not selected';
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
    const start = new Date(startStr);
    const end = new Date(endStr);
    return blockedRanges.some((range) => start < range.end && end > range.start);
  }

  function clearSelectedDates(message = 'Please select available dates.') {
    checkInInput.value = '';
    checkOutInput.value = '';
    updateDateDisplays();
    resetPricingSummary();
    if (availabilityCalendar) {
      availabilityCalendar.unselect();
    }
    datesHelp.textContent = message;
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

  function openModal() {
    modal.classList.remove('pointer-events-none', 'opacity-0');
    modal.classList.add('opacity-100');
    lockPageScroll(true);
    if (currentStep === 5) {
      resetFlow();
    }
    initCalendar();
    fetchAvailability();
  }

  function closeModal() {
    modal.classList.add('pointer-events-none', 'opacity-0');
    modal.classList.remove('opacity-100');
    lockPageScroll(false);
    if (currentStep === 5) {
      window.setTimeout(() => {
        resetFlow();
      }, 200);
    }
  }

  function initCalendar() {
    const calendarEl = document.getElementById('booking-calendar');
    if (!calendarEl || availabilityCalendar) return;
    availabilityCalendar = new FullCalendar.Calendar(calendarEl, {
      initialView: 'dayGridMonth',
      headerToolbar: {
        left: 'prev',
        center: 'title',
        right: 'next'
      },
      selectable: true,
      fixedWeekCount: false,
      showNonCurrentDates: false,
      height: '100%',
      selectAllow: (selectionInfo) => !selectionOverlapsBlocked(selectionInfo.startStr, selectionInfo.endStr),
      select: (selectionInfo) => {
        checkInInput.value = selectionInfo.startStr;
        checkOutInput.value = selectionInfo.endStr;
        updateDateDisplays();
        datesHelp.textContent = 'Dates selected. Continue to review the price.';
        result.textContent = '';
        if (currentStep >= 3) {
          loadPricing(true);
        }
      },
      events: []
    });
    availabilityCalendar.render();
    window.addEventListener('resize', () => {
      if (!modal.classList.contains('pointer-events-none')) {
        availabilityCalendar.updateSize();
      }
    });
  }

  function updateProgress() {
    const meta = stepMeta[currentStep];
    title.textContent = meta.title;
    mobileStepLabel.textContent = meta.mobile;
    mobileStepShort.textContent = meta.short;
    mobileProgress.style.width = `${meta.progress}%`;
    steps.forEach((stepElement, index) => {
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
    });
    backButton.classList.toggle('invisible', currentStep === 1 || currentStep === 5);
    nextButton.classList.toggle('hidden', currentStep >= 4);
    submitButton.classList.toggle('hidden', currentStep !== 4);
    footer.classList.toggle('hidden', currentStep === 5);
    if (currentStep === 2) {
      requestAnimationFrame(() => {
        availabilityCalendar?.updateSize();
      });
    }
  }

  async function fetchAvailability() {
    syncStayCounts();
    const roomsCount = Number(roomsInput.value || 1);
    try {
      const response = await fetch(`/api/availability/?rooms_count=${encodeURIComponent(roomsCount)}`);
      const data = await response.json();
      blockedRanges = (data.events || [])
        .filter((event) => event.extendedProps && event.extendedProps.blocks)
        .map((event) => ({ start: new Date(event.start), end: new Date(event.end) }));
      if (availabilityCalendar) {
        availabilityCalendar.removeAllEvents();
        availabilityCalendar.addEventSource(data.events || []);
      }
      if (selectionOverlapsBlocked(checkInInput.value, checkOutInput.value)) {
        clearSelectedDates('Selected dates are no longer available for this rooms count.');
      } else {
        datesHelp.textContent = 'Red dates are full for the selected rooms count.';
      }
    } catch (error) {
      datesHelp.textContent = 'Unable to load live availability right now.';
    }
    if (currentStep >= 3 && checkInInput.value && checkOutInput.value) {
      await loadPricing(true);
    }
  }

  function validateStep(stepNumber) {
    syncStayCounts();
    stayError.textContent = '';
    priceError.textContent = '';

    if (stepNumber === 1) {
      if (Number(roomsInput.value) < 1) {
        stayError.textContent = 'Please select at least 1 room.';
        return false;
      }
      if (Number(roomsInput.value) > totalRooms) {
        stayError.textContent = `You can request up to ${totalRooms} rooms.`;
        return false;
      }
      if (Number(guestsInput.value) < 1) {
        stayError.textContent = 'Please select at least 1 guest.';
        return false;
      }
      return true;
    }

    if (stepNumber === 2) {
      if (!checkInInput.value || !checkOutInput.value) {
        datesHelp.textContent = 'Please select your dates before continuing.';
        return false;
      }
      if (selectionOverlapsBlocked(checkInInput.value, checkOutInput.value)) {
        clearSelectedDates('Selected dates are no longer available. Please choose another period.');
        return false;
      }
      return true;
    }

    if (stepNumber === 3) {
      if (!pricingState) {
        priceError.textContent = 'Please load the booking price before continuing.';
        return false;
      }
      return true;
    }

    if (stepNumber === 4) {
      const requiredFields = [fullNameInput, phoneInput];
      const areFieldsValid = requiredFields.every((field) => field.reportValidity());
      return areFieldsValid && Boolean(getSelectedPaymentMethod());
    }

    return true;
  }

  async function goToStep(stepNumber) {
    if (stepNumber === 3) {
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
    stayError.textContent = '';
    datesHelp.textContent = 'Red dates are full for the selected rooms count.';
    updateDateDisplays();
    resetPricingSummary();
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
    if (availabilityCalendar) {
      availabilityCalendar.unselect();
    }
    updateProgress();
  }

  document.querySelectorAll('.js-open-booking').forEach((button) => {
    button.addEventListener('click', () => openModal());
  });
  modal.querySelectorAll('[data-booking-close]').forEach((element) => element.addEventListener('click', closeModal));

  document.querySelectorAll('[data-stepper-button]').forEach((button) => {
    button.addEventListener('click', async () => {
      const targetName = button.dataset.stepperTarget;
      const delta = Number(button.dataset.stepperDelta || 0);
      const target = form.querySelector(`[name="${targetName}"]`);
      if (!target) {
        return;
      }
      const maxValue = targetName === 'rooms_count' ? totalRooms : null;
      target.value = String(clampValue(Number(target.value || 0) + delta, 1, maxValue));
      if (targetName === 'rooms_count') {
        await fetchAvailability();
      }
    });
  });

  roomsInput.addEventListener('input', async () => {
    await fetchAvailability();
  });
  guestsInput.addEventListener('input', () => {
    syncStayCounts();
  });
  paymentMethodInputs.forEach((input) => {
    input.addEventListener('change', updatePaymentCards);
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
    if (submitPending || currentStep !== 4) {
      return;
    }
    if (!validateStep(4)) {
      return;
    }
    const priceLoaded = await loadPricing(true);
    if (!priceLoaded) {
      await goToStep(3);
      return;
    }

    submitPending = true;
    submitButton.disabled = true;
    submitButton.textContent = 'Sending...';
    result.textContent = '';

    const response = await fetch(form.action, {
      method: 'POST',
      headers: { 'X-CSRFToken': getCsrfToken() },
      body: new FormData(form),
    });
    const data = await response.json();
    if (response.ok && data.success) {
      submitPending = false;
      submitButton.disabled = false;
      submitButton.textContent = 'Submit request';
      renderSuccess(data);
      currentStep = 5;
      updateProgress();
      await fetchAvailability();
    } else {
      submitPending = false;
      submitButton.disabled = false;
      submitButton.textContent = 'Submit request';
      const messages = [];
      Object.values(data.errors || {}).forEach((items) => {
        items.forEach((item) => {
          messages.push(item.message || item);
        });
      });
      result.textContent = messages[0] || 'Unable to submit booking. Please review the form.';
    }
  });

  updateDateDisplays();
  resetPricingSummary();
  updatePaymentCards();
  updateProgress();
}

function initReadonlyCalendars() {
  document.querySelectorAll('.js-readonly-room-calendar').forEach(async (element) => {
    const response = await fetch(`/api/availability/?rooms_count=1`);
    const data = await response.json();
    const calendar = new FullCalendar.Calendar(element, {
      initialView: 'dayGridMonth',
      height: 'auto',
      events: data.events || []
    });
    calendar.render();
  });
}
