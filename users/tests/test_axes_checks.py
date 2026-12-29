"""When `users.W002` and `users.W003` warn about the host's axes settings."""

from unittest.mock import patch

import pytest

from users.checks import check_axes_lockout_scope_is_chosen, check_axes_names_the_account


@pytest.mark.parametrize(
    ("installed", "enabled", "expected"),
    [(True, True, ["users.W002"]), (True, False, []), (False, True, [])],
)
def test_username_check_only_concerns_an_active_axes(
    settings, installed: bool, enabled: bool, expected: list[str]
) -> None:
    """Asks the app registry, which also knows axes by its config path."""
    settings.AXES_USERNAME_CALLABLE = None
    settings.AXES_ENABLED = enabled
    with patch("users.checks.apps.is_installed", return_value=installed):
        assert [m.id for m in check_axes_names_the_account(None)] == expected


@pytest.mark.parametrize(
    ("chosen", "value", "expected"),
    [
        (False, ["ip_address"], ["users.W003"]),
        (True, ["ip_address"], []),
        (False, ["username"], []),
        (True, [["username", "ip_address"]], []),
    ],
)
def test_per_ip_lockout_is_warned_unless_chosen(
    chosen: bool, value: list, expected: list[str]
) -> None:
    """The settings are replaced because axes writes its default into them."""
    with patch("users.checks.settings") as host:
        host.AXES_ENABLED = True
        host.AXES_LOCKOUT_PARAMETERS = value
        host.is_overridden.return_value = chosen
        assert [m.id for m in check_axes_lockout_scope_is_chosen(None)] == expected
