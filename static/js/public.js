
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
