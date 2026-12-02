from datetime import timedelta
from unittest.mock import patch
from rest_framework.throttling import ScopedRateThrottle

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from freezegun import freeze_time
from rest_framework import status
from rest_framework.test import APITestCase

User = get_user_model()


class AuthenticationAPITests(APITestCase):
    PASSWORD = "StrongPassword123!"

    def setUp(self):
        cache.clear()
        self.register_url = reverse("accounts:register")
        self.login_url = reverse("accounts:login")
        self.refresh_url = reverse("accounts:token_refresh")
        self.logout_url = reverse("accounts:logout")
        self.me_url = reverse("accounts:me")

        self.user_payload = {
            "email": "Founder@Example.com",
            "full_name": "Test Founder",
            "password": self.PASSWORD,
            "password_confirm": self.PASSWORD,
        }

    def tearDown(self):
        cache.clear()

    def create_user(
        self,
        email="founder@example.com",
        full_name="Test Founder",
        password=None,
        **kwargs,
    ):
        return User.objects.create_user(
            email=email,
            full_name=full_name,
            password=password or self.PASSWORD,
            **kwargs,
        )

    def register(self, payload=None):
        return self.client.post(
            self.register_url,
            payload if payload is not None else self.user_payload,
            format="json",
        )

    def login(self, email="founder@example.com", password=None):
        return self.client.post(
            self.login_url,
            {
                "email": email,
                "password": password or self.PASSWORD,
            },
            format="json",
        )

    def get_tokens(self, email="founder@example.com", password=None):
        response = self.login(email=email, password=password)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        return response.data["access"], response.data["refresh"]

    def authenticate(self, access_token):
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {access_token}"
        )

    def test_register_creates_user_with_normalized_email(self):
        response = self.register()

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["email"], "founder@example.com")
        self.assertEqual(response.data["full_name"], "Test Founder")
        self.assertIn("id", response.data)
        self.assertNotIn("password", response.data)

        user = User.objects.get(email="founder@example.com")
        self.assertTrue(user.check_password(self.PASSWORD))

    def test_register_rejects_duplicate_email_case_insensitive(self):
        self.create_user()

        response = self.register({
            "email": "FOUNDER@EXAMPLE.COM",
            "full_name": "Duplicate",
            "password": self.PASSWORD,
            "password_confirm": self.PASSWORD,
        })

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", response.data)

    def test_register_validation_errors(self):
        invalid_cases = [
            (
                {"email": "invalid-email", "full_name": "Test", "password": self.PASSWORD},
                "email",
            ),
            (
                {"full_name": "Test", "password": self.PASSWORD},
                "email",
            ),
            (
                {"email": "test@example.com", "full_name": "Test"},
                "password",
            ),
            (
                {"email": "test@example.com", "full_name": "   ", "password": self.PASSWORD},
                "full_name",
            ),
            (
                {"email": "test@example.com", "full_name": "Test", "password": "123"},
                "password",
            ),
            (
                {
                    "email": "test@example.com",
                    "full_name": "Test",
                    "password": self.PASSWORD,
                    "password_confirm": "",
                },
                "password_confirm",
            ),
        ]

        for payload, error_field in invalid_cases:
            with self.subTest(field=error_field, payload=payload):
                cache.clear()
                response = self.register(payload)
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn(error_field, response.data)

    def test_registration_ignores_admin_privileges(self):
        response = self.register({
            "email": "attacker@example.com",
            "full_name": "Attacker",
            "password": self.PASSWORD,
            "password_confirm": self.PASSWORD,
            "is_staff": True,
            "is_superuser": True,
        })

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        user = User.objects.get(email="attacker@example.com")
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)

    def test_registration_ignores_inactive_flag(self):
        response = self.register({
            "email": "attacker2@example.com",
            "full_name": "Attacker",
            "password": self.PASSWORD,
            "password_confirm": self.PASSWORD,
            "is_active": False,
        })

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        user = User.objects.get(email="attacker2@example.com")
        self.assertTrue(user.is_active)

    def test_registration_rejects_mismatched_password_confirmation(self):
        response = self.register({
            **self.user_payload,
            "password_confirm": "DifferentPassword123!",
        })

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("password_confirm", response.data)

    def test_registration_requires_password_confirmation(self):
        payload = {
            "email": "confirmed@example.com",
            "full_name": "Confirmed User",
            "password": self.PASSWORD,
        }

        response = self.register(payload)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("password_confirm", response.data)


    def test_login_succeeds_with_case_insensitive_email(self):
        self.create_user()

        response = self.login("  FOUNDER@Example.com ")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)

    def test_login_rejects_wrong_password(self):
        self.create_user()

        response = self.login(password="WrongPassword123!")

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_login_rejects_nonexistent_user(self):
        response = self.login("unknown@example.com")

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_login_rejects_missing_password(self):
        self.create_user()

        response = self.client.post(
            self.login_url,
            {"email": "founder@example.com"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_inactive_user_cannot_login(self):
        self.create_user(is_active=False)

        response = self.login()

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_deactivated_user_cannot_use_existing_access_token(self):
        user = self.create_user()
        access, _ = self.get_tokens()

        user.is_active = False
        user.save(update_fields=["is_active"])

        self.authenticate(access)
        response = self.client.get(self.me_url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_deactivated_user_cannot_refresh_existing_token(self):
        user = self.create_user()
        _, refresh = self.get_tokens()

        user.is_active = False
        user.save(update_fields=["is_active"])

        response = self.client.post(
            self.refresh_url,
            {"refresh": refresh},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_me_requires_authentication(self):
        response = self.client.get(self.me_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_me_rejects_invalid_token(self):
        self.authenticate("invalid-token")

        response = self.client.get(self.me_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_me_returns_authenticated_user(self):
        user = self.create_user()
        self.client.force_authenticate(user=user)

        response = self.client.get(self.me_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["id"], str(user.id))
        self.assertEqual(response.data["email"], user.email)
        self.assertEqual(response.data["full_name"], user.full_name)

    def test_me_accepts_valid_access_token(self):
        self.create_user()
        access, _ = self.get_tokens()

        self.authenticate(access)
        response = self.client.get(self.me_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)


    def test_refresh_returns_new_access_token(self):
        self.create_user()
        _, refresh = self.get_tokens()

        response = self.client.post(
            self.refresh_url,
            {"refresh": refresh},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)

    def test_refresh_rotates_and_blacklists_old_token(self):
        self.create_user()
        _, old_refresh = self.get_tokens()

        response = self.client.post(
            self.refresh_url,
            {"refresh": old_refresh},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("refresh", response.data)
        self.assertNotEqual(response.data["refresh"], old_refresh)

        replay_response = self.client.post(
            self.refresh_url,
            {"refresh": old_refresh},
            format="json",
        )
        self.assertEqual(replay_response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_refresh_rejects_invalid_token(self):
        response = self.client.post(
            self.refresh_url,
            {"refresh": "invalid-token"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_refresh_rejects_missing_token(self):
        response = self.client.post(
            self.refresh_url,
            {},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_expired_access_token_is_rejected(self):
        self.create_user()
        access, _ = self.get_tokens()
        access_lifetime = settings.SIMPLE_JWT["ACCESS_TOKEN_LIFETIME"]

        with freeze_time(timezone.now() + access_lifetime + timedelta(seconds=1)):
            self.authenticate(access)
            response = self.client.get(self.me_url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_expired_refresh_token_is_rejected(self):
        self.create_user()
        _, refresh = self.get_tokens()
        refresh_lifetime = settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"]

        with freeze_time(timezone.now() + refresh_lifetime + timedelta(seconds=1)):
            response = self.client.post(
                self.refresh_url,
                {"refresh": refresh},
                format="json",
            )

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_logout_blacklists_refresh_token(self):
        self.create_user()
        _, refresh = self.get_tokens()

        logout_response = self.client.post(
            self.logout_url,
            {"refresh": refresh},
            format="json",
        )
        self.assertEqual(logout_response.status_code, status.HTTP_200_OK)

        refresh_response = self.client.post(
            self.refresh_url,
            {"refresh": refresh},
            format="json",
        )
        self.assertEqual(refresh_response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_logout_works_after_access_token_expires(self):
        self.create_user()
        access, refresh = self.get_tokens()
        access_lifetime = settings.SIMPLE_JWT["ACCESS_TOKEN_LIFETIME"]

        with freeze_time(timezone.now() + access_lifetime + timedelta(seconds=1)):
            self.authenticate(access)
            response = self.client.post(
                self.logout_url,
                {"refresh": refresh},
                format="json",
            )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        refresh_response = self.client.post(
            self.refresh_url,
            {"refresh": refresh},
            format="json",
        )
        self.assertEqual(refresh_response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_logout_rejects_invalid_refresh_token(self):
        response = self.client.post(
            self.logout_url,
            {"refresh": "invalid-token"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_logout_rejects_missing_refresh_token(self):
        response = self.client.post(
            self.logout_url,
            {},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    @override_settings(
        REST_FRAMEWORK={
            **settings.REST_FRAMEWORK,
            "DEFAULT_THROTTLE_RATES": {
                **settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"],
                "login": "3/minute",
            },
        }
    )
    @patch.dict(ScopedRateThrottle.THROTTLE_RATES, {"login": "3/minute"})
    def test_repeated_failed_login_attempts_are_throttled(self):
        self.create_user()

        responses = [
            self.login(password="WrongPassword123!").status_code
            for _ in range(4)
        ]

        self.assertEqual(
            responses[:3],
            [status.HTTP_401_UNAUTHORIZED] * 3,
        )
        self.assertEqual(responses[3], status.HTTP_429_TOO_MANY_REQUESTS)
