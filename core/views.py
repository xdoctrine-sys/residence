
from django.http import HttpResponse
from django.shortcuts import render
from django.urls import reverse

from bookings.forms import BookingRequestForm
from core.models import SiteSettings
from media_gallery.models import HomeSlide


def home(request):
    site = SiteSettings.load()
    slides = HomeSlide.objects.filter(is_active=True).order_by('sort_order', 'id')
    context = {
        'slides': slides,
        'booking_form': BookingRequestForm(),
        'meta_title': site.seo_meta_title or 'Luxury Residence Booking',
        'meta_description': site.seo_meta_description or 'Book premium rooms in a modern luxury residence.',
    }
    return render(request, 'core/home.html', context)


def contact(request):
    site = SiteSettings.load()
    return render(request, 'core/contact.html', {
        'meta_title': f'Contact | {site.residence_name}',
        'meta_description': site.seo_meta_description or site.hero_subtitle,
    })


def robots_txt(request):
    sitemap_url = request.build_absolute_uri(reverse('django.contrib.sitemaps.views.sitemap'))
    content = f'User-agent: *\nAllow: /\nSitemap: {sitemap_url}\n'
    return HttpResponse(content, content_type='text/plain')
