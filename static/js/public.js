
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
    if (document.body.classList.contains('gallery-open') || event.target.closest('#fullscreenGallery')) {
      return;
    }
    const now = Date.now();
    if (now - lastTouchEnd <= 300) {
      event.preventDefault();
    }
    lastTouchEnd = now;
  }, { passive: false });

  ['gesturestart', 'gesturechange', 'gestureend'].forEach((eventName) => {
    document.addEventListener(eventName, (event) => {
      if (document.body.classList.contains('gallery-open') || event.target.closest('#fullscreenGallery')) {
        return;
      }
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
  const fullscreenGallery = document.getElementById('fullscreenGallery');
  const fullscreenGalleryImage = document.getElementById('fullscreenGalleryImage');
  const fullscreenGalleryStage = fullscreenGallery?.querySelector('[data-gallery-stage]');
  const fullscreenCloseButton = fullscreenGallery?.querySelector('[data-gallery-close]');
  const fullscreenPrevButton = fullscreenGallery?.querySelector('[data-gallery-prev]');
  const fullscreenNextButton = fullscreenGallery?.querySelector('[data-gallery-next]');
  if (!slides.length || !sliderRoot) return;

  let current = 0;
  let autoplayId = null;
  const isTouchLike = window.matchMedia('(max-width: 1024px)').matches || 'ontouchstart' in window;
  let autoplayDisabledByUser = false;
  let touchStartX = 0;
  let touchStartY = 0;
  let touchDeltaX = 0;
  let swipeLocked = false;
  let swipeDirection = null;
  const galleryItems = Array.from(slides)
    .map((slide, index) => {
      if (!slide.dataset.gallerySrc) {
        return null;
      }
      return {
        slideIndex: index,
        src: slide.dataset.gallerySrc,
        alt: slide.dataset.galleryAlt || '',
      };
    })
    .filter(Boolean);
  let galleryIndex = 0;
  let galleryScale = 1;
  let lastGalleryTapAt = 0;
  let galleryPinchDistance = 0;
  let galleryPinchStartScale = 1;
  let gallerySwipeStartX = 0;
  let gallerySwipeDeltaX = 0;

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
      dot.classList.toggle('is-active', idx === current);
      dot.classList.toggle('opacity-100', idx === current);
      dot.classList.toggle('opacity-70', idx !== current);
    });

    syncActiveSlideMedia();
  }

  function syncActiveSlideMedia() {
    slides.forEach((slide, idx) => {
      const video = slide.querySelector('video');
      if (!video) {
        return;
      }

      if (idx === current) {
        const playPromise = video.play();
        if (playPromise && typeof playPromise.catch === 'function') {
          playPromise.catch(() => {});
        }
        return;
      }

      video.pause();
      try {
        video.currentTime = 0;
      } catch (error) {}
    });
  }

  function stopAutoplay() {
    if (autoplayId) {
      window.clearInterval(autoplayId);
      autoplayId = null;
    }
  }

  function startAutoplay() {
    if (autoplayDisabledByUser) {
      return;
    }
    stopAutoplay();
    autoplayId = window.setInterval(() => {
      activate((current + 1) % slides.length);
    }, 5000);
  }

  function markUserInteracted() {
    if (!isTouchLike) {
      return;
    }
    autoplayDisabledByUser = true;
    stopAutoplay();
  }

  function activate(index) {
    current = (index + slides.length) % slides.length;
    setSlideTransition(true);
    renderSlides(0);
    startAutoplay();
  }

  function getCurrentGalleryItemIndex() {
    const src = slides[current]?.dataset.gallerySrc;
    if (!src) {
      return -1;
    }
    return galleryItems.findIndex((item) => item.src === src && item.slideIndex === current);
  }

  function renderGalleryTransform() {
    if (!fullscreenGalleryImage) {
      return;
    }
    fullscreenGalleryImage.style.transform = `scale(${galleryScale})`;
  }

  function resetGalleryZoom() {
    galleryScale = 1;
    galleryPinchDistance = 0;
    galleryPinchStartScale = 1;
    renderGalleryTransform();
  }

  function showGalleryImage(nextIndex) {
    if (!galleryItems.length || !fullscreenGalleryImage) {
      return;
    }

    galleryIndex = (nextIndex + galleryItems.length) % galleryItems.length;
    const item = galleryItems[galleryIndex];
    fullscreenGalleryImage.src = item.src;
    fullscreenGalleryImage.alt = item.alt;
    resetGalleryZoom();
  }

  function openFullscreenGallery(index) {
    if (!fullscreenGallery || !galleryItems.length) {
      return;
    }

    galleryIndex = (index + galleryItems.length) % galleryItems.length;
    showGalleryImage(galleryIndex);
    fullscreenGallery.hidden = false;
    document.body.classList.add('gallery-open');
    stopAutoplay();
  }

  function closeFullscreenGallery() {
    if (!fullscreenGallery || !fullscreenGalleryImage) {
      return;
    }

    fullscreenGallery.hidden = true;
    fullscreenGalleryImage.src = '';
    fullscreenGalleryImage.alt = '';
    resetGalleryZoom();
    document.body.classList.remove('gallery-open');
    startAutoplay();
  }

  function openGalleryFromCurrentSlide() {
    const nextGalleryIndex = getCurrentGalleryItemIndex();
    if (nextGalleryIndex === -1) {
      return;
    }
    openFullscreenGallery(nextGalleryIndex);
  }

  function getTouchDistance(touches) {
    if (!touches || touches.length < 2) {
      return 0;
    }
    const dx = touches[0].clientX - touches[1].clientX;
    const dy = touches[0].clientY - touches[1].clientY;
    return Math.hypot(dx, dy);
  }

  dots.forEach((dot) => {
    dot.addEventListener('click', () => {
      markUserInteracted();
      activate(Number(dot.dataset.dotIndex));
    });
  });

  prevButton?.addEventListener('click', () => {
    markUserInteracted();
    activate(current - 1);
  });

  nextButton?.addEventListener('click', () => {
    markUserInteracted();
    activate(current + 1);
  });

  slides.forEach((slide, index) => {
    slide.addEventListener('click', (event) => {
      if (event.target.closest('[data-hero-prev], [data-hero-next]')) {
        return;
      }
      if (!slide.dataset.gallerySrc || index !== current) {
        return;
      }
      openGalleryFromCurrentSlide();
    });
  });

  fullscreenCloseButton?.addEventListener('click', closeFullscreenGallery);
  fullscreenPrevButton?.addEventListener('click', () => showGalleryImage(galleryIndex - 1));
  fullscreenNextButton?.addEventListener('click', () => showGalleryImage(galleryIndex + 1));

  fullscreenGallery?.addEventListener('click', (event) => {
    if (event.target === fullscreenGallery) {
      closeFullscreenGallery();
    }
  });

  fullscreenGalleryImage?.addEventListener('dblclick', () => {
    galleryScale = galleryScale === 1 ? 2 : 1;
    renderGalleryTransform();
  });

  fullscreenGalleryStage?.addEventListener('touchstart', (event) => {
    if (event.touches.length === 2) {
      galleryPinchDistance = getTouchDistance(event.touches);
      galleryPinchStartScale = galleryScale;
      return;
    }

    if (event.touches.length === 1) {
      const now = Date.now();
      if (now - lastGalleryTapAt < 280) {
        galleryScale = galleryScale === 1 ? 2 : 1;
        renderGalleryTransform();
      }
      lastGalleryTapAt = now;
      gallerySwipeStartX = event.touches[0].clientX;
      gallerySwipeDeltaX = 0;
    }
  }, { passive: true });

  fullscreenGalleryStage?.addEventListener('touchmove', (event) => {
    if (event.touches.length === 2) {
      const nextDistance = getTouchDistance(event.touches);
      if (!galleryPinchDistance) {
        galleryPinchDistance = nextDistance;
        galleryPinchStartScale = galleryScale;
        return;
      }
      const ratio = nextDistance / galleryPinchDistance;
      galleryScale = Math.min(4, Math.max(1, galleryPinchStartScale * ratio));
      renderGalleryTransform();
      event.preventDefault();
      return;
    }

    if (event.touches.length === 1 && galleryScale === 1) {
      gallerySwipeDeltaX = event.touches[0].clientX - gallerySwipeStartX;
    }
  }, { passive: false });

  fullscreenGalleryStage?.addEventListener('touchend', () => {
    if (galleryScale === 1 && Math.abs(gallerySwipeDeltaX) > 50) {
      showGalleryImage(gallerySwipeDeltaX < 0 ? galleryIndex + 1 : galleryIndex - 1);
    }
    galleryPinchDistance = 0;
    galleryPinchStartScale = galleryScale;
    gallerySwipeDeltaX = 0;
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
      markUserInteracted();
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

  window.addEventListener('keydown', (event) => {
    if (fullscreenGallery?.hidden === false) {
      if (event.key === 'Escape') {
        closeFullscreenGallery();
        return;
      }
      if (event.key === 'ArrowLeft') {
        showGalleryImage(galleryIndex - 1);
        return;
      }
      if (event.key === 'ArrowRight') {
        showGalleryImage(galleryIndex + 1);
      }
    }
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
