"""Validation shared by every serializer that writes a login identity."""

from typing import Any

from django.contrib.auth import get_user_model
from django.utils.translation import gettext_lazy as _
from rest_framework import serializers


class UniqueIdentityMixin:
    """Normalises the email and checks uniqueness against every stored row.

    DRF's own `UniqueValidator` queries the default manager, which hides
    soft-deleted users, and compares the email as typed, while the manager
    stores it in lowercase. Either gap let a duplicate through to the database
    constraint, which answered `500`.
    """

    def validate_email(self, value: str) -> str:
        """Returns the email as stored, or rejects it when taken.

        Args:
            value (str): The address supplied by the caller.

        Returns:
            str: The lowercase address.
        """
        return self._require_unused("email", value.lower())

    def validate_username(self, value: str) -> str:
        """Returns the username, or rejects it when taken.

        Args:
            value (str): The username supplied by the caller.

        Returns:
            str: The same username.
        """
        return self._require_unused("username", value)

    def _require_unused(self, field: str, value: str) -> str:
        """Rejects a value another account holds, deleted accounts included.

        Args:
            field (str): The model field being checked.
            value (str): The value to look for.

        Returns:
            str: The same value.

        Raises:
            serializers.ValidationError: When another account holds it.
        """
        current: Any = getattr(self.instance, "pk", None)
        holders = get_user_model().audit_objects.filter(**{field: value})
        if holders.exclude(pk=current).exists():
            raise serializers.ValidationError(_("This value is already in use."), code="unique")
        return value
