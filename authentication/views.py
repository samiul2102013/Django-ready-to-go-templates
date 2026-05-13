"""
Views are intentionally thin — they:
  1. Validate input via serializer
  2. Call provider or service
  3. Return response

Zero business logic lives here.
"""
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import OTPCode
from .providers import get_provider
from .serializers import (
    LoginSerializer,
    OTPVerifySerializer,
    RegisterSerializer,
    ResendOTPSerializer,
    UserProfileSerializer,
)
from .services import OTPService, TokenService

User = get_user_model()


class RegisterView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()

        OTPService.create_and_send(user, OTPCode.Purpose.EMAIL_VERIFY)

        return Response(
            {
                "message": "Registration successful. Check your email for the OTP.",
                "email": user.email,
                "username": user.username,
            },
            status=status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    """
    Delegates entirely to the active provider.
    To add Google login, POST with provider='google' and id_token instead.
    """
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        # Provider selection: default email_password; expand later
        provider_name = request.data.get("provider", "email_password")
        provider = get_provider(provider_name)

        result = provider.authenticate(**serializer.validated_data)

        if result.requires_otp:
            OTPService.create_and_send(result.user, OTPCode.Purpose.EMAIL_VERIFY)
            return Response(
                {
                    "message": result.message,
                    "requires_verification": True,
                    "email": result.user.email,
                },
                status=status.HTTP_200_OK,
            )

        tokens = TokenService.get_tokens_for_user(result.user)
        return Response(
            {
                "message": result.message,
                "requires_verification": False,
                "tokens": tokens,
                "user": UserProfileSerializer(result.user).data,
            },
            status=status.HTTP_200_OK,
        )


class OTPVerifyView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = OTPVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            user = User.objects.get(email__iexact=serializer.validated_data["email"])
        except User.DoesNotExist:
            return Response({"error": "User not found."}, status=status.HTTP_404_NOT_FOUND)

        verified = OTPService.verify(
            user,
            serializer.validated_data["code"],
            serializer.validated_data["purpose"],
        )

        if not verified:
            return Response(
                {"error": "Invalid or expired OTP."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if serializer.validated_data["purpose"] == OTPCode.Purpose.EMAIL_VERIFY:
            user.is_verified = True
            user.save(update_fields=["is_verified"])

        tokens = TokenService.get_tokens_for_user(user)
        return Response(
            {
                "message": "Verification successful.",
                "tokens": tokens,
                "user": UserProfileSerializer(user).data,
            },
            status=status.HTTP_200_OK,
        )


class ResendOTPView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = ResendOTPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            user = User.objects.get(email__iexact=serializer.validated_data["email"])
        except User.DoesNotExist:
            # Intentionally vague — don't leak user existence
            return Response(
                {"message": "If this email exists, an OTP has been sent."},
                status=status.HTTP_200_OK,
            )

        OTPService.create_and_send(user, serializer.validated_data["purpose"])
        return Response(
            {"message": "OTP resent successfully."},
            status=status.HTTP_200_OK,
        )


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(UserProfileSerializer(request.user).data)
