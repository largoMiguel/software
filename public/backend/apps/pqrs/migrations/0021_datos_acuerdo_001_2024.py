"""Datos: conserva el identificador histórico de cada PQRS (sin vincular a Correspondencia)."""
from django.db import migrations
from django.db.models import F


def forwards(apps, schema_editor):
    P = apps.get_model("pqrs", "PQRS")
    P.objects.filter(radicado_historico="").update(radicado_historico=F("numero_radicado"))


class Migration(migrations.Migration):
    dependencies = [("pqrs", "0020_acuerdo_001_2024")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
