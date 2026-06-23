self.addEventListener('install', () => {
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(self.clients.claim());
});

self.addEventListener('push', (event) => {
  if (!event.data) {
    return;
  }
  let payload = {};
  try {
    payload = event.data.json();
  } catch (error) {
    payload = {
      title: 'New Booking Request',
      body: event.data.text(),
    };
  }
  const title = payload.title || 'New Booking Request';
  const options = {
    body: payload.body || 'A new booking needs attention.',
    data: {
      url: payload.url || '/dashboard/bookings/',
    },
  };
  event.waitUntil(self.registration.showNotification(title, options));
});

self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  const targetUrl = (event.notification.data && event.notification.data.url) || '/dashboard/bookings/';
  event.waitUntil(clients.openWindow(targetUrl));
});
