"""Tells `django-axes` which account a login attempt is aimed at.

The host points `AXES_USERNAME_CALLABLE` at `account_name`. Django's login form
sends the address as `username`, simplejwt sends it as `email`, and axes itself
uses the key named by `AXES_USERNAME_FORM_FIELD`. All three have to give the same
name, or failures are stored under one and looked up under another.
"""

from collections.abc import Mapping
from typing import Any

from django.conf import settings
from django.http import HttpRequest

# Size of the column where axes stores the name. Version 8.3 does not shorten a
# longer value, and PostgreSQL rejects it.
MAX_LENGTH = 255


def account_name(request: HttpRequest, credentials: Mapping[str, Any] | None = None) -> str | None:
    """Returns the address that a login attempt names, in lowercase.

    Letter case is dropped because stored emails are lowercase. Otherwise each
    spelling of one address would get its own allowance of attempts.

    Args:
        request (HttpRequest): The login request. Read only when axes has no
            credentials to pass.
        credentials (Mapping[str, Any] | None): What the login view gave to
            `authenticate()`.

    Returns:
        str | None: The address, or None when the attempt names none.
    """
    source = credentials or getattr(request, "data", None) or getattr(request, "POST", None)
    if not isinstance(source, Mapping):
        return None
    keys = (str(getattr(settings, "AXES_USERNAME_FORM_FIELD", "username")), "username", "email")
    name = next((source.get(key) for key in keys if source.get(key)), None)
    return name.lower()[:MAX_LENGTH] if isinstance(name, str) else None
