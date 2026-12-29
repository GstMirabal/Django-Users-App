"""The email is one identity however it is typed, and changing it is guarded."""

import pytest
from django.core.cache import cache
from rest_framework import status
from rest_framework.test import APIClient

from users import step_up
from users.events import verification_code_issued
from users.models import User

from .factories import DEFAULT_PASSWORD, UserFactory, VerifiedUserFactory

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


@pytest.fixture
def issued():
    """Collects the verification codes announced during a test."""
    codes: list[tuple[str, str]] = []

    def receive(sender, user, code, **kwargs) -> None:
        codes.append((user.email, code))

    verification_code_issued.connect(receive)
    yield codes
    verification_code_issued.disconnect(receive)


def test_email_change_requires_step_up(api, issued) -> None:
    """A stolen session could move the account to another address."""
    user = VerifiedUserFactory()
    api.force_authenticate(user)

    response = api.patch(f"{BASE}me/", {"email": "new@example.test"}, format="json")

    assert response.status_code == status.HTTP_403_FORBIDDEN
    stored = User.objects.get(pk=user.pk)
    assert (stored.email, stored.is_verified) == (user.email, True)
    assert issued == []


def test_email_change_must_be_verified_again(api, issued) -> None:
    """The verified flag belonged to the address that was replaced."""
    user = VerifiedUserFactory()
    api.force_authenticate(user)
    api.post(f"{BASE}me/reauth/", {"password": DEFAULT_PASSWORD}, format="json")

    response = api.patch(f"{BASE}me/", {"email": "New@example.test"}, format="json")

    assert response.status_code == status.HTTP_200_OK
    assert response.data["is_verified"] is False
    [(address, code)] = issued
    assert address == "new@example.test"
    api.post(f"{BASE}verify/", {"email": address, "code": code}, format="json")
    assert User.objects.get(pk=user.pk).is_verified is True


@pytest.mark.parametrize("change", ["username", "same email"])
def test_other_account_updates_need_no_step_up(api, issued, change: str) -> None:
    """Only a different address is guarded, and letter case is no difference."""
    user = VerifiedUserFactory()
    api.force_authenticate(user)
    body = {"username": "renamed"} if change == "username" else {"email": user.email.upper()}

    response = api.patch(f"{BASE}me/", body, format="json")

    assert response.status_code == status.HTTP_200_OK
    assert User.objects.get(pk=user.pk).is_verified is True
    assert issued == []
