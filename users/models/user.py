import uuid
from typing import Any

from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils.translation import gettext_lazy as _

from ..managers import AuditManager, CustomUserManager


class Address(models.Model):
    """Reusable model for storing postal addresses."""

    street_address = models.CharField(_("Street address"), max_length=255)
    address_line_2 = models.CharField(
        _("Address line 2"),
        max_length=255,
        blank=True,
        null=True,
        help_text=_("Apartment, unit, building, floor, etc."),
    )
    city = models.CharField(_("City"), max_length=100)
    postal_code = models.CharField(_("Postal code"), max_length=20)
    country = models.CharField(_("Country"), max_length=100)
    state_province = models.CharField(_("State / Province"), max_length=100, blank=True, null=True)

    class Meta:
        app_label = "users"
        verbose_name = _("Address")
        verbose_name_plural = _("Addresses")

    def __str__(self) -> str:
        return f"{self.street_address}, {self.city}"


class User(AbstractUser):
    """Account model keyed on email, with a UUID primary key.

    Replaces Django's default User, so a host project must set
    ``AUTH_USER_MODEL = "users.User"`` before its first migration.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(_("Email address"), unique=True)
    username = models.CharField(
        _("Username"),
        max_length=150,
        unique=True,
        help_text=_("Required. 150 characters or fewer."),
        error_messages={"unique": _("A user with that username already exists.")},
    )

    updated_at = models.DateTimeField(_("Updated at"), auto_now=True)
    last_ip_address = models.GenericIPAddressField(_("Last IP address"), blank=True, null=True)
    password_changed_at = models.DateTimeField(_("Last password change"), blank=True, null=True)
    failed_login_attempts = models.PositiveIntegerField(_("Failed login attempts"), default=0)
    is_anonymized = models.BooleanField(_("Is anonymized"), default=False)
    deleted_at = models.DateTimeField(_("Deleted at"), blank=True, null=True, default=None)
    is_verified = models.BooleanField(_("Email verified"), default=False)
    two_factor_enabled = models.BooleanField(_("2FA active"), default=False)
    is_suspended = models.BooleanField(
        _("Is suspended"),
        default=False,
        help_text=_(
            "Suspending an account also deactivates it. To lift the suspension, "
            "clear this box and tick 'active' again."
        ),
    )

    suspension_reason = models.TextField(_("Suspension reason"), blank=True, null=True)

    billing_address = models.ForeignKey(
        Address,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="users_billing",
        verbose_name=_("Billing address"),
    )
    shipping_address = models.ForeignKey(
        Address,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="users_shipping",
        verbose_name=_("Shipping address"),
    )

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username"]

    objects = CustomUserManager()
    audit_objects = AuditManager()

    class Meta:
        app_label = "users"
        verbose_name = _("User")
        verbose_name_plural = _("Users")
        indexes = [
            models.Index(fields=["email"]),
            models.Index(fields=["username"]),
        ]

    def __str__(self) -> str:
        return self.email

    def clean(self) -> None:
        """Lowercases the email, so a form stores it as the manager does.

        Lookups compare the lowercase address. An account saved from the admin
        site with capitals in it could not be found by the API.
        """
        super().clean()
        self.email = self.email.lower()

    def save(self, **kwargs: Any) -> None:
        """Saves the account, deactivating it first when it is suspended.

        Django's login backend and simplejwt both refuse an inactive user, so
        tying the two flags makes a suspension effective in every host without
        extra configuration (ADR-0007). `QuerySet.update()` bypasses this.

        Args:
            **kwargs (Any): Forwarded to `Model.save()`.
        """
        deactivated = self.is_suspended and self.is_active
        if deactivated:
            self.is_active = False
        if deactivated and kwargs.get("update_fields") is not None:
            kwargs["update_fields"] = {*kwargs["update_fields"], "is_active"}
        super().save(**kwargs)

    def reinstate(self) -> None:
        """Lifts a suspension and lets the account sign in again."""
        self.is_suspended = False
        self.suspension_reason = None
        self.is_active = True
        self.save(update_fields=["is_suspended", "suspension_reason", "is_active", "updated_at"])
