"""A malformed body is a client error on every action that reads one."""

from typing import Any

import pytest
from django.core.cache import cache
from rest_framework import status
from rest_framework.test import APIClient

from users import step_up
from users.models import User
from users.services import VerificationService

from .factories import DEFAULT_PASSWORD, VerifiedUserFactory

BASE = "/api/v1/users/"

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _clean_state():
    """Clears throttle counters and step-up grants between tests."""
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def user() -> User:
    """A verified user holding a step-up grant and a pending 2FA enrolment."""
    user = VerifiedUserFactory()
    VerificationService.setup_2fa(user)
    cache.set(step_up._cache_key(user.pk), step_up.timezone.now().isoformat())
    return user


@pytest.fixture
def api(user) -> APIClient:
    """An authenticated client that reports a server error as a response."""
    client = APIClient(raise_request_exception=False)
    client.force_authenticate(user)
    return client


@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("verify/", {"email": ["x"], "code": "123456"}),
        ("verify/", {"email": "x@example.test", "code": ["123456"]}),
        ("verify/", ["not", "an", "object"]),
        ("me/reauth/", {"password": ["x"]}),
        ("me/reauth/", ["not", "an", "object"]),
        ("me/2fa/activate/", {"token": {"a": 1}}),
        ("me/2fa/activate/", ["not", "an", "object"]),
        ("me/anonymize/", {"confirmation": ["x"]}),
        ("me/anonymize/", ["not", "an", "object"]),
    ],
)
def test_malformed_body_is_a_client_error(api, path: str, body: Any) -> None:
    """Each of these answered 500, or compared a value of the wrong type."""
    assert api.post(BASE + path, body, format="json").status_code == status.HTTP_400_BAD_REQUEST


def test_verification_accepts_the_email_in_any_case(api, user) -> None:
    """The stored address is lowercase; the caller's spelling may not be."""
    code = VerificationService.initialize_verification_flow(user)

    response = api.post(f"{BASE}verify/", {"email": user.email.upper(), "code": code})

    assert response.status_code == status.HTTP_200_OK


def test_reauth_keeps_spaces_around_the_password(api, user) -> None:
    """A surrounding space is part of the password."""
    user.set_password(f" {DEFAULT_PASSWORD} ")
    user.save()

    ok = api.post(f"{BASE}me/reauth/", {"password": f" {DEFAULT_PASSWORD} "}, format="json")
    trimmed = api.post(f"{BASE}me/reauth/", {"password": DEFAULT_PASSWORD}, format="json")

    assert ok.status_code == status.HTTP_200_OK
    assert trimmed.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.parametrize("prefix", ["delete", "DELETE"])
def test_anonymize_with_the_right_confirmation(api, user, prefix: str) -> None:
    """The happy path had no test at all."""
    body = {"confirmation": f"{prefix} {user.email}"}

    assert api.post(f"{BASE}me/anonymize/", body).status_code == status.HTTP_200_OK
    assert User.audit_objects.get(pk=user.pk).is_anonymized is True


@pytest.mark.parametrize("body", [{}, {"confirmation": ""}, {"confirmation": "delete"}])
def test_anonymize_without_the_confirmation_is_refused(api, user, body: dict) -> None:
    """Nothing is erased when the sentence does not match."""
    response = api.post(f"{BASE}me/anonymize/", body, format="json")

    assert response.status_code == status.HTTP_403_FORBIDDEN
    assert User.objects.filter(pk=user.pk).exists()
