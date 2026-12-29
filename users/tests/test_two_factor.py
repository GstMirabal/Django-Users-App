"""Storage and use of two-factor material (ADR-0006)."""

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

from users.models import UserSecret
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
