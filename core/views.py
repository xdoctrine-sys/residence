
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


def public_terms_and_rules(request):
    from django.urls import reverse
    site = SiteSettings.load()
    try:
        canonical = request.build_absolute_uri(reverse('core:public_terms_and_rules'))
    except Exception:
        canonical = ''
    return render(request, 'public/terms_and_rules.html', {
        'site_settings': site,
        'canonical_url': canonical,
        'meta_title': f'الشروط والقوانين · Terms and Rules | {site.residence_name or site.site_name or ""}'.strip(' |'),
        'meta_description': 'الشروط والقوانين العامة للحجز في الاستراحة. / Official terms and rules for bookings: deposits, noise, pool, smoking, pets, security deposit.',
    })


def robots_txt(request):
    sitemap_url = request.build_absolute_uri(reverse('django.contrib.sitemaps.views.sitemap'))
    content = f'User-agent: *\nAllow: /\nSitemap: {sitemap_url}\n'
    return HttpResponse(content, content_type='text/plain')
