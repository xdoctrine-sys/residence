
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.templatetags.static import static

from core.models import SiteSettings


def manifest(request):
    site = SiteSettings.load()
    return JsonResponse({
        'name': f'{site.site_name} Dashboard',
        'short_name': 'Residence CP',
        'description': 'Luxury residence owner dashboard',
        'start_url': '/dashboard/',
        'display': 'standalone',
        'background_color': '#050816',
        'theme_color': '#84cc16',
        'icons': [
            {'src': static('pwa/icon-192.png'), 'sizes': '192x192', 'type': 'image/png'},
            {'src': static('pwa/icon-512.png'), 'sizes': '512x512', 'type': 'image/png'},
        ],
    })


def service_worker(request):
    content = """
const CACHE_NAME = 'residence-dashboard-v1';
const OFFLINE_URL = '/pwa/offline/';
self.addEventListener('install', (event) => {
  event.waitUntil(caches.open(CACHE_NAME).then((cache) => cache.addAll([OFFLINE_URL])));
  self.skipWaiting();
});
self.addEventListener('activate', (event) => {
  event.waitUntil(self.clients.claim());
});
self.addEventListener('fetch', (event) => {
  if (event.request.method !== 'GET') return;
  event.respondWith(fetch(event.request).catch(() => caches.match(event.request).then((resp) => resp || caches.match(OFFLINE_URL))));
});
self.addEventListener('push', (event) => {
  if (!event.data) return;
  const data = event.data.json();
  event.waitUntil(self.registration.showNotification(data.title, {
    body: data.body,
    icon: '/static/pwa/icon-192.png',
    badge: '/static/pwa/icon-192.png',
    data: { url: data.url || '/dashboard/' }
  }));
});
self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  event.waitUntil(clients.openWindow((event.notification.data && event.notification.data.url) || '/dashboard/'));
});
"""
    return HttpResponse(content, content_type='application/javascript')


def offline(request):
    return render(request, 'pwa/offline.html')
