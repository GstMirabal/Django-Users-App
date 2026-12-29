"""Request bodies of the actions that do not write a model directly.

Reading `request.data.get(...)` accepts any JSON type, so a list, a number or
a body that is not an object raised further down and answered `500`.
"""

from rest_framework import serializers


class ReauthSerializer(serializers.Serializer):
    """Body of `POST me/reauth/`."""

    # Trimming would reject a password that starts or ends with a space.
    password = serializers.CharField(trim_whitespace=False)


class VerificationSerializer(serializers.Serializer):
    """Body of `POST verify/`."""

    email = serializers.CharField()
    code = serializers.CharField()

    def validate_email(self, value: str) -> str:
        """Returns the address in lowercase, which is how it is stored."""
        return value.lower()


class TwoFactorTokenSerializer(serializers.Serializer):
    """Body of `POST me/2fa/activate/`."""

    token = serializers.CharField()


class AnonymizeSerializer(serializers.Serializer):
    """Body of `POST me/anonymize/`. A missing value fails the comparison."""

    confirmation = serializers.CharField(required=False, allow_blank=True, default="")
