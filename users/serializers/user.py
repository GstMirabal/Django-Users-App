from django.contrib.auth import get_user_model
from rest_framework import serializers

from .identity import UniqueIdentityMixin
from .profile import UserProfileSerializer

User = get_user_model()


class UserSerializer(UniqueIdentityMixin, serializers.ModelSerializer):
    """Reads the caller's account and updates its email and username."""

    profile = UserProfileSerializer(read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "username",
            "is_verified",
            "profile",
            "failed_login_attempts",
            "date_joined",
        ]
        read_only_fields = ["id", "is_verified", "failed_login_attempts", "date_joined"]
