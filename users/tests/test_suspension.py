"""A suspended account cannot authenticate (ADR-0007)."""

import importlib
from types import SimpleNamespace

import pytest
from django.apps import apps
from django.contrib.auth.backends import ModelBackend
from django.db import connection
from django.test import Client
from rest_framework import status
from rest_framework_simplejwt.tokens import RefreshToken

from users.models import User

from .factories import DEFAULT_PASSWORD, VerifiedUserFactory

ME_URL = "/api/v1/users/me/"

pytestmark = pytest.mark.django_db


def _login(user: User) -> User | None:
    """Attempts a password login through Django's own backend."""
    return ModelBackend().authenticate(None, username=user.email, password=DEFAULT_PASSWORD)


@pytest.mark.parametrize("save_kwargs", [{}, {"update_fields": ["is_suspended"]}])
def test_suspended_user_cannot_log_in(save_kwargs: dict) -> None:
    """The flag existed and nothing read it."""
    user = VerifiedUserFactory()
    assert _login(user) == user

    user.is_suspended = True
    user.save(**save_kwargs)

    assert _login(user) is None


def test_suspension_invalidates_open_sessions_and_tokens() -> None:
    """Access already granted stops on the next request."""
    user = VerifiedUserFactory()
    bearer = {"HTTP_AUTHORIZATION": f"Bearer {RefreshToken.for_user(user).access_token}"}
    session = Client()
    session.force_login(user, backend="django.contrib.auth.backends.ModelBackend")
    assert Client().get(ME_URL, **bearer).status_code == status.HTTP_200_OK
    assert session.get(ME_URL).status_code == status.HTTP_200_OK

    user.is_suspended = True
    user.save()

    denied = {status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN}
    assert Client().get(ME_URL, **bearer).status_code in denied
    assert session.get(ME_URL).status_code in denied


def test_reinstated_user_can_log_in_again() -> None:
    """`reinstate` reverses both flags."""
    user = VerifiedUserFactory()
    user.is_suspended = True
    user.suspension_reason = "abuse"
    user.save()

    user.reinstate()

    user.refresh_from_db()
    assert _login(user) == user
    assert user.suspension_reason is None


def test_migration_deactivates_accounts_already_suspended() -> None:
    """Rows written before the invariant existed are brought in line."""
    suspended, active = VerifiedUserFactory(), VerifiedUserFactory()
    User.objects.filter(pk=suspended.pk).update(is_suspended=True)
    migration = importlib.import_module("users.migrations.0011_deactivate_suspended_users")

    migration.deactivate_suspended(apps, SimpleNamespace(connection=connection))

    suspended.refresh_from_db()
    active.refresh_from_db()
    assert suspended.is_active is False
    assert active.is_active is True
