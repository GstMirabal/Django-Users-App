"""Storage and use of two-factor material (ADR-0006)."""

import pytest
from django.core.cache import cache
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from rest_framework import status
from rest_framework.test import APIClient

from users.models import UserSecret, UserSecretAudit
from users.services import VerificationService
from users.tests.factories import UserFactory

LEGACY_SECRET = "JBSWY3DPEHPK3PXP"
BEFORE = [("users", "0009_drop_use_in_migrations_from_user_manager")]
AFTER = [("users", "0010_encrypt_two_factor_material")]


@pytest.mark.django_db
def test_setup_persists_recovery_codes_and_encrypts_both_values() -> None:
    """The codes were assigned to a column that did not exist and discarded."""
    user = UserFactory()

    issued = VerificationService.setup_2fa(user)

    stored = UserSecret.objects.get(user=user)
    row = UserSecret.objects.filter(user=user).values().get()
    assert stored.get_sensitive_data("otp_recovery_codes") == ",".join(issued["recovery_codes"])
    assert stored.get_sensitive_data("otp_secret") == issued["secret"]
    assert issued["secret"] not in row.values(), "the TOTP secret is stored in plaintext"


@pytest.mark.django_db
def test_unknown_field_is_rejected_instead_of_discarded() -> None:
    """A misspelled field name must not lose the value silently."""
    vault = UserFactory().secrets

    with pytest.raises(ValueError, match="no encrypted column"):
        vault.set_sensitive_data("does_not_exist", "value")
    with pytest.raises(ValueError, match="no encrypted column"):
        vault.get_sensitive_data("does_not_exist")


@pytest.mark.django_db(transaction=True)
def test_migration_encrypts_existing_secrets_and_reverses() -> None:
    """Enrolled users keep a working secret in both directions."""
    user = UserFactory()
    latest = MigrationExecutor(connection).loader.graph.leaf_nodes("users")
    try:
        executor = MigrationExecutor(connection)
        executor.migrate(BEFORE)
        old = executor.loader.project_state(BEFORE).apps.get_model("users", "UserSecret")
        old.objects.filter(user_id=user.pk).update(otp_secret_key=LEGACY_SECRET)

        executor = MigrationExecutor(connection)
        executor.migrate(AFTER)
        new = executor.loader.project_state(AFTER).apps.get_model("users", "UserSecret")
        ciphertext = new.objects.get(user_id=user.pk).otp_secret_encrypted
        assert ciphertext != LEGACY_SECRET
        assert UserSecret(otp_secret_encrypted=ciphertext).get_sensitive_data("otp_secret") == (
            LEGACY_SECRET
        )

        executor = MigrationExecutor(connection)
        executor.migrate(BEFORE)
        assert old.objects.get(user_id=user.pk).otp_secret_key == LEGACY_SECRET
    finally:
        MigrationExecutor(connection).migrate(latest)


@pytest.mark.django_db
def test_consume_recovery_code_accepts_each_code_once() -> None:
    """Every issued code works exactly once, in any letter case."""
    user = UserFactory()
    codes = VerificationService.setup_2fa(user)["recovery_codes"]

    for code in codes:
        assert VerificationService.consume_recovery_code(user, f" {code.lower()} ") is True
        user.secrets.save()
        assert VerificationService.consume_recovery_code(user, code) is False

    assert UserSecretAudit.objects.filter(user=user, action_type="CONSUME").count() == len(codes)
    assert UserSecret.objects.get(user=user).otp_recovery_codes_encrypted is None


@pytest.mark.django_db
@pytest.mark.parametrize("code", ["", "   ", "WRONG", "ñññ"])
@pytest.mark.parametrize("enrolled", [True, False])
def test_consume_recovery_code_rejects_anything_else(code: str, enrolled: bool) -> None:
    """An empty vault must not accept an empty code."""
    user = UserFactory()
    if enrolled:
        VerificationService.setup_2fa(user)

    assert VerificationService.consume_recovery_code(user, code) is False


@pytest.mark.django_db
@pytest.mark.parametrize("path", ["me/2fa/setup/", "me/2fa/activate/"])
def test_two_factor_endpoints_are_throttled(path: str) -> None:
    """A six-digit token was guessable without any limit."""
    cache.clear()
    api = APIClient()
    api.force_authenticate(UserFactory())

    answers = [
        api.post(f"/api/v1/users/{path}", {"token": "000000"}, format="json").status_code
        for _ in range(6)
    ]

    cache.clear()
    assert status.HTTP_429_TOO_MANY_REQUESTS not in answers[:5]
    assert answers[5] == status.HTTP_429_TOO_MANY_REQUESTS
