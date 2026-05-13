"""
Service layer — all business logic lives here, not in views.

OTPService:  create, validate, send OTP codes
TokenService: issue JWT pairs
"""
import logging
import random
import string
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django.utils import timezone
from rest_framework_simplejwt.tokens import RefreshToken

from .models import OTPCode

logger = logging.getLogger(__name__)
User = get_user_model()


class OTPService:
    LENGTH = 6
    EXPIRY_MINUTES = 10

    @classmethod
    def _generate_code(cls) -> str:
        # In testing phase: use DEFAULT_OTP from settings if set
        default_otp = getattr(settings, "DEFAULT_OTP", None)
        if default_otp:
            return str(default_otp)
        return "".join(random.choices(string.digits, k=cls.LENGTH))

    @classmethod
    def create_and_send(cls, user: User, purpose: str) -> str:
        """
        Invalidate old codes for this user+purpose, create a new one, send it.
        Returns the code (useful for test assertions).
        """
        # Invalidate existing active codes for this purpose
        OTPCode.objects.filter(
            user=user, purpose=purpose, is_used=False
        ).update(is_used=True)

        code = cls._generate_code()
        OTPCode.objects.create(
            user=user,
            code=code,
            purpose=purpose,
            expires_at=timezone.now() + timedelta(minutes=cls.EXPIRY_MINUTES),
        )

        cls._dispatch(user, code, purpose)
        logger.info("OTP created for %s | purpose=%s", user.email, purpose)
        return code

    @classmethod
    def verify(cls, user: User, code: str, purpose: str) -> bool:
        """Returns True and marks code used, or False if invalid/expired."""
        try:
            otp = OTPCode.objects.filter(
                user=user, code=code, purpose=purpose, is_used=False
            ).latest("created_at")
        except OTPCode.DoesNotExist:
            return False

        if not otp.is_valid():
            return False

        otp.is_used = True
        otp.save(update_fields=["is_used"])
        return True

    # ------------------------------------------------------------------
    # Dispatcher — extend here for SMS, push, WhatsApp, etc.
    # ------------------------------------------------------------------
    @classmethod
    def _dispatch(cls, user: User, code: str, purpose: str):
        """Route OTP to the correct channel based on purpose."""
        if purpose in (OTPCode.Purpose.EMAIL_VERIFY, OTPCode.Purpose.PASSWORD_RESET):
            cls._send_email(user, code, purpose)
        # elif purpose == OTPCode.Purpose.PHONE_VERIFY:
        #     SMSService.send(user.phone_number, code)
        else:
            cls._send_email(user, code, purpose)   # fallback

    @classmethod
    def _send_email(cls, user: User, code: str, purpose: str):
        subject_map = {
            OTPCode.Purpose.EMAIL_VERIFY: "Your verification code",
            OTPCode.Purpose.PASSWORD_RESET: "Password reset code",
        }
        subject = subject_map.get(purpose, "Your OTP code")
        message = (
            f"Hi {user.username},\n\n"
            f"Your OTP code is: {code}\n"
            f"Valid for {cls.EXPIRY_MINUTES} minutes.\n\n"
            f"If you did not request this, ignore this email."
        )
        try:
            send_mail(subject, message, settings.DEFAULT_FROM_EMAIL, [user.email])
        except Exception as exc:
            # Never crash the request because email failed — log and continue
            logger.error("Failed to send OTP email to %s: %s", user.email, exc)


class TokenService:
    @staticmethod
    def get_tokens_for_user(user: User) -> dict:
        refresh = RefreshToken.for_user(user)
        return {
            "refresh": str(refresh),
            "access": str(refresh.access_token),
        }
