
from django.urls import path

from bookings.views import api_availability, api_booking_create, api_price

app_name = 'bookings'

urlpatterns = [
    path('api/availability/', api_availability, name='api_availability'),
    path('api/price/', api_price, name='api_price'),
    path('api/bookings/create/', api_booking_create, name='api_create'),
]
