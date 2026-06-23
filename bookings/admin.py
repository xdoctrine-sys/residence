
from django.contrib import admin

from bookings.models import BlockedDate, Booking, SpecialPrice


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = (
        'full_name',
        'rooms_count',
        'check_in',
        'check_out',
        'payment_method',
        'payment_status',
        'status',
        'total_price',
        'created_at',
    )
    list_filter = ('status', 'payment_method', 'payment_status')
    search_fields = ('full_name', 'phone', 'email')


admin.site.register(BlockedDate)


@admin.register(SpecialPrice)
class SpecialPriceAdmin(admin.ModelAdmin):
    list_display = ('name', 'start_date', 'end_date', 'price_per_night', 'is_active', 'updated_at')
    list_filter = ('is_active',)
    search_fields = ('name', 'notes')
