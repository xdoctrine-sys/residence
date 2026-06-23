from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.utils.translation import gettext_lazy as _

from dashboard.form_styles import apply_widget_classes


class DashboardAuthenticationForm(AuthenticationForm):
    username = forms.CharField(
        label="Username",
        widget=forms.TextInput(
            attrs={
                "autocapitalize": "none",
                "autocorrect": "off",
                "spellcheck": "false",
                "autocomplete": "username",
                "inputmode": "text",
            }
        ),
    )
    password = forms.CharField(
        label="Password",
        widget=forms.PasswordInput(
            attrs={
                "autocapitalize": "none",
                "autocorrect": "off",
                "spellcheck": "false",
                "autocomplete": "current-password",
            }
        ),
    )

    def __init__(self, request=None, *args, **kwargs):
        super().__init__(request=request, *args, **kwargs)
        apply_widget_classes(self)

    def clean_username(self):
        username = self.cleaned_data.get("username", "")
        return username.strip()

    def get_invalid_login_error(self):
        return forms.ValidationError(
            _(
                "Invalid username or password. Username is not case-sensitive, but password is case-sensitive."
            ),
            code="invalid_login",
        )
