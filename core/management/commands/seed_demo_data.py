
from datetime import timedelta
from decimal import Decimal
import io

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.utils import timezone
from PIL import Image, ImageDraw

from bookings.models import BlockedDate, Booking
from core.models import SiteSettings
from media_gallery.models import HomeSlide


class Command(BaseCommand):
    help = 'Seed demo content for the luxury residence booking platform.'

    def handle(self, *args, **options):
        settings = SiteSettings.load()
        settings.residence_name = 'Azure Crest Residence'
        settings.site_name = 'Azure Crest Residence'
        settings.phone = '+212600000000'
        settings.whatsapp_number = '+212600000000'
        settings.email = 'hello@azurecrest.test'
        settings.address = 'Palm Avenue, Premium District, Casablanca'
        settings.google_map_url = 'https://maps.google.com/'
        settings.currency = 'OMR'
        settings.price_per_night = Decimal('1500.00')
        settings.total_rooms = 20
        settings.hero_label = 'PREMIUM RESIDENCE'
        settings.hero_title = 'Your Private Luxury Escape'
        settings.hero_subtitle = 'Book elegant rooms with comfort, privacy, and premium service.'
        settings.save()

        for name in ['superadmin', 'manager', 'staff']:
            Group.objects.get_or_create(name=name)

        User = get_user_model()
        if not User.objects.filter(username='owner').exists():
            owner = User.objects.create_superuser('owner', 'owner@example.com', 'Owner123!')
            owner.is_staff = True
            owner.save()

        if HomeSlide.objects.count() < 3:
            slide_data = [
                ('Your Private Luxury Escape', 'Book elegant rooms with comfort, privacy, and premium service.'),
                ('Luxury Stay Starts Here', 'Immersive design, curated amenities, and effortless booking.'),
                ('Modern Residence, Timeless Comfort', 'Discover a refined stay experience crafted for premium guests.'),
            ]
            for index, (title, subtitle) in enumerate(slide_data, start=1):
                slide, created = HomeSlide.objects.get_or_create(
                    title=title,
                    defaults={
                        'subtitle': subtitle,
                        'sort_order': index,
                        'is_active': True,
                    },
                )
                if created or not slide.image:
                    slide.image.save(f'slide-{index}.png', self.generate_image(f'Slide {index}', (10 * index, 18 * index, 55 + index * 20)))
                    slide.save()

        today = timezone.localdate()
        demo_bookings = [
            ('Amine B.', today + timedelta(days=2), today + timedelta(days=5), 2, Booking.Status.PENDING),
            ('Sarah L.', today + timedelta(days=6), today + timedelta(days=9), 5, Booking.Status.CONFIRMED),
            ('Lucas M.', today + timedelta(days=10), today + timedelta(days=12), 1, Booking.Status.CANCELLED),
            ('Nora K.', today - timedelta(days=6), today - timedelta(days=3), 1, Booking.Status.COMPLETED),
        ]
        for guest_name, check_in, check_out, rooms_count, status in demo_bookings:
            if not Booking.objects.filter(full_name=guest_name, check_in=check_in).exists():
                nights = (check_out - check_in).days
                Booking.objects.create(
                    full_name=guest_name,
                    phone='+212611223344',
                    email='guest@example.com',
                    rooms_count=rooms_count,
                    guests_count=2,
                    check_in=check_in,
                    check_out=check_out,
                    nights_count=nights,
                    price_per_night_snapshot=settings.price_per_night,
                    price_breakdown_snapshot=[],
                    total_price=settings.price_per_night * Decimal(nights) * Decimal(rooms_count),
                    payment_method=Booking.PaymentMethod.CASH,
                    payment_status=Booking.PaymentStatus.UNPAID,
                    status=status,
                )

        BlockedDate.objects.get_or_create(
            start_date=today + timedelta(days=14),
            end_date=today + timedelta(days=17),
            defaults={'reason': 'Private owner usage', 'rooms_count': None},
        )

        self.stdout.write(self.style.SUCCESS('Demo data seeded successfully.'))

    def generate_image(self, label, color):
        img = Image.new('RGB', (1600, 1000), color)
        draw = ImageDraw.Draw(img)
        draw.rectangle((0, 700, 1600, 1000), fill=(0, 0, 0))
        draw.text((80, 770), label, fill=(255, 255, 255))
        buffer = io.BytesIO()
        img.save(buffer, format='PNG')
        return ContentFile(buffer.getvalue())

    def generate_image_file(self, label, name, color):
        file = self.generate_image(label, color)
        file.name = name
        return file
