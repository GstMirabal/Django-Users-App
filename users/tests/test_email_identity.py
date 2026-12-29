"""The email is one identity however it is typed, and changing it is guarded."""

import pytest
from django.core.cache import cache
from rest_framework import status
from rest_framework.test import APIClient

from users import step_up
from users.models import User

from .factories import DEFAULT_PASSWORD, UserFactory

BASE = "/api/v1/users/"

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _clean_state():
    """Clears throttle counters and step-up grants between tests."""
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def api() -> APIClient:
    """A client that reports a server error as a response."""
    return APIClient(raise_request_exception=False)


def _register(api: APIClient, email: str, username: str):
    """Submits a registration."""
    payload = {
        "email": email,
        "username": username,
        "password": DEFAULT_PASSWORD,
        "password_confirm": DEFAULT_PASSWORD,
    }
    return api.post(f"{BASE}register/", payload, format="json")


@pytest.mark.parametrize("deleted", [False, True])
@pytest.mark.parametrize(
    ("email", "username", "field"),
    [("TAKEN@example.test", "free", "email"), ("free@example.test", "taken", "username")],
)
def test_registering_a_taken_identity_is_a_client_error(
    api, email: str, username: str, field: str, deleted: bool
) -> None:
    """Letter case and soft deletion both turned the duplicate into a 500."""
    holder = UserFactory(email="taken@example.test", username="taken")
    if deleted:
        User.objects.filter(pk=holder.pk).delete()

    response = _register(api, email, username)

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert list(response.data) == [field]


def test_an_anonymised_account_releases_its_email(api) -> None:
    """The identity was rewritten, so nothing holds the address any more."""
    holder = UserFactory(email="taken@example.test", username="taken")
    User.objects.filter(pk=holder.pk).anonymize()

    assert _register(api, "taken@example.test", "taken").status_code == status.HTTP_201_CREATED


@pytest.mark.parametrize(
    "payload", [{"email": "TAKEN@example.test"}, {"username": "taken"}], ids=["email", "username"]
)
def test_updating_to_a_deleted_accounts_identity_is_a_client_error(api, payload: dict) -> None:
    """`PATCH me/` had the same gap as registration."""
    holder = UserFactory(email="taken@example.test", username="taken")
    User.objects.filter(pk=holder.pk).delete()
    user = UserFactory()
    api.force_authenticate(user)
    step_up.grant(api.get(BASE).wsgi_request, user)

    response = api.patch(f"{BASE}me/", payload, format="json")

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert list(response.data) == list(payload)
