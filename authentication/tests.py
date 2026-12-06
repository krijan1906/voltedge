import re
from unittest.mock import patch

from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from authentication.models import EmailOTP, User
from core.testing import make_user

LOCMEM_EMAIL = "django.core.mail.backends.locmem.EmailBackend"


def otp_from_message(message):
    match = re.search(r"\b(\d{4})\b", message.body)
    if not match:
        raise AssertionError("OTP email did not contain a four-digit code")
    return match.group(1)


@override_settings(EMAIL_BACKEND=LOCMEM_EMAIL)
class RegistrationAndOTPTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.payload = {
            "first_name": "Aarav",
            "last_name": "Sharma",
            "email": "aarav@example.com",
            "phone": "+977 9801234567",
            "password": "SecurePass@123",
            "confirm_password": "SecurePass@123",
        }

    def register(self, **overrides):
        payload = {**self.payload, **overrides}
        return self.client.post("/api/auth/register/", payload, format="json")

    def test_registration_creates_unverified_user_and_hashed_otp(self):
        response = self.register()

        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["redirect"], "/verify-otp/")
        self.assertEqual(response.data["resend_in"], 60)
        user = User.objects.get(email="aarav@example.com")
        self.assertFalse(user.is_active)
        self.assertFalse(user.is_email_verified)
        self.assertEqual(user.profile.phone, "+977 9801234567")

        otp = user.otps.get()
        self.assertNotEqual(otp.code_hash, "")
        self.assertFalse(otp.code_hash.endswith("1234"))
        self.assertEqual(len(mail.outbox), 1)
        code = otp_from_message(mail.outbox[0])
        self.assertTrue(code.isdigit())
        self.assertNotEqual(otp.code_hash, code)
        self.assertTrue(user.check_password("SecurePass@123"))

        self.assertNotIn(code, str(response.data))
        self.assertNotIn(code.encode(), response.content)
        self.assertEqual(self.client.session["pending_email"], "aarav@example.com")

    def test_otp_email_is_professional_html_with_expiry_and_security_warning(self):
        self.register()
        message = mail.outbox[0]
        self.assertIn("verify your email", message.body)
        self.assertIn("5 minutes", message.body)
        self.assertIn("Never share", message.body)
        self.assertEqual(len(message.alternatives), 1)
        html, mimetype = message.alternatives[0]
        self.assertEqual(mimetype, "text/html")
        self.assertIn("VoltEdge", html)
        self.assertIn("verification code", html)
        self.assertIn("expires in", html)
        self.assertIn("Security notice", html)
        rendered_digits = "".join(re.findall(r">(\d)</span>", html))
        self.assertEqual(rendered_digits, otp_from_message(message))
        self.assertEqual(message.to, ["aarav@example.com"])

    def test_duplicate_email_is_rejected(self):
        make_user(email="aarav@example.com")
        response = self.register()
        self.assertEqual(response.status_code, 400)
        self.assertIn("email", response.data)
        self.assertEqual(User.objects.filter(email="aarav@example.com").count(), 1)

    def test_weak_password_is_rejected(self):
        response = self.register(password="12345678", confirm_password="12345678")
        self.assertEqual(response.status_code, 400)
        self.assertIn("password", response.data)
        self.assertFalse(User.objects.filter(email="aarav@example.com").exists())

    def test_smtp_failure_removes_pending_account(self):
        with patch("authentication.services.send_otp_email", return_value=False):
            response = self.register()
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.data["code"], "otp_delivery_failed")
        self.assertFalse(User.objects.filter(email="aarav@example.com").exists())
        self.assertEqual(EmailOTP.objects.count(), 0)

    def test_real_email_backend_exception_is_handled_as_delivery_failure(self):
        with patch("authentication.emails.EmailMultiAlternatives.send", side_effect=OSError("SMTP down")):
            response = self.register()
        self.assertEqual(response.status_code, 503)
        self.assertFalse(User.objects.filter(email="aarav@example.com").exists())

    def test_otp_verification_activates_and_logs_in(self):
        self.register()
        code = otp_from_message(mail.outbox[0])
        response = self.client.post("/api/auth/verify-otp/", {"otp": code}, format="json")

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["redirect"], "/dashboard/")
        user = User.objects.get(email="aarav@example.com")
        self.assertTrue(user.is_active)
        self.assertTrue(user.is_email_verified)
        self.assertIsNotNone(user.email_verified_at)
        self.assertEqual(str(self.client.session["_auth_user_id"]), str(user.pk))
        otp = user.otps.get()
        self.assertTrue(otp.is_used)
        self.assertIsNotNone(otp.used_at)

    def test_otp_rejects_wrong_code_and_locks_after_five_attempts(self):
        self.register()
        for _ in range(4):
            response = self.client.post("/api/auth/verify-otp/", {"otp": "0000"}, format="json")
            self.assertEqual(response.status_code, 400)
            self.assertEqual(response.data["code"], "otp_invalid")
        response = self.client.post("/api/auth/verify-otp/", {"otp": "0000"}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["code"], "otp_locked")

        otp = EmailOTP.objects.get()
        self.assertEqual(otp.attempts, 5)
        self.assertTrue(otp.is_used)

        correct = otp_from_message(mail.outbox[0])
        response = self.client.post("/api/auth/verify-otp/", {"otp": correct}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["code"], "otp_invalid")

    def test_expired_otp_is_rejected(self):
        self.register()
        EmailOTP.objects.update(expires_at=timezone.now() - timezone.timedelta(seconds=1))
        code = otp_from_message(mail.outbox[0])
        response = self.client.post("/api/auth/verify-otp/", {"otp": code}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["code"], "otp_expired")

    def test_resend_cooldown_is_enforced(self):
        self.register()
        response = self.client.post("/api/auth/resend-otp/", {"email": "aarav@example.com"}, format="json")
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.data["code"], "otp_cooldown")
        self.assertGreater(response.data["retry_after"], 0)
        self.assertIn("Retry-After", response)

    def test_resend_after_cooldown_invalidates_previous_code(self):
        self.register()
        first_code = otp_from_message(mail.outbox[0])
        EmailOTP.objects.update(created_at=timezone.now() - timezone.timedelta(seconds=61))

        response = self.client.post("/api/auth/resend-otp/", {"email": "aarav@example.com"}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(len(mail.outbox), 2)
        second_code = otp_from_message(mail.outbox[1])
        self.assertNotEqual(first_code, second_code)

        response = self.client.post("/api/auth/verify-otp/", {"otp": first_code}, format="json")
        self.assertEqual(response.status_code, 400, "The old code must be invalidated")

        response = self.client.post("/api/auth/verify-otp/", {"otp": second_code}, format="json")
        self.assertEqual(response.status_code, 200, response.data)

    def test_resend_for_unknown_email_is_masked(self):
        response = self.client.post("/api/auth/resend-otp/", {"email": "nobody@example.com"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("nobody@example.com", response.data["detail"])
        self.assertEqual(len(mail.outbox), 0)

    def test_verify_for_verified_user_is_rejected(self):
        make_user(email="aarav@example.com")
        response = self.client.post(
            "/api/auth/verify-otp/", {"email": "aarav@example.com", "otp": "1234"}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["code"], "otp_invalid")


@override_settings(EMAIL_BACKEND=LOCMEM_EMAIL)
class LoginAndSessionTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def test_unverified_login_returns_email_not_verified_and_sets_pending_email(self):
        user = make_user(email="pending@example.com", verified=False)
        user.is_active = False
        user.save(update_fields=["is_active"])
        response = self.client.post(
            "/api/auth/login/",
            {"email": "pending@example.com", "password": "Customer@12345"},
            format="json",
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["code"], "email_not_verified")
        self.assertEqual(self.client.session["pending_email"], "pending@example.com")

    def test_blocked_customer_cannot_login(self):
        user = make_user(email="blocked@example.com")
        user.profile.block("Chargeback abuse")
        response = self.client.post(
            "/api/auth/login/",
            {"email": "blocked@example.com", "password": "Customer@12345"},
            format="json",
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["code"], "account_blocked")

    def test_customer_login_redirects_to_dashboard(self):
        make_user(email="customer@example.com")
        response = self.client.post(
            "/api/auth/login/",
            {"email": "customer@example.com", "password": "Customer@12345"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["redirect"], "/dashboard/")
        session_response = self.client.get("/api/auth/session/")
        self.assertTrue(session_response.data["authenticated"])
        self.assertEqual(session_response.data["user"]["email"], "customer@example.com")

    def test_staff_login_redirects_to_admin_panel(self):
        make_user(email="ops@example.com", staff=True)
        response = self.client.post(
            "/api/auth/login/",
            {"email": "ops@example.com", "password": "Customer@12345"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["redirect"], "/admin-panel/")

    def test_logout_clears_session(self):
        make_user(email="customer@example.com")
        self.client.post(
            "/api/auth/login/",
            {"email": "customer@example.com", "password": "Customer@12345"},
            format="json",
        )
        response = self.client.post("/api/auth/logout/", {}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_change_password_requires_current_password(self):
        user = make_user(email="customer@example.com")
        self.client.force_authenticate(user)
        response = self.client.post(
            "/api/auth/change-password/",
            {
                "current_password": "wrong-password",
                "new_password": "NewSecure@123",
                "confirm_password": "NewSecure@123",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("current_password", response.data)

    def test_profile_update_validates_phone(self):
        user = make_user(email="customer@example.com")
        self.client.force_authenticate(user)
        response = self.client.patch(
            "/api/auth/profile/", {"phone": "not-a-phone"}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("phone", response.data)

    def test_address_default_is_exclusive(self):
        user = make_user(email="customer@example.com")
        self.client.force_authenticate(user)
        first = self.client.post(
            "/api/auth/addresses/",
            {
                "label": "Home", "full_name": "Test Customer", "phone": "+977 9801234567",
                "address_line1": "1 First Street", "city": "Kathmandu",
            },
            format="json",
        )
        self.assertEqual(first.status_code, 201)
        second = self.client.post(
            "/api/auth/addresses/",
            {
                "label": "Office", "full_name": "Test Customer", "phone": "+977 9801234567",
                "address_line1": "2 Second Street", "city": "Lalitpur", "is_default": True,
            },
            format="json",
        )
        self.assertEqual(second.status_code, 201)
        user.addresses.get(pk=first.data["id"]).refresh_from_db()
        self.assertFalse(user.addresses.get(pk=first.data["id"]).is_default)
        self.assertTrue(user.addresses.get(pk=second.data["id"]).is_default)
