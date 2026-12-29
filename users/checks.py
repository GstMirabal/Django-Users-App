"""System checks for host configuration this app cannot supply itself.

Each one covers a setting whose absence produces no exception, only silently
degraded behaviour. That is precisely the class of defect a system check is
for: it fails at `manage.py check`, which CI runs, rather than in production
where the symptom is something not happening.
"""

from typing import Any

from django.apps import apps
from django.conf import settings
from django.core.checks import CheckMessage, register
from django.core.checks import Warning as DjangoWarning

from .events import verification_code_issued


@register()
def check_verification_delivery_is_wired(app_configs: Any, **kwargs: Any) -> list[CheckMessage]:
    """Warn when nothing listens for `verification_code_issued`.

    The app announces the code and does not deliver it, so with no receiver
    connected, registration completes and the account can never be verified —
    the plaintext exists only inside that signal, and the stored column is
    encrypted and never read back.

    Nothing raises in that state, which is why it is worth a check.

    Args:
        app_configs: Unused; the check is not per-app.
        **kwargs: Additional arguments passed by Django's check framework.

    Returns:
        list[CheckMessage]: A single `users.W001` when no receiver is
            connected, an empty list otherwise.
    """
    if verification_code_issued.has_listeners():
        return []
    return [
        DjangoWarning(
            "Nothing is connected to the `verification_code_issued` signal, so "
            "verification codes are issued and never delivered.",
            hint=(
                "Connect a receiver in your project and send the code however "
                "you reach users:\n\n"
                "    from django.dispatch import receiver\n"
                "    from users.events import verification_code_issued\n\n"
                "    @receiver(verification_code_issued)\n"
                "    def deliver(sender, user, code, expires_at, **kwargs):\n"
                "        send_mail(..., recipient_list=[user.email])\n\n"
                "See docs/contracts/USERS_CONTRACT.md, 'Host requirements'."
            ),
            id="users.W001",
        )
    ]


def _axes_is_active() -> bool:
    """Tells whether the host runs `django-axes`, however it is listed."""
    return apps.is_installed("axes") and getattr(settings, "AXES_ENABLED", True)


@register()
def check_axes_names_the_account(app_configs: Any, **kwargs: Any) -> list[CheckMessage]:
    """Warn when `django-axes` has no reliable way to name the account.

    Django's `AuthenticationForm` sends the address as `username` and simplejwt
    sends it as `email`. Without a callable, the logins that axes can name depend
    on its version and on `AXES_USERNAME_FORM_FIELD`. The others are stored with
    `username=None`, so their lockout does not follow the account. Letter case
    also splits one address into several counters. Nothing raises.

    A callable of the host's own is accepted without judging what it returns.

    Args:
        app_configs: Unused; the check is not per-app.
        **kwargs: Additional arguments passed by Django's check framework.

    Returns:
        list[CheckMessage]: A single `users.W002` when axes is active and
            `AXES_USERNAME_CALLABLE` is unset, an empty list otherwise.
    """
    if not _axes_is_active() or getattr(settings, "AXES_USERNAME_CALLABLE", None):
        return []
    return [
        DjangoWarning(
            "AXES_USERNAME_CALLABLE is not set, so django-axes may store failed "
            "logins with username=None, and counts each spelling of an address "
            "apart. Lockout may not follow the account.",
            hint=(
                'Set AXES_USERNAME_CALLABLE = "users.lockout.account_name" in your '
                "settings. "
                "See docs/contracts/USERS_CONTRACT.md, 'Host requirements'."
            ),
            id="users.W002",
        )
    ]


@register()
def check_axes_lockout_scope_is_chosen(app_configs: Any, **kwargs: Any) -> list[CheckMessage]:
    """Warn when lockout is per IP only because the host never chose.

    The default of `AXES_LOCKOUT_PARAMETERS` is `["ip_address"]`: one user who
    fails too often locks out everyone behind the same address. A host that sets
    that same value has chosen it and is not warned.

    Args:
        app_configs: Unused; the check is not per-app.
        **kwargs: Additional arguments passed by Django's check framework.

    Returns:
        list[CheckMessage]: A single `users.W003` when axes is active and the
            settings module does not name the setting, an empty list otherwise.
    """
    if (
        not _axes_is_active()
        or settings.is_overridden("AXES_LOCKOUT_PARAMETERS")
        # Axes derives another value from its older settings, which are a choice.
        or settings.AXES_LOCKOUT_PARAMETERS != ["ip_address"]
    ):
        return []
    return [
        DjangoWarning(
            "AXES_LOCKOUT_PARAMETERS is not set, so django-axes locks by IP "
            "address: one user can lock out everyone behind the same one.",
            hint=(
                'Set AXES_LOCKOUT_PARAMETERS = [["username", "ip_address"]] in your '
                'settings, or ["ip_address"] to keep this behaviour on purpose. '
                "See docs/contracts/USERS_CONTRACT.md, 'Host requirements'."
            ),
            id="users.W003",
        )
    ]
