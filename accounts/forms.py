from django import forms
from django.contrib.auth.forms import AuthenticationForm

from dashboard.form_styles import apply_widget_classes


class DashboardAuthenticationForm(AuthenticationForm):
    username = forms.CharField(label="Username")
    password = forms.CharField(label="Password", widget=forms.PasswordInput())

    def __init__(self, request=None, *args, **kwargs):
        super().__init__(request=request, *args, **kwargs)
        apply_widget_classes(self)
