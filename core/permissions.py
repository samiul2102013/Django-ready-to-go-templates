"""
Custom permission classes — add project-wide permissions here.
"""
from rest_framework.permissions import BasePermission


class IsVerified(BasePermission):
    """Only allow fully verified users."""
    message = "Your account is not verified. Please verify your email first."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_verified)
