"""Lowercases the emails stored before every write path did so."""

from django.db import migrations


def lowercase_emails(apps, schema_editor):
    """Rewrites mixed-case emails, or stops before changing any of them.

    Two accounts can differ only in letter case. Which one keeps the address is
    a decision about people's accounts, so the migration reports the primary
    keys and leaves it to the operator.
    """
    users = apps.get_model("users", "User").objects.using(schema_editor.connection.alias)
    changes = {}
    collisions = []
    for pk, email in users.values_list("pk", "email").iterator():
        lowered = email.lower()
        if lowered == email:
            continue
        if lowered in changes or users.filter(email=lowered).exists():
            collisions.append(str(pk))
        changes[lowered] = pk

    if collisions:
        raise RuntimeError(
            "These accounts have an email that another account also holds in a "
            f"different letter case: {', '.join(collisions)}. Change or anonymise "
            "one account of each pair, then run the migration again. Nothing was "
            "modified."
        )
    for lowered, pk in changes.items():
        users.filter(pk=pk).update(email=lowered)


class Migration(migrations.Migration):

    dependencies = [
        ("users", "0011_deactivate_suspended_users"),
    ]

    operations = [
        # The original spelling is not kept, so reversing leaves the lowercase.
        migrations.RunPython(lowercase_emails, migrations.RunPython.noop),
    ]
