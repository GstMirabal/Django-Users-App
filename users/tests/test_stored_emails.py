"""Accounts stored with capitals keep working after the upgrade."""

import pytest
from django.core.cache import cache
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from rest_framework import status
from rest_framework.test import APIClient

from users.models import User
from users.services import VerificationService

from .factories import UserFactory

BEFORE = [("users", "0011_deactivate_suspended_users")]
BASE = "/api/v1/users/"

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture
def upgrade():
    """Rolls back to the earlier state and returns the upgrade as a function."""
    cache.clear()
    latest = MigrationExecutor(connection).loader.graph.leaf_nodes("users")
    MigrationExecutor(connection).migrate(BEFORE)
    yield lambda: MigrationExecutor(connection).migrate(latest)
    User._base_manager.all().delete()  # A real DELETE; the managers only soft-delete.
    MigrationExecutor(connection).migrate(latest)
    cache.clear()


def _store(user: User, email: str) -> None:
    """Writes an email as the admin site used to, without normalising it."""
    User.objects.filter(pk=user.pk).update(email=email)
    user.refresh_from_db()


def test_an_account_stored_with_capitals_works_after_the_upgrade(upgrade) -> None:
    """Lookups became lowercase, which left these rows unreachable."""
    user = UserFactory()
    _store(user, "Legacy@Example.test")
    code = VerificationService.initialize_verification_flow(user)

    upgrade()

    api = APIClient()
    verified = api.post(f"{BASE}verify/", {"email": "Legacy@Example.test", "code": code})
    assert verified.status_code == status.HTTP_200_OK
    user.refresh_from_db()
    api.force_authenticate(user)
    unchanged = api.patch(f"{BASE}me/", {"email": "Legacy@Example.test"})
    assert unchanged.status_code == status.HTTP_200_OK
    assert unchanged.data["is_verified"] is True


@pytest.mark.parametrize("other", ["twin@example.test", "TWIN@example.test"])
def test_the_upgrade_stops_when_two_accounts_share_an_address(upgrade, other: str) -> None:
    """Nothing changes, and the message names the account to resolve."""
    first, second, bystander = UserFactory(), UserFactory(), UserFactory()
    _store(first, "Twin@example.test")
    _store(second, other)
    _store(bystander, "Alone@example.test")

    with pytest.raises(RuntimeError, match="Nothing was modified") as failure:
        upgrade()

    assert str(first.pk) in str(failure.value) or str(second.pk) in str(failure.value)
    stored = set(User.objects.values_list("email", flat=True))
    assert stored == {"Twin@example.test", other, "Alone@example.test"}
