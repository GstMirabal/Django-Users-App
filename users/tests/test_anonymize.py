"""Anonymisation leaves no personal data behind, and nothing else is harmed."""

import pytest
from django.core.files.base import ContentFile
from django.db import transaction

from users.models import Address, User, UserProfile

from .factories import VerifiedUserFactory

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _media(settings, tmp_path) -> None:
    """Keeps uploaded files inside the test's own directory."""
    settings.MEDIA_ROOT = str(tmp_path)


def _address() -> Address:
    """Creates a postal address."""
    return Address.objects.create(
        street_address="1 Test Street", city="Test", postal_code="1", country="Testland"
    )


def test_anonymize_clears_ip_suspension_reason_and_addresses() -> None:
    """All three survived an operation whose purpose is erasing them."""
    user = VerifiedUserFactory(
        last_ip_address="203.0.113.7",
        suspension_reason="Complaint filed by Jane Doe",
        billing_address=_address(),
        shipping_address=_address(),
    )

    User.objects.filter(pk=user.pk).anonymize()

    row = User.audit_objects.get(pk=user.pk)
    assert row.last_ip_address is None
    assert row.suspension_reason is None
    assert row.billing_address_id is None
    assert not Address.objects.exists()


def test_anonymize_keeps_an_address_another_user_still_has() -> None:
    """A shared address belongs to the remaining user too."""
    shared = _address()
    leaving = VerifiedUserFactory(billing_address=shared, shipping_address=shared)
    staying = VerifiedUserFactory(shipping_address=shared)

    User.objects.filter(pk=leaving.pk).anonymize()

    staying.refresh_from_db()
    assert staying.shipping_address == shared


def test_anonymize_deletes_the_avatar_file(django_capture_on_commit_callbacks) -> None:
    """Clearing the column left the photograph in storage."""
    user = VerifiedUserFactory()
    user.profile.avatar.save("face.png", ContentFile(b"image"))
    storage, name = user.profile.avatar.storage, user.profile.avatar.name

    with django_capture_on_commit_callbacks(execute=True):
        User.objects.filter(pk=user.pk).anonymize()

    assert not storage.exists(name)


def test_anonymize_keeps_the_avatar_when_rolled_back(django_capture_on_commit_callbacks) -> None:
    """A failed anonymisation must not destroy the file."""
    user = VerifiedUserFactory()
    user.profile.avatar.save("face.png", ContentFile(b"image"))
    storage, name = user.profile.avatar.storage, user.profile.avatar.name

    with django_capture_on_commit_callbacks(execute=True), transaction.atomic():
        User.objects.filter(pk=user.pk).anonymize()
        transaction.set_rollback(True)

    assert storage.exists(name)
    assert UserProfile.objects.get(user=user).avatar.name == name


def test_anonymize_soft_deletes_when_filtered_by_a_rewritten_field() -> None:
    """The soft delete re-ran the filter after the email had changed."""
    user = VerifiedUserFactory()

    User.objects.filter(email=user.email).anonymize()

    assert User.audit_objects.get(pk=user.pk).deleted_at is not None


def test_anonymize_again_clears_what_an_earlier_version_left() -> None:
    """Rows already flagged were skipped, so their leftovers were permanent."""
    user = VerifiedUserFactory()
    User.objects.filter(pk=user.pk).anonymize()
    before = User.audit_objects.get(pk=user.pk)
    User.audit_objects.filter(pk=user.pk).update(
        last_ip_address="203.0.113.7", billing_address=_address()
    )

    User.audit_objects.filter(is_anonymized=True).anonymize()

    after = User.audit_objects.get(pk=user.pk)
    assert after.last_ip_address is None
    assert not Address.objects.exists()
    assert (after.email, after.deleted_at) == (before.email, before.deleted_at)
