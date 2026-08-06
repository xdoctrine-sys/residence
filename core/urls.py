
from django.urls import path

from core import views

app_name = 'core'

urlpatterns = [
    path('', views.home, name='home'),
    path('contact/', views.contact, name='contact'),
    path('terms-and-rules/', views.public_terms_and_rules, name='public_terms_and_rules'),
]
