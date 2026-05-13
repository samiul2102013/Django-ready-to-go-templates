from django.contrib.auth import get_user_model
from django.db.models import Q
from rest_framework import serializers

from .models import OTPCode

User = get_user_model()


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)
    password2 = serializers.CharField(write_only=True)

    class Meta:
        model = User
        fields = ("email", "username", "password", "password2")
        extra_kwargs = {"username": {"required": False}}

    def validate(self, attrs):
        if attrs["password"] != attrs.pop("password2"):
            raise serializers.ValidationError({"password": "Passwords do not match."})
        return attrs

    def validate_email(self, value):
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return value.lower()

    def validate_username(self, value):
        if value and User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError("This username is taken.")
        return value

    def create(self, validated_data):
        # Auto-derive username from email if not provided
        if not validated_data.get("username"):
            base = validated_data["email"].split("@")[0]
            username = base
            counter = 1
            while User.objects.filter(username=username).exists():
                username = f"{base}{counter}"
                counter += 1
            validated_data["username"] = username

        return User.objects.create_user(**validated_data)


class LoginSerializer(serializers.Serializer):
    """
    Accepts email OR username in the 'identifier' field.
    Add provider field here when you have multiple providers:
        provider = serializers.ChoiceField(choices=["email_password", "google", ...], default="email_password")
    """
    identifier = serializers.CharField()    # email or username
    password = serializers.CharField(write_only=True)


class OTPVerifySerializer(serializers.Serializer):
    email = serializers.EmailField()
    code = serializers.CharField(max_length=10)
    purpose = serializers.ChoiceField(
        choices=OTPCode.Purpose.choices,
        default=OTPCode.Purpose.EMAIL_VERIFY,
    )


class ResendOTPSerializer(serializers.Serializer):
    email = serializers.EmailField()
    purpose = serializers.ChoiceField(
        choices=OTPCode.Purpose.choices,
        default=OTPCode.Purpose.EMAIL_VERIFY,
    )


class UserProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "email", "username", "is_verified", "date_joined")
        read_only_fields = fields
