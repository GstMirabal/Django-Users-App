"""The account name given to `django-axes`, for every shape of login."""

from types import SimpleNamespace

import pytest
from django.http import QueryDict

from users.lockout import account_name


@pytest.mark.parametrize(
    ("credentials", "data", "expected"),
    [
        ({"username": "Ana@example.test"}, None, "ana@example.test"),
        ({"email": "Ana@example.test"}, {"username": "other"}, "ana@example.test"),
        (None, {"email": "Ana@example.test"}, "ana@example.test"),
        (None, [1], None),
        (None, None, None),
        ({"username": ["a"]}, None, None),
        ({"email": "a" * 300}, None, "a" * 255),
    ],
)
def test_account_name_reads_any_login(credentials, data, expected) -> None:
    """The value ends in a 255-character column, whatever the client sent."""
    request = SimpleNamespace(data=data, POST=QueryDict())
    assert account_name(request, credentials) == expected
