
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import reverse_lazy

from accounts.forms import DashboardAuthenticationForm


class DashboardLoginView(LoginView):
    template_name = 'dashboard/login.html'
    redirect_authenticated_user = True
    authentication_form = DashboardAuthenticationForm


class DashboardLogoutView(LoginRequiredMixin, LogoutView):
    login_url = reverse_lazy('accounts:login')
    next_page = reverse_lazy('core:home')
