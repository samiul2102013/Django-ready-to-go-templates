"""
IAuthProvider — the interface every auth provider must implement.

To add Google login, Phone OTP, GitHub OAuth, etc.:
  1. Create authentication/providers/google.py
  2. Subclass IAuthProvider
  3. Implement authenticate() and send_otp() (if applicable)
  4. Register in PROVIDER_REGISTRY below

That's it. Views never touch provider logic directly.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional


@dataclass
class AuthResult:
    """Unified return type from every provider."""
    user: object                  # User model instance
    created: bool = False         # True if this was a registration
    requires_otp: bool = False    # True if caller must send/verify OTP next
    message: str = ""


class IAuthProvider(ABC):
    """
    Contract every provider must fulfil.
    authenticate() covers login; register is handled by serializer + service layer.
    """

    @abstractmethod
    def authenticate(self, **credentials) -> Optional[AuthResult]:
        """
        Validate credentials and return an AuthResult, or None if invalid.
        Raise AuthenticationFailed for explicit error messaging.
        """
        raise NotImplementedError

    def send_otp(self, user, purpose: str) -> str:
        """
        Send an OTP for the given purpose.
        Default: delegates to OTPService. Override for custom channels (SMS, WhatsApp).
        Returns the generated code (for testing / logging purposes only).
        """
        from authentication.services import OTPService
        return OTPService.create_and_send(user, purpose)

    def can_skip_otp(self) -> bool:
        """
        Some providers (Google OAuth) give us a verified email already.
        Override to return True to skip OTP on registration.
        """
        return False
