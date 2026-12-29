from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING, Any

from django.apps import apps
from django.contrib.auth.base_user import BaseUserManager
from django.db import models, transaction
from django.utils import timezone

if TYPE_CHECKING:
    from django.db.models.query import QuerySet


def _anonymize_user(user: Any) -> None:
    """Erases one user's personal data. The caller owns the transaction.

    Args:
        user (Any): The user being anonymised.
    """
    if hasattr(user, "profile"):
        _clear_profile(user.profile)
    if hasattr(user, "secrets"):
        _clear_vault(user.secrets)

    address_ids = {user.billing_address_id, user.shipping_address_id} - {None}

    # `.invalid` is reserved by RFC 2606 precisely so it can never resolve, and
    # it does not stamp this app's name onto a host's permanent records — the
    # domain written here outlives the row.
    anon_email: str = f"anon_{user.id}@anonymized.invalid"
    user.is_anonymized = True
    user.email = anon_email
    user.username = anon_email  # Username = Email in this system
    user.first_name = "Anonymized"
    user.last_name = "User"
    user.last_ip_address = None
    user.suspension_reason = None
    user.billing_address = None
    user.shipping_address = None
    user.set_unusable_password()
    user.save()

    _delete_unreferenced_addresses(address_ids)


def _clear_profile(profile: Any) -> None:
    """Clears a profile and schedules the removal of its avatar file.

    `registration_data` is a free-form JSONField a host is invited to fill, so
    leaving it would let arbitrary personal data survive. `last_activity_at`
    goes too: a behavioural timestamp is still data about a person.

    Args:
        profile (Any): The profile being cleared.
    """
    if profile.avatar:
        # After commit, because a rollback cannot bring a deleted file back.
        # `robust` logs a storage failure instead of failing a finished request.
        transaction.on_commit(
            partial(profile.avatar.storage.delete, profile.avatar.name), robust=True
        )
    profile.bio = "Anonymized Data"
    profile.avatar = None
    profile.marketing_consent = False
    profile.registration_data = {}
    profile.last_activity_at = None
    profile.save()


def _clear_vault(vault: Any) -> None:
    """Clears every stored secret and its blind index.

    Args:
        vault (Any): The `UserSecret` row being cleared.
    """
    for field in (
        "dni",
        "date_of_birth",
        "phone_number",
        "verification_otp",
        "otp_secret",
        "otp_recovery_codes",
    ):
        vault.set_sensitive_data(field, None)
    vault.verification_otp_expires_at = None
    vault.phone_verified_at = None
    vault.save()


def _delete_unreferenced_addresses(address_ids: set[int]) -> None:
    """Deletes the given addresses, except those another row still uses.

    Checks every relation to `Address`, including the ones a host declares:
    deleting an address an order points at would cascade into host data.

    Args:
        address_ids (set[int]): Addresses the anonymised user no longer uses.
    """
    address_model = apps.get_model("users", "Address")
    unused = set(address_ids)
    for relation in address_model._meta.get_fields(include_hidden=True):
        if not (relation.auto_created and relation.is_relation and not relation.concrete):
            continue
        column = relation.field.name
        referencing = relation.related_model._base_manager.filter(**{f"{column}__in": unused})
        unused -= set(referencing.values_list(column, flat=True))
    address_model.objects.filter(pk__in=unused).delete()


class SoftDeleteQuerySet(models.QuerySet):
    """Custom QuerySet to implement soft deletion and anonymization logic."""

    def alive(self) -> QuerySet:
        """Returns active users (deleted_at IS NULL)."""
        return self.filter(deleted_at__isnull=True)

    def dead(self) -> QuerySet:
        """Returns deleted users (deleted_at IS NOT NULL)."""
        return self.filter(deleted_at__isnull=False)

    def anonymized(self) -> QuerySet:
        """Returns anonymized users."""
        return self.filter(is_anonymized=True)

    def delete(self) -> int:
        """Performs a soft delete.

        Propagates the deletion timestamp to related UserProfile and UserSecret models.

        Returns:
            int: The number of rows updated in the main model.
        """
        now = timezone.now()
        with transaction.atomic():
            # Propagation to related models (Lazy loading to avoid circular imports)
            UserProfile = apps.get_model("users", "UserProfile")
            UserSecret = apps.get_model("users", "UserSecret")

            # Update satellite tables
            UserProfile.objects.filter(user__in=self).update(deleted_at=now)
            UserSecret.objects.filter(user__in=self).update(deleted_at=now)

            # Update users
            return self.update(deleted_at=now)

    def restore(self) -> int:
        """Restores deleted users by clearing deleted_at.

        Does not allow restoration if the user is anonymized.

        Returns:
            int: The number of rows restored.
        """
        # Filter non-anonymized records for restoration
        restorable: QuerySet = self.filter(is_anonymized=False)

        with transaction.atomic():
            UserProfile = apps.get_model("users", "UserProfile")
            UserSecret = apps.get_model("users", "UserSecret")

            UserProfile.objects.filter(user__in=restorable).update(deleted_at=None)
            UserSecret.objects.filter(user__in=restorable).update(deleted_at=None)

            return restorable.update(deleted_at=None)

    @transaction.atomic
    def anonymize(self) -> None:
        """Irreversibly erases the personal data of every user in the set.

        Rewrites the identity, clears the profile and the vault, drops postal
        addresses nothing else uses, and soft-deletes the row. The avatar file
        is removed once the transaction commits. `UserSecretAudit` rows keep
        their source IP: they are the security trail of sensitive writes.

        Repeating it is safe, and is how a host clears what an earlier version
        left behind: `User.audit_objects.filter(is_anonymized=True).anonymize()`.
        """
        users = list(self)
        for user in users:
            _anonymize_user(user)

        # By primary key: the rewrite above may have moved the rows out of
        # this queryset's own filter, such as `filter(email=...)`. Rows deleted
        # earlier keep their original deletion date.
        unfiltered = type(self)(self.model, using=self._db)
        unfiltered.filter(pk__in=[user.pk for user in users]).alive().delete()

    def hard_delete(self) -> tuple[int, dict[str, int]]:
        """Performs a real physical deletion (SQL DELETE)."""
        return super().delete()


class CustomUserManager(BaseUserManager.from_queryset(SoftDeleteQuerySet)):
    """Custom user manager supporting email login and soft deletion.

    `get_queryset()` hides soft-deleted rows, so this manager deliberately does
    NOT set `use_in_migrations`. It did until Sprint #004, which meant a data
    migration reaching for `User.objects` silently skipped every deleted row —
    a filtered manager and migration use are a pairing Django's documentation
    warns against. Migrations that need every row use `audit_objects`.
    """

    def _create_user(
        self,
        email: str,
        username: str,
        password: str | None,
        registration_metadata: dict[str, Any] | None = None,
        **extra_fields: Any,
    ) -> Any:
        """Internal method to create and save a user.

        Satellite models are provisioned by the `post_save` receiver, which
        reads `_registration_metadata` off the instance. That attribute has to
        be set before `save()`, so it is accepted here rather than left to a
        caller that never gets to touch the instance in between.

        Args:
            email (str): Login identifier; normalised and lowercased.
            username (str): Display identifier.
            password (str | None): Raw password, or None for an unusable one.
            registration_metadata (dict[str, Any] | None): Context stored on
                the new profile, such as the caller's language preference.
            **extra_fields (Any): Further model fields.

        Returns:
            Any: The created user instance.

        Raises:
            ValueError: If email or username is empty.
        """
        if not email:
            raise ValueError("The email must be set")
        if not username:
            raise ValueError("The username must be set")

        email = self.normalize_email(email).lower()

        with transaction.atomic():
            user = self.model(email=email, username=username, **extra_fields)
            user._registration_metadata = registration_metadata or {}
            user.set_password(password)
            user.save(using=self._db)
            return user

    def create_user(
        self,
        email: str,
        username: str,
        password: str | None = None,
        registration_metadata: dict[str, Any] | None = None,
        **extra_fields: Any,
    ) -> Any:
        """Creates a standard user.

        Args:
            email (str): Login identifier.
            username (str): Display identifier.
            password (str | None): Raw password.
            registration_metadata (dict[str, Any] | None): Context stored on
                the new profile.
            **extra_fields (Any): Further model fields.

        Returns:
            Any: The created user instance.
        """
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, username, password, registration_metadata, **extra_fields)

    def create_superuser(
        self,
        email: str,
        username: str,
        password: str | None = None,
        **extra_fields: Any,
    ) -> Any:
        """Creates a superuser with strict permission validation."""
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")

        return self._create_user(email, username, password, **extra_fields)

    def get_queryset(self) -> QuerySet:
        """Overrides get_queryset to use SoftDeleteQuerySet.

        Hides deleted/anonymized records by default.
        """
        return super().get_queryset().alive()


class AuditQuerySet(SoftDeleteQuerySet):
    """Audit QuerySet that blocks physical deletion."""

    def hard_delete(self) -> None:
        """Blocks physical deletion to preserve historical integrity.

        Raises:
            NotImplementedError: Always, as hard delete is prohibited.
        """
        raise NotImplementedError(
            "Hard delete is not allowed in AuditManager to preserve historical data integrity."
        )


class AuditManager(models.Manager):
    """Audit Manager: Total access including deleted and anonymized records."""

    def get_queryset(self) -> QuerySet:
        """Returns the full QuerySet without visibility filters."""
        return AuditQuerySet(self.model, using=self._db)

    def identity_taken(self, field: str, value: str, exclude_pk: Any = None) -> bool:
        """Reports whether any stored account holds an email or username.

        The database constraint covers soft-deleted rows, which the default
        manager hides, so a check through that manager lets a duplicate reach
        the constraint and fail there.

        Args:
            field (str): Either `"email"` or `"username"`.
            value (str): The value to look for.
            exclude_pk (Any): The account being edited, if any.

        Returns:
            bool: True when another account holds the value.
        """
        return self.get_queryset().filter(**{field: value}).exclude(pk=exclude_pk).exists()
