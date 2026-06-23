
from django.contrib import admin

from core.models import SiteSettings


@admin.register(SiteSettings)
class SiteSettingsAdmin(admin.ModelAdmin):
    list_display = ('residence_name', 'currency', 'price_per_night', 'total_rooms', 'booking_mode', 'updated_at')
