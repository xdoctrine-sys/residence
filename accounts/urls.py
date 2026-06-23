
from django.urls import path

from accounts.views import DashboardLoginView, DashboardLogoutView

app_name = 'accounts'

urlpatterns = [
    path('dashboard/login/', DashboardLoginView.as_view(), name='login'),
    path('dashboard/logout/', DashboardLogoutView.as_view(), name='logout'),
]
