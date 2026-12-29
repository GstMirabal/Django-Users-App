from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from django.conf import settings
from django.db import transaction
from django.db.models.signals import post_save
from django.dispatch import receiver

if TYPE_CHECKING:
    from django.contrib.auth.models import AbstractUser

logger = logging.getLogger(__name__)


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_user_profile_and_secrets(
    sender: type[AbstractUser],
    instance: AbstractUser,
    created: bool,
    **kwargs: Any,
) -> None:
    """Provisions the profile and secret vault for a newly created user.

    Runs atomically: an account without its satellite rows would fail on the
    first request that touches `user.profile` or `user.secrets`, so a failure
    here rolls the user creation back rather than leaving a half-built account.

    `_registration_metadata` is read off the instance because a `post_save`
    receiver has no other way to see data that is not a model field. The
    manager sets it before saving.

    Args:
        sender (type[AbstractUser]): The User model class.
        instance (AbstractUser): The created user instance.
        created (bool): Flag indicating if this is a new record.
        **kwargs (Any): Additional signal keywords.

    Raises:
        Exception: Re-raised after logging, so the transaction rolls back.
    """
    if not created:
        return

    try:
        _provision(instance)
    except Exception:
        # The rollback takes the user row with it, so without this record the
        # only trace is a registration that returned an error and left nothing
        # behind.
        logger.exception(
            "Failed to provision profile and secret vault for user %s; "
            "rolling back the account creation",
            instance.pk,
        )
        raise


@transaction.atomic
def _provision(user: AbstractUser) -> None:
    """Creates the profile and the empty secret vault of a new user.

    Args:
        user (AbstractUser): The user just inserted.
    """
    from .models import UserProfile, UserSecret

    metadata: dict[str, Any] = getattr(user, "_registration_metadata", {})
    UserProfile.objects.create(
        user=user,
        registration_data=metadata,
        language_code=metadata.get("language_code", "en-us"),
    )
    UserSecret.objects.create(user=user)
