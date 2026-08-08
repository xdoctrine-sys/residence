
from django.urls import path

from dashboard import views

app_name = 'dashboard'

urlpatterns = [
    path('', views.home, name='home'),
    path('finance/', views.finance_overview, name='finance'),
    path('finance/expenses/', views.finance_expenses, name='finance_expenses'),
    path('finance/expenses/<int:pk>/edit/', views.finance_expenses, name='finance_expense_edit'),
    path('finance/expenses/<int:pk>/delete/', views.finance_expense_delete, name='finance_expense_delete'),
    path('finance/treasury/', views.finance_treasury, name='finance_treasury'),
    path('finance/treasury/<int:pk>/edit/', views.finance_treasury, name='finance_treasury_edit'),
    path('finance/treasury/<int:pk>/delete/', views.finance_treasury_delete, name='finance_treasury_delete'),
    path('bookings/', views.bookings_list, name='bookings_list'),
    path('bookings/add/', views.booking_manual_create, name='booking_add'),
    path('bookings/<int:pk>/', views.booking_detail, name='booking_detail'),
    path('bookings/<int:pk>/edit/', views.booking_edit, name='booking_edit'),
    path('bookings/<int:pk>/complete/', views.booking_complete, name='booking_complete'),
    path('bookings/<int:booking_id>/invoice/', views.booking_invoice_preview, name='booking_invoice_preview'),
    path('bookings/<int:booking_id>/invoice/inline.pdf', views.booking_invoice_inline, name='booking_invoice_inline'),
    path('bookings/<int:booking_id>/invoice/download.pdf', views.booking_invoice_download, name='booking_invoice_download'),
    path('bookings/<int:booking_id>/invoice.pdf', views.booking_invoice_pdf, name='booking_invoice_pdf'),
    path('calendar/', views.calendar_view, name='calendar'),
    path('prices/', views.prices_list, name='prices'),
    path('prices/<int:pk>/edit/', views.price_edit, name='price_edit'),
    path('prices/<int:pk>/toggle/', views.price_toggle, name='price_toggle'),
    path('prices/<int:pk>/delete/', views.price_delete, name='price_delete'),
    path('slides/', views.slides_list, name='slides_list'),
    path('slides/add/', views.slide_form, name='slide_add'),
    path('slides/<int:pk>/edit/', views.slide_form, name='slide_edit'),
    path('slides/<int:pk>/delete/', views.slide_delete, name='slide_delete'),
    path('slides/reorder/', views.slides_reorder_api, name='slides_reorder'),
    path('settings/', views.settings_view, name='settings'),
    path('settings/notifications/', views.notification_settings_view, name='notification_settings'),
    path('api/calendar/', views.calendar_api, name='api_calendar'),
    path('api/calendar/short-data/', views.calendar_short_data_api, name='api_calendar_short_data'),
    path('api/bookings/<int:pk>/confirm/', views.booking_confirm_api, name='api_booking_confirm'),
    path('api/bookings/<int:pk>/cancel/', views.booking_cancel_api, name='api_booking_cancel'),
    path('api/blocked-dates/create/', views.blocked_date_create_api, name='api_blocked_date_create'),
    path('api/prices/create/', views.special_price_create_api, name='api_price_create'),
    path('api/notifications/pending-bookings/', views.pending_bookings_notifications_api, name='api_pending_bookings_notifications'),
    path('api/notifications/acknowledge/', views.notifications_acknowledge_api, name='api_notifications_acknowledge'),
    path('api/webpush/subscribe/', views.webpush_subscribe_api, name='api_webpush_subscribe'),
    path('api/notifications/firebase-token/', views.firebase_token_register_api, name='api_firebase_token_register'),
    path('blocked-dates/<int:pk>/delete/', views.blocked_date_delete, name='blocked_date_delete'),
]
