"""Tests that failed password attempts are counted against the right account.

Two paths reach brute-force protection, and each had its own defect.

`/me/reauth/` called `user.check_password()` directly. `AxesBackend` sits first
in `AUTHENTICATION_BACKENDS` and only counts attempts routed through it, so this
endpoint — a password oracle available to anyone holding a valid token — sat
entirely outside lockout, limited only by the 5/min throttle.

A login view reaches axes with the address under a key of its own choosing:
`username` from Django's `AuthenticationForm`, `email` from simplejwt. Without
`AXES_USERNAME_CALLABLE`, which of them axes can name depends on its version and
on `AXES_USERNAME_FORM_FIELD`. Nothing raises, which is what makes it worth a
test, and worth running on both versions.
"""

import pytest
from axes.models import AccessAttempt
from django.conf import settings
from django.core.cache import cache
from django.test import Client
from rest_framework import status
from rest_framework.test import APIRequestFactory
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView

from .factories import DEFAULT_PASSWORD, VerifiedUserFactory

REAUTH_URL = "/api/v1/users/me/reauth/"


@pytest.fixture(autouse=True)
def _clean_state():
    """Clears throttle counters and step-up grants between tests."""
    cache.clear()
    yield
    cache.clear()


def _bearer(user) -> dict[str, str]:
    """Builds the Authorization header for a stateless JWT client."""
    access = RefreshToken.for_user(user).access_token
    return {"HTTP_AUTHORIZATION": f"Bearer {access}"}


@pytest.mark.django_db
def test_failed_reauth_is_recorded_by_axes() -> None:
    """A failed attempt must reach the Axes backend, not just return 403."""
    user = VerifiedUserFactory()
    client = Client()

    response = client.post(
        REAUTH_URL,
        {"password": "wrong-password"},
        content_type="application/json",
        **_bearer(user),
    )

    assert response.status_code == status.HTTP_403_FORBIDDEN
    assert AccessAttempt.objects.exists(), (
        "Axes recorded nothing; the endpoint is bypassing the authentication "
        "backend and therefore brute-force protection"
    )


@pytest.mark.django_db
def test_successful_reauth_records_no_failure() -> None:
    """A correct password must not accrue lockout counters."""
    user = VerifiedUserFactory()
    client = Client()

    response = client.post(
        REAUTH_URL,
        {"password": DEFAULT_PASSWORD},
        content_type="application/json",
        **_bearer(user),
    )

    assert response.status_code == status.HTTP_200_OK
    assert not AccessAttempt.objects.filter(username=user.email).exists()


@pytest.mark.django_db
def test_django_login_form_failures_are_recorded_against_the_account() -> None:
    """A failure through Django's own login form must name the account.

    Recorded as `username=None`, lockout degrades from per-account to per-IP:
    one attacker locks out every legitimate user behind a shared address, and
    `AXES_RESET_ON_SUCCESS` never matches the row it should clear. Nothing
    raises, so the only visible symptom is the stored attempt itself.
    """
    user = VerifiedUserFactory()
    client = Client()

    client.post("/admin/login/", {"username": user.email, "password": "wrong-password"})

    recorded = list(AccessAttempt.objects.values_list("username", flat=True))
    assert recorded == [user.email], (
        f"Axes stored {recorded} instead of ['{user.email}']; the host is "
        "missing AXES_USERNAME_CALLABLE and brute-force "
        "protection has degraded from per-account to per-IP"
    )


@pytest.mark.django_db
def test_missing_password_is_a_bad_request() -> None:
    """An absent password is a client error, not a failed credential."""
    user = VerifiedUserFactory()
    client = Client()

    response = client.post(REAUTH_URL, {}, content_type="application/json", **_bearer(user))

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert not AccessAttempt.objects.exists()


def _token_login(email: str, password: str) -> int:
    """Logs in as simplejwt does, whatever URL the host gives that view."""
    request = APIRequestFactory().post(
        "/token/", {"email": email, "password": password}, format="json"
    )
    return TokenObtainPairView.as_view()(request).status_code


@pytest.mark.django_db
def test_token_login_failures_lock_only_their_own_account() -> None:
    """Every account shared one counter per IP, so one could lock out all."""
    target, neighbour = VerifiedUserFactory(), VerifiedUserFactory()

    for _ in range(settings.AXES_FAILURE_LIMIT):
        _token_login(target.email, "wrong-password")

    assert set(AccessAttempt.objects.values_list("username", flat=True)) == {target.email}
    assert _token_login(target.email, DEFAULT_PASSWORD) == status.HTTP_401_UNAUTHORIZED
    assert _token_login(neighbour.email, DEFAULT_PASSWORD) == status.HTTP_200_OK


@pytest.mark.django_db
def test_both_logins_and_every_spelling_share_one_allowance() -> None:
    """Otherwise switching login or letter case would renew the attempts."""
    user = VerifiedUserFactory()
    client = Client()

    for attempt in range(settings.AXES_FAILURE_LIMIT):
        if attempt % 2:
            _token_login(user.email.upper(), "wrong-password")
        else:
            client.post("/admin/login/", {"username": user.email.title(), "password": "wrong"})

    assert set(AccessAttempt.objects.values_list("username", flat=True)) == {user.email}
    assert _token_login(user.email, DEFAULT_PASSWORD) == status.HTTP_401_UNAUTHORIZED


@pytest.mark.parametrize("form_field", ["username", "email", "login"])
@pytest.mark.django_db
def test_lockout_holds_for_any_axes_form_field(settings, form_field: str) -> None:
    """Axes looks the account up under this key, so it must find the same name."""
    settings.AXES_USERNAME_FORM_FIELD = form_field
    user = VerifiedUserFactory(is_staff=True)

    def log_in(password: str) -> int:
        data = {"username": user.email, "password": password}
        return Client().post("/admin/login/", data).status_code

    for _ in range(settings.AXES_FAILURE_LIMIT):
        log_in("wrong-password")

    assert log_in(DEFAULT_PASSWORD) == status.HTTP_429_TOO_MANY_REQUESTS
