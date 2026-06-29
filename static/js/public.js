
function getCsrfToken() {
  const match = document.cookie.match(/csrftoken=([^;]+)/);
  return match ? match[1] : '';
}

document.addEventListener('DOMContentLoaded', () => {
  initHeroSlider();
  preventMobileZoom();
  if (typeof initBookingModal === 'function') {
    initBookingModal();
  }
  initReadonlyCalendars();
});

function preventMobileZoom() {
  if (!window.matchMedia('(max-width: 640px)').matches) {
    return;
  }

  let lastTouchEnd = 0;

  document.addEventListener('touchend', (event) => {
    const now = Date.now();
    if (now - lastTouchEnd <= 300) {
      event.preventDefault();
    }
    lastTouchEnd = now;
  }, { passive: false });

  ['gesturestart', 'gesturechange', 'gestureend'].forEach((eventName) => {
    document.addEventListener(eventName, (event) => {
      event.preventDefault();
    }, { passive: false });
  });
}

function initHeroSlider() {
  const sliderRoot = document.querySelector('[data-hero-slider]');
  const slides = document.querySelectorAll('.js-hero-slide');
  const dots = document.querySelectorAll('.hero-dot');
  const prevButton = sliderRoot?.querySelector('[data-hero-prev]');
  const nextButton = sliderRoot?.querySelector('[data-hero-next]');
  if (!slides.length || !sliderRoot) return;

  let current = 0;
  let autoplayId = null;
  let touchStartX = 0;
  let touchStartY = 0;
  let touchDeltaX = 0;
  let swipeLocked = false;
  let swipeDirection = null;

  function setSlideTransition(enabled) {
    slides.forEach((slide) => {
      slide.style.transition = enabled
        ? 'transform 320ms cubic-bezier(0.22, 1, 0.36, 1), opacity 320ms ease'
        : 'none';
    });
  }

  function renderSlides(offsetPx = 0) {
    slides.forEach((slide, idx) => {
      const delta = idx - current;
      slide.classList.remove('hidden');
      slide.style.transform = `translate3d(calc(${delta * 100}% + ${offsetPx}px), 0, 0)`;
      slide.style.opacity = Math.abs(delta) <= 1 ? '1' : '0';
      slide.style.visibility = Math.abs(delta) <= 1 ? 'visible' : 'hidden';
      slide.style.zIndex = idx === current ? '2' : '1';
    });

    dots.forEach((dot, idx) => {
      dot.classList.toggle('ring-2', idx === current);
      dot.classList.toggle('ring-limeglow', idx === current);
      dot.classList.toggle('ring-offset-2', idx === current);
      dot.classList.toggle('ring-offset-transparent', idx === current);
      dot.classList.toggle('opacity-100', idx === current);
      dot.classList.toggle('opacity-70', idx !== current);
      dot.classList.toggle('border-white/35', idx === current);
      dot.classList.toggle('border-white/15', idx !== current);
    });
  }

  function stopAutoplay() {
    if (autoplayId) {
      window.clearInterval(autoplayId);
      autoplayId = null;
    }
  }

  function startAutoplay() {
    stopAutoplay();
    autoplayId = window.setInterval(() => {
      activate((current + 1) % slides.length);
    }, 5000);
  }

  function activate(index) {
    current = (index + slides.length) % slides.length;
    setSlideTransition(true);
    renderSlides(0);
    startAutoplay();
  }

  dots.forEach((dot) => {
    dot.addEventListener('click', () => activate(Number(dot.dataset.dotIndex)));
  });

  prevButton?.addEventListener('click', () => {
    activate(current - 1);
  });

  nextButton?.addEventListener('click', () => {
    activate(current + 1);
  });

  sliderRoot.style.touchAction = 'pan-y';
  setSlideTransition(true);
  renderSlides(0);
  startAutoplay();

  sliderRoot.addEventListener('touchstart', (event) => {
    if (event.touches.length !== 1 || slides.length < 2) {
      swipeLocked = false;
      swipeDirection = null;
      return;
    }

    stopAutoplay();
    touchStartX = event.touches[0].clientX;
    touchStartY = event.touches[0].clientY;
    touchDeltaX = 0;
    swipeLocked = true;
    swipeDirection = null;
    setSlideTransition(false);
  }, { passive: true });

  sliderRoot.addEventListener('touchmove', (event) => {
    if (!swipeLocked || event.touches.length !== 1) {
      return;
    }

    const currentTouch = event.touches[0];
    const deltaX = currentTouch.clientX - touchStartX;
    const deltaY = currentTouch.clientY - touchStartY;

    if (!swipeDirection) {
      if (Math.abs(deltaX) < 8 && Math.abs(deltaY) < 8) {
        return;
      }
      swipeDirection = Math.abs(deltaX) > Math.abs(deltaY) ? 'horizontal' : 'vertical';
    }

    if (swipeDirection !== 'horizontal') {
      swipeLocked = false;
      setSlideTransition(true);
      renderSlides(0);
      startAutoplay();
      return;
    }

    touchDeltaX = deltaX;
    event.preventDefault();
    renderSlides(deltaX);
  }, { passive: false });

  sliderRoot.addEventListener('touchend', () => {
    if (!swipeDirection || swipeDirection !== 'horizontal') {
      swipeLocked = false;
      swipeDirection = null;
      startAutoplay();
      return;
    }

    const swipeThreshold = Math.min(window.innerWidth * 0.18, 90);
    setSlideTransition(true);

    if (Math.abs(touchDeltaX) > swipeThreshold) {
      current = touchDeltaX < 0
        ? (current + 1) % slides.length
        : (current - 1 + slides.length) % slides.length;
    }

    renderSlides(0);
    swipeLocked = false;
    swipeDirection = null;
    touchDeltaX = 0;
    startAutoplay();
  });

  sliderRoot.addEventListener('touchcancel', () => {
    setSlideTransition(true);
    renderSlides(0);
    swipeLocked = false;
    swipeDirection = null;
    touchDeltaX = 0;
    startAutoplay();
  });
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
