from django.db import migrations


def assign_orphans(apps, schema_editor):
    SoulLog = apps.get_model("soullog", "SoulLog")
    User = apps.get_model("auth", "User")
    first_user = User.objects.order_by("id").first()
    if first_user:
        SoulLog.objects.filter(user__isnull=True).update(user=first_user)


class Migration(migrations.Migration):
    dependencies = [
        ("soullog", "0004_soullog_user"),
    ]

    operations = [
        migrations.RunPython(assign_orphans, migrations.RunPython.noop),
    ]
