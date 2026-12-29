"""Tells `django-axes` which account a login attempt is aimed at.

The host points `AXES_USERNAME_CALLABLE` at `account_name`. Django's login form
sends the address as `username`, and simplejwt sends it as `email`. Axes 8 reads
only one of the two keys, and axes 9 reads both but counts each spelling apart.
"""

from collections.abc import Mapping
from typing import Any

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
    name = source.get("username") or source.get("email")
    return name.lower()[:MAX_LENGTH] if isinstance(name, str) else None
