"""Deactivates accounts suspended before the two flags were tied (ADR-0007)."""

from django.db import migrations, models


def deactivate_suspended(apps, schema_editor):
    users = apps.get_model("users", "User").objects.using(schema_editor.connection.alias)
    users.filter(is_suspended=True, is_active=True).update(is_active=False)


class Migration(migrations.Migration):

    dependencies = [
        ("users", "0010_encrypt_two_factor_material"),
    ]

    operations = [
        migrations.AlterField(
            model_name="user",
            name="is_suspended",
            field=models.BooleanField(
                default=False,
                help_text=(
                    "Suspending an account also deactivates it. To lift the suspension, "
                    "clear this box and tick 'active' again."
                ),
                verbose_name="Is suspended",
            ),
        ),
        # Not reversible to the exact earlier state: the migration cannot tell
        # which of these accounts were already inactive for another reason.
        migrations.RunPython(deactivate_suspended, migrations.RunPython.noop),
    ]
