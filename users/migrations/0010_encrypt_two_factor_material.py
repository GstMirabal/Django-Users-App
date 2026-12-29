"""Moves the TOTP secret and the recovery codes into encrypted columns (ADR-0006)."""

from django.db import migrations, models

COLUMNS = ("otp_secret_encrypted", "otp_recovery_codes_encrypted")


def _rewrite(apps, schema_editor, transform):
    """Applies a transform to every populated two-factor column.

    Uses `update()` so `updated_at` keeps recording the user's own changes.
    """
    vault = apps.get_model("users", "UserSecret").objects.using(schema_editor.connection.alias)
    for column in COLUMNS:
        populated = vault.exclude(**{f"{column}__isnull": True}).exclude(**{column: ""})
        for pk, value in populated.values_list("pk", column).iterator():
            vault.filter(pk=pk).update(**{column: transform(value)})


def encrypt_existing(apps, schema_editor):
    from users.encryption import encrypt_value

    _rewrite(apps, schema_editor, encrypt_value)


def decrypt_existing(apps, schema_editor):
    from users.encryption import decrypt_value

    _rewrite(apps, schema_editor, decrypt_value)


class Migration(migrations.Migration):

    dependencies = [
        ("users", "0009_drop_use_in_migrations_from_user_manager"),
    ]

    operations = [
        migrations.RenameField("usersecret", "otp_secret_key", "otp_secret_encrypted"),
        migrations.RenameField(
            "usersecret", "otp_recovery_codes", "otp_recovery_codes_encrypted"
        ),
        migrations.AlterField(
            model_name="usersecret",
            name="otp_secret_encrypted",
            field=models.TextField(
                blank=True, null=True, verbose_name="2FA secret key (encrypted)"
            ),
        ),
        migrations.AlterField(
            model_name="usersecret",
            name="otp_recovery_codes_encrypted",
            field=models.TextField(
                blank=True, null=True, verbose_name="2FA recovery codes (encrypted)"
            ),
        ),
        migrations.RunPython(encrypt_existing, decrypt_existing),
    ]
