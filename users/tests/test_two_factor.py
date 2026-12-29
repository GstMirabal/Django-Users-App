"""Storage and use of two-factor material (ADR-0006)."""

from datetime import datetime
from types import SimpleNamespace

import pyotp
import pytest
from django.core.cache import cache
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from rest_framework import status
from rest_framework.test import APIClient

from users.models import User, UserSecret, UserSecretAudit
from users.serializers import UserSecretSerializer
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
        # Only a host could have stored codes: 2.x itself discarded them.
        old.objects.filter(user_id=user.pk).update(
            otp_secret_key=LEGACY_SECRET, otp_recovery_codes="AAAA1111,BBBB2222"
        )

        executor = MigrationExecutor(connection)
        executor.migrate(AFTER)
        new = executor.loader.project_state(AFTER).apps.get_model("users", "UserSecret")
        row = new.objects.get(user_id=user.pk)
        ciphertext = row.otp_secret_encrypted
        assert ciphertext != LEGACY_SECRET
        assert UserSecret(otp_secret_encrypted=ciphertext).get_sensitive_data("otp_secret") == (
            LEGACY_SECRET
        )
        codes = UserSecret(otp_recovery_codes_encrypted=row.otp_recovery_codes_encrypted)
        assert codes.get_sensitive_data("otp_recovery_codes") == "AAAA1111,BBBB2222"

        executor = MigrationExecutor(connection)
        executor.migrate(BEFORE)
        restored = old.objects.get(user_id=user.pk)
        assert restored.otp_secret_key == LEGACY_SECRET
        assert restored.otp_recovery_codes == "AAAA1111,BBBB2222"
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


@pytest.fixture
def enrolled():
    """A user with a TOTP secret, and the generator of their tokens."""
    cache.clear()
    user = UserFactory()
    yield user, pyotp.TOTP(VerificationService.setup_2fa(user)["secret"])
    cache.clear()


@pytest.mark.django_db
def test_used_token_is_refused_in_other_unicode_digits(enrolled) -> None:
    """pyotp accepts full-width digits, which the replay record did not match."""
    user, totp = enrolled
    token = totp.now()
    full_width = "".join(chr(ord(digit) + 0xFEE0) for digit in token)

    assert VerificationService.verify_2fa(user, token) is True
    assert VerificationService.verify_2fa(user, full_width) is False


@pytest.mark.django_db
def test_used_token_is_refused_for_as_long_as_it_is_valid(enrolled, monkeypatch) -> None:
    """A token lives for 90 seconds, and its use was forgotten after 60."""
    user, totp = enrolled
    start = 1_800_000_000  # The first second of a 30-second step.
    now = [start]

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls.fromtimestamp(now[0], tz)

    monkeypatch.setattr("pyotp.totp.datetime", SimpleNamespace(datetime=Clock))
    monkeypatch.setattr("time.time", lambda: now[0])
    token = totp.at(start + 30)
    assert VerificationService.verify_2fa(user, token) is True

    now[0] = start + 89
    assert totp.verify(token, valid_window=1), "the token itself is still valid"
    assert VerificationService.verify_2fa(user, token) is False


@pytest.mark.django_db
@pytest.mark.parametrize("write", ["identity data", "new enrolment"])
def test_a_vault_loaded_earlier_does_not_undo_another_write(write: str) -> None:
    """Each write saved every column, as they were when its request began."""
    user = UserFactory()
    code, *_ = VerificationService.setup_2fa(user)["recovery_codes"]
    slow_request = User.objects.select_related("secrets").get(pk=user.pk)

    if write == "identity data":
        VerificationService.consume_recovery_code(user, code)
        serializer = UserSecretSerializer(slow_request.secrets, data={"dni": "12345678Z"})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        assert VerificationService.consume_recovery_code(user, code) is False
    else:
        user.secrets.set_sensitive_data("dni", "12345678Z")
        user.secrets.save()
        VerificationService.setup_2fa(slow_request)

    assert UserSecret.objects.get(user=user).get_sensitive_data("dni") == "12345678Z"


@pytest.mark.django_db
def test_activation_is_stored_and_blocks_a_second_setup(enrolled) -> None:
    """Replacing an active second factor would need only an open session."""
    user, totp = enrolled
    api = APIClient()
    api.force_authenticate(user)

    activated = api.post("/api/v1/users/me/2fa/activate/", {"token": totp.now()})
    assert activated.status_code == status.HTTP_200_OK
    stored = User.objects.get(pk=user.pk)
    assert stored.two_factor_enabled is True

    api.force_authenticate(stored)
    repeated = api.post("/api/v1/users/me/2fa/setup/")
    assert repeated.status_code == status.HTTP_400_BAD_REQUEST
    vault = UserSecret.objects.get(user=user)
    assert vault.get_sensitive_data("otp_secret") == totp.secret


@pytest.mark.django_db
def test_a_used_token_does_not_block_another_user(enrolled) -> None:
    """Two accounts can show the same six digits at the same moment."""
    user, totp = enrolled
    other = UserFactory()
    other.secrets.set_sensitive_data("otp_secret", totp.secret)
    other.secrets.save()
    token = totp.now()

    assert VerificationService.verify_2fa(user, token) is True
    assert VerificationService.verify_2fa(other, token) is True
