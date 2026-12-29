from __future__ import annotations

import logging
import secrets as secrets_module
import string
from datetime import timedelta
from typing import TYPE_CHECKING, TypedDict

import pyotp
from django.apps import apps
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import transaction
from django.utils import timezone

from .defaults import two_factor_issuer_name, verification_otp_ttl_minutes
from .events import verification_code_issued

if TYPE_CHECKING:
    from .models.user import User

logger = logging.getLogger(__name__)

TOTP_DRIFT_STEPS = 1
# How long one token stays valid: its own 30-second step plus the drift on each
# side. Forgetting a used token any sooner would let it be accepted again.
TOTP_LIFETIME_SECONDS = 30 * (2 * TOTP_DRIFT_STEPS + 1)
UserModel = get_user_model()


class Setup2FAResult(TypedDict):
    secret: str
    otp_uri: str
    recovery_codes: list[str]


class VerificationService:
    """
    Tactical service for identity verification and 2FA orchestration.
    """

    @staticmethod
    def generate_otp(length: int = 6) -> str:
        """Generates a numeric one-time code.

        Uses `secrets`, not `random`: the latter is a Mersenne Twister, whose
        output is predictable from a handful of observed values. This code
        gates account verification.

        Args:
            length (int): Number of digits to produce.

        Returns:
            str: The generated code.
        """
        return "".join(secrets_module.choice(string.digits) for _ in range(length))

    @staticmethod
    def initialize_verification_flow(user: User) -> str:
        """Issues a verification code and stores it encrypted, with an expiry.

        The code lives in its own encrypted column (ADR-0004). It previously
        borrowed a credential column and wrote there in plaintext, destroying
        whatever the user had stored.

        Delivery belongs to the host: `verification_code_issued` is sent with
        the plaintext, and a project connects whatever channel it uses. Nothing
        here sends mail. The stored column is never read back, so that signal
        and this return value are the only readable copies that exist.

        Args:
            user (User): The user being verified.

        Returns:
            str: The plaintext code, for a direct caller that prefers not to
                use the signal.
        """
        otp = VerificationService.generate_otp()
        expires_at = timezone.now() + timedelta(minutes=verification_otp_ttl_minutes())

        user.secrets.set_sensitive_data("verification_otp", otp)
        user.secrets.verification_otp_expires_at = expires_at
        user.secrets.save(
            update_fields=["verification_otp_encrypted", "verification_otp_expires_at"]
        )

        # The code itself is never logged: it is a live credential, and
        # application logs are shipped off-host.
        logger.debug("Verification code issued for user %s", user.pk)

        # Announced rather than delivered. This app does not know how a given
        # project reaches its users, and the stored column is encrypted and
        # never read back, so this signal carries the only readable copy that
        # will ever exist. A project with no receiver connected is warned by
        # the `users.W001` system check.
        verification_code_issued.send(sender=type(user), user=user, code=otp, expires_at=expires_at)
        return otp

    @staticmethod
    def verify_account(user: User, code: str) -> bool:
        """Validates a verification code and marks the account verified.

        Args:
            user (User): The user presenting the code.
            code (str): The code supplied by the caller.

        Returns:
            bool: True when the code matched and had not expired.
        """
        stored = user.secrets.get_sensitive_data("verification_otp")
        expires_at = user.secrets.verification_otp_expires_at

        if not stored or not expires_at:
            return False

        if timezone.now() > expires_at:
            logger.info("Expired verification code presented for user %s", user.pk)
            return False

        # Constant-time comparison: the code is short and guessable enough that
        # a timing side channel is worth closing.
        # Bytes, because `compare_digest` raises TypeError on non-ASCII text.
        if not secrets_module.compare_digest(stored.encode(), code.encode()):
            logger.warning("Invalid verification code presented for user %s", user.pk)
            return False

        user.is_verified = True
        user.secrets.set_sensitive_data("verification_otp", None)
        user.secrets.verification_otp_expires_at = None
        user.save(update_fields=["is_verified"])
        user.secrets.save(
            update_fields=["verification_otp_encrypted", "verification_otp_expires_at"]
        )

        VerificationService._audit(user, "verification_otp", "VERIFY")
        return True

    @staticmethod
    def _audit(user: User, field: str, action: str) -> None:
        """Appends an entry to the immutable secret-audit trail.

        Args:
            user (User): Subject of the event.
            field (str): Which secret field the event concerns.
            action (str): Short action verb.
        """
        audit_model = apps.get_model("users", "UserSecretAudit")
        audit_model.objects.create(user=user, field_affected=field, action_type=action)

    @staticmethod
    def setup_2fa(user: User) -> Setup2FAResult:
        """Initialises a TOTP secret and generates recovery codes.

        Args:
            user (User): The account enrolling in two-factor authentication.

        Returns:
            Setup2FAResult: The secret, its provisioning URI, and the plaintext
                recovery codes, which the caller must show once and never again.
        """
        secret = pyotp.random_base32()

        # Generate 8 recovery codes (8 chars each)
        alphabet = string.ascii_uppercase + string.digits
        recovery_list = [
            "".join(secrets_module.choice(alphabet) for _ in range(8)) for _ in range(8)
        ]

        user.secrets.set_sensitive_data("otp_secret", secret)
        # Store as encrypted CSV
        user.secrets.set_sensitive_data("otp_recovery_codes", ",".join(recovery_list))
        user.secrets.save_sensitive_data("otp_secret", "otp_recovery_codes")

        otp_uri = pyotp.totp.TOTP(secret).provisioning_uri(
            name=user.email, issuer_name=two_factor_issuer_name()
        )

        return {"secret": secret, "otp_uri": otp_uri, "recovery_codes": recovery_list}

    @staticmethod
    def verify_2fa(user: User, token: str) -> bool:
        """Validates a TOTP token, accepting each one only once.

        Args:
            user (User): The account presenting the token.
            token (str): The six-digit token. One step of clock drift is
                tolerated in either direction.

        Returns:
            bool: True when the token was valid and had not been used.
        """
        # pyotp treats other Unicode digits as equal to 0-9. Without this check
        # a used token was accepted again in full-width digits, because the
        # replay record is keyed by the text.
        if not (token.isascii() and token.isdigit()):
            return False

        secret = user.secrets.get_sensitive_data("otp_secret")
        if not secret or not pyotp.TOTP(secret).verify(token, valid_window=TOTP_DRIFT_STEPS):
            return False

        # `add` writes only when the key is absent, so two concurrent requests
        # cannot both spend one token.
        if not cache.add(f"totp_used_{user.id}_{token}", True, timeout=TOTP_LIFETIME_SECONDS):
            logger.warning("TOTP replay attempt for user %s", user.id)
            return False
        return True

    @staticmethod
    @transaction.atomic
    def consume_recovery_code(user: User, code: str) -> bool:
        """Redeems a recovery code, which stops working once accepted.

        No endpoint calls this. Asking for a second factor at login belongs to
        the host project, which calls this method when the user has lost the
        authenticator (ADR-0006).

        Args:
            user (User): The account presenting the code.
            code (str): The code supplied by the caller. Case and surrounding
                whitespace are ignored.

        Returns:
            bool: True when the code was valid and has now been spent.
        """
        candidate = code.strip().upper().encode()

        # The row lock stops two concurrent requests from spending one code.
        vault = apps.get_model("users", "UserSecret").objects.select_for_update().get(user=user)
        codes = (vault.get_sensitive_data("otp_recovery_codes") or "").split(",")
        remaining = [
            stored
            for stored in codes
            if not secrets_module.compare_digest(stored.encode(), candidate)
        ]
        if not candidate or len(remaining) == len(codes):
            logger.warning("Invalid recovery code presented for user %s", user.pk)
            return False

        vault.set_sensitive_data("otp_recovery_codes", ",".join(remaining) or None)
        vault.save_sensitive_data("otp_recovery_codes")
        VerificationService._audit(user, "otp_recovery_codes", "CONSUME")

        # Without this, a later save() of the caller's cached vault would
        # restore the spent code.
        user.secrets.refresh_from_db(fields=["otp_recovery_codes_encrypted"])
        return True
