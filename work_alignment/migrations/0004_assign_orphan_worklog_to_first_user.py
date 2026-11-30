from django.db import migrations


def assign_orphans(apps, schema_editor):
    WorkLog = apps.get_model("work_alignment", "WorkLog")
    User = apps.get_model("auth", "User")
    first_user = User.objects.order_by("id").first()
    if first_user:
        WorkLog.objects.filter(user__isnull=True).update(user=first_user)


class Migration(migrations.Migration):
    dependencies = [
        ("work_alignment", "0003_worklog_user_alter_worklog_date_and_more"),
    ]

    operations = [
        migrations.RunPython(assign_orphans, migrations.RunPython.noop),
    ]
