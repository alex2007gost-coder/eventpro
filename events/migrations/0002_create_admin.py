from django.contrib.auth.hashers import make_password
from django.db import migrations

ADMIN_EMAIL = "admin@event.com"
ADMIN_PASSWORD = "event2025"


def create_admin(apps, schema_editor):
    User = apps.get_model("auth", "User")
    User.objects.update_or_create(
        username=ADMIN_EMAIL,
        defaults={
            "email": ADMIN_EMAIL,
            "password": make_password(ADMIN_PASSWORD),
            "is_staff": True,
            "is_superuser": True,
        },
    )


def remove_admin(apps, schema_editor):
    apps.get_model("auth", "User").objects.filter(username=ADMIN_EMAIL).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("events", "0001_initial"),
        ("auth", "0012_alter_user_first_name_max_length"),
    ]

    operations = [
        migrations.RunPython(create_admin, remove_admin),
    ]
