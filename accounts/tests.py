from django.contrib.auth import get_user_model
from django.contrib.sessions.middleware import SessionMiddleware
from django.test import TestCase
from django.test.client import RequestFactory
from django.urls import reverse

from accounts.forms import DashboardAuthenticationForm


class DashboardLoginTests(TestCase):
    def setUp(self):
        self.user_model = get_user_model()
        self.staff_user = self.user_model.objects.create_user(
            username="admin",
            password="Admin123!",
            email="admin@example.com",
            is_staff=True,
            is_superuser=True,
            is_active=True,
        )
        self.normal_user = self.user_model.objects.create_user(
            username="normaluser",
            password="testpass123",
            email="normal@example.com",
            is_active=True,
        )
        self.login_url = reverse("accounts:login")
        self.dashboard_url = reverse("dashboard:home")
        self.invalid_login_message = (
            "اسم المستخدم أو كلمة المرور غير صحيحة. اسم المستخدم لا يفرق بين الأحرف الكبيرة والصغيرة، لكن كلمة المرور حساسة لحالة الأحرف."
        )
        self.factory = RequestFactory()

    def build_request(self):
        request = self.factory.post(self.login_url)
        middleware = SessionMiddleware(lambda req: None)
        middleware.process_request(request)
        request.session.save()
        return request

    def test_login_form_renders_mobile_safe_input_attributes(self):
        form = DashboardAuthenticationForm()
        username_attrs = form.fields["username"].widget.attrs
        password_attrs = form.fields["password"].widget.attrs

        self.assertEqual(username_attrs["autocapitalize"], "none")
        self.assertEqual(username_attrs["autocorrect"], "off")
        self.assertEqual(username_attrs["spellcheck"], "false")
        self.assertEqual(username_attrs["autocomplete"], "username")
        self.assertEqual(username_attrs["inputmode"], "text")
        self.assertEqual(username_attrs["placeholder"], "اسم المستخدم")

        self.assertEqual(password_attrs["autocapitalize"], "none")
        self.assertEqual(password_attrs["autocorrect"], "off")
        self.assertEqual(password_attrs["spellcheck"], "false")
        self.assertEqual(password_attrs["autocomplete"], "current-password")
        self.assertEqual(password_attrs["placeholder"], "كلمة المرور")

    def test_staff_login_accepts_username_case_variations(self):
        for username in ["admin", "Admin", "ADMIN"]:
            with self.subTest(username=username):
                response = self.client.post(
                    self.login_url,
                    {"username": username, "password": "Admin123!"},
                )
                self.assertEqual(response.status_code, 302)
                self.assertEqual(response.url, self.dashboard_url)
                self.assertEqual(
                    int(self.client.session["_auth_user_id"]),
                    self.staff_user.pk,
                )
                self.client.logout()

    def test_staff_login_trims_username_whitespace(self):
        response = self.client.post(
            self.login_url,
            {"username": "  admin  ", "password": "Admin123!"},
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, self.dashboard_url)
        self.assertEqual(int(self.client.session["_auth_user_id"]), self.staff_user.pk)

    def test_password_remains_case_sensitive(self):
        form = DashboardAuthenticationForm(
            request=self.build_request(),
            data={"username": "Admin", "password": "admin123!"},
        )

        self.assertFalse(form.is_valid())
        self.assertIn(self.invalid_login_message, form.non_field_errors())

    def test_non_staff_can_authenticate_but_still_cannot_open_dashboard(self):
        login_response = self.client.post(
            self.login_url,
            {"username": "NORMALUSER", "password": "testpass123"},
        )
        self.assertEqual(login_response.status_code, 302)
        self.assertEqual(login_response.url, self.dashboard_url)
        self.assertEqual(int(self.client.session["_auth_user_id"]), self.normal_user.pk)

    def test_clean_username_strips_whitespace(self):
        form = DashboardAuthenticationForm()
        form.cleaned_data = {"username": "  admin  "}

        self.assertEqual(form.clean_username(), "admin")
