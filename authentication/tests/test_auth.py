"""
Test suite for the authentication system.
Run: pytest authentication/tests/ -v
"""
import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone
from datetime import timedelta
from rest_framework.test import APIClient
from rest_framework import status

from authentication.models import OTPCode
from authentication.services import OTPService, TokenService

User = get_user_model()


@pytest.fixture
def client():
    return APIClient()


@pytest.fixture
def user(db):
    return User.objects.create_user(
        email="sam@example.com",
        username="sam",
        password="Str0ngPass!",
    )


@pytest.fixture
def verified_user(db):
    return User.objects.create_user(
        email="verified@example.com",
        username="verified",
        password="Str0ngPass!",
        is_verified=True,
    )


@pytest.mark.django_db
class TestRegister:
    URL = "/api/v1/auth/register/"

    def test_register_success(self, client):
        res = client.post(self.URL, {"email": "new@example.com", "password": "Str0ngPass!", "password2": "Str0ngPass!"})
        assert res.status_code == status.HTTP_201_CREATED
        assert User.objects.filter(email="new@example.com").exists()

    def test_register_auto_derives_username(self, client):
        client.post(self.URL, {"email": "john@test.com", "password": "Pass1234!", "password2": "Pass1234!"})
        user = User.objects.get(email="john@test.com")
        assert user.username == "john"

    def test_register_duplicate_email(self, client, user):
        res = client.post(self.URL, {"email": user.email, "password": "Pass1234!", "password2": "Pass1234!"})
        assert res.status_code == status.HTTP_400_BAD_REQUEST

    def test_register_password_mismatch(self, client):
        res = client.post(self.URL, {"email": "x@y.com", "password": "Pass1234!", "password2": "Wrong!"})
        assert res.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
class TestLogin:
    URL = "/api/v1/auth/login/"

    def test_login_verified_with_email(self, client, verified_user):
        res = client.post(self.URL, {"identifier": verified_user.email, "password": "Str0ngPass!"})
        assert res.status_code == status.HTTP_200_OK
        assert "tokens" in res.data
        assert not res.data["requires_verification"]

    def test_login_verified_with_username(self, client, verified_user):
        res = client.post(self.URL, {"identifier": verified_user.username, "password": "Str0ngPass!"})
        assert res.status_code == status.HTTP_200_OK
        assert "tokens" in res.data

    def test_login_unverified_triggers_otp(self, client, user):
        res = client.post(self.URL, {"identifier": user.email, "password": "Str0ngPass!"})
        assert res.status_code == status.HTTP_200_OK
        assert res.data["requires_verification"] is True
        assert OTPCode.objects.filter(user=user, purpose=OTPCode.Purpose.EMAIL_VERIFY).exists()

    def test_login_wrong_password(self, client, verified_user):
        res = client.post(self.URL, {"identifier": verified_user.email, "password": "wrong"})
        assert res.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.django_db
class TestOTP:
    VERIFY_URL = "/api/v1/auth/otp/verify/"
    RESEND_URL = "/api/v1/auth/otp/resend/"

    def test_otp_verify_success(self, client, user, settings):
        settings.DEFAULT_OTP = "999999"
        OTPService.create_and_send(user, OTPCode.Purpose.EMAIL_VERIFY)
        res = client.post(self.VERIFY_URL, {"email": user.email, "code": "999999", "purpose": "email_verify"})
        assert res.status_code == status.HTTP_200_OK
        assert "tokens" in res.data
        user.refresh_from_db()
        assert user.is_verified

    def test_otp_invalid_code(self, client, user):
        OTPService.create_and_send(user, OTPCode.Purpose.EMAIL_VERIFY)
        res = client.post(self.VERIFY_URL, {"email": user.email, "code": "000000", "purpose": "email_verify"})
        assert res.status_code == status.HTTP_400_BAD_REQUEST

    def test_otp_expired(self, client, user):
        OTPCode.objects.create(
            user=user, code="123456", purpose=OTPCode.Purpose.EMAIL_VERIFY,
            expires_at=timezone.now() - timedelta(minutes=1),
        )
        res = client.post(self.VERIFY_URL, {"email": user.email, "code": "123456", "purpose": "email_verify"})
        assert res.status_code == status.HTTP_400_BAD_REQUEST

    def test_otp_cannot_be_reused(self, client, user, settings):
        settings.DEFAULT_OTP = "777777"
        OTPService.create_and_send(user, OTPCode.Purpose.EMAIL_VERIFY)
        payload = {"email": user.email, "code": "777777", "purpose": "email_verify"}
        client.post(self.VERIFY_URL, payload)
        res = client.post(self.VERIFY_URL, payload)
        assert res.status_code == status.HTTP_400_BAD_REQUEST

    def test_resend_nonexistent_email_does_not_leak(self, client):
        res = client.post(self.RESEND_URL, {"email": "ghost@x.com", "purpose": "email_verify"})
        assert res.status_code == status.HTTP_200_OK


@pytest.mark.django_db
class TestMe:
    URL = "/api/v1/auth/me/"

    def test_me_authenticated(self, client, verified_user):
        tokens = TokenService.get_tokens_for_user(verified_user)
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        res = client.get(self.URL)
        assert res.status_code == status.HTTP_200_OK
        assert res.data["email"] == verified_user.email

    def test_me_unauthenticated(self, client):
        res = client.get(self.URL)
        assert res.status_code == status.HTTP_401_UNAUTHORIZED
