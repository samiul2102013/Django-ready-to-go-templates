"""
Provider registry — single place to enable/disable auth methods.
Views import from here; they never know which provider is active.

To add a new method:
  1. Import it here
  2. Add to PROVIDER_REGISTRY with a key
"""
from .email_otp import EmailPasswordProvider

PROVIDER_REGISTRY = {
    "email_password": EmailPasswordProvider(),
    # "google":         GoogleOAuthProvider(),
    # "phone_otp":      PhoneOTPProvider(),
}


def get_provider(name: str):
    provider = PROVIDER_REGISTRY.get(name)
    if provider is None:
        raise ValueError(f"Unknown auth provider: '{name}'. Available: {list(PROVIDER_REGISTRY.keys())}")
    return provider
