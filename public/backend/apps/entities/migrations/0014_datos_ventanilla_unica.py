"""Datos: enable_ventanilla_unica = enable_pqrs OR enable_correspondencia (no destructivo)."""
from django.db import migrations
from django.db.models import Q


def forwards(apps, schema_editor):
    Entity = apps.get_model("entities", "Entity")
    Entity.objects.filter(Q(enable_pqrs=True) | Q(enable_correspondencia=True)).update(
        enable_ventanilla_unica=True
    )
    Entity.objects.filter(enable_pqrs=False, enable_correspondencia=False).update(
        enable_ventanilla_unica=False
    )


class Migration(migrations.Migration):
    dependencies = [("entities", "0013_ventanilla_unica_flag")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
