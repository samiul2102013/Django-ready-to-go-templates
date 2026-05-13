"""
Email + Password provider with OTP verification.
Currently active provider.
"""
from django.contrib.auth import get_user_model
from django.db.models import Q
from rest_framework.exceptions import AuthenticationFailed

from .base import IAuthProvider, AuthResult

User = get_user_model()


class EmailPasswordProvider(IAuthProvider):
    """
    Handles: email/username + password login.
    - If verified → return tokens directly.
    - If not verified → trigger OTP flow.
    """

    def authenticate(self, **credentials) -> AuthResult:
        identifier = credentials.get("identifier")   # email or username
        password = credentials.get("password")

        try:
            user = User.objects.get(
                Q(email__iexact=identifier) | Q(username__iexact=identifier)
            )
        except User.DoesNotExist:
            raise AuthenticationFailed("Invalid credentials.")

        if not user.check_password(password):
            raise AuthenticationFailed("Invalid credentials.")

        if not user.is_active:
            raise AuthenticationFailed("Account is disabled.")

        requires_otp = not user.is_verified
        return AuthResult(
            user=user,
            created=False,
            requires_otp=requires_otp,
            message="OTP sent for verification." if requires_otp else "Login successful.",
        )

    def can_skip_otp(self) -> bool:
        return False


# -----------------------------------------------------------------
# FUTURE PROVIDERS — add a file per provider, register here
# -----------------------------------------------------------------
# class GoogleOAuthProvider(IAuthProvider):
#     """authentication/providers/google.py"""
#     def authenticate(self, **credentials) -> AuthResult:
#         id_token = credentials.get("id_token")
#         payload = google.verify_oauth2_token(id_token, ...)
#         user, created = User.objects.get_or_create(
#             google_id=payload["sub"],
#             defaults={"email": payload["email"], "is_verified": True}
#         )
#         return AuthResult(user=user, created=created, requires_otp=False)
#
#     def can_skip_otp(self) -> bool:
#         return True   # Google already verified the email
#
# class PhoneOTPProvider(IAuthProvider):
#     """authentication/providers/phone_otp.py"""
#     def authenticate(self, **credentials) -> AuthResult:
#         # Twilio / any SMS gateway here
#         ...
