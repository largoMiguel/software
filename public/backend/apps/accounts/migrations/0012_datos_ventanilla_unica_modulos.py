"""Datos: las claves de módulo "pqrs" y "correspondencia" pasan a "ventanilla_unica"."""
from django.db import migrations

VIEJAS = {"pqrs", "correspondencia"}
NUEVA = "ventanilla_unica"


def _convertir(modulos):
    if not isinstance(modulos, list) or not (VIEJAS & set(modulos)):
        return None
    salida: list = []
    for m in modulos:
        m2 = NUEVA if m in VIEJAS else m
        if m2 not in salida:
            salida.append(m2)
    return salida


def forwards(apps, schema_editor):
    for nombre in ("User", "UserEntityMembership"):
        Model = apps.get_model("accounts", nombre)
        for obj in Model.objects.exclude(enabled_modules=[]).only("id", "enabled_modules"):
            nuevo = _convertir(obj.enabled_modules)
            if nuevo is not None:
                Model.objects.filter(pk=obj.pk).update(enabled_modules=nuevo)


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0011_membership_perf_indexes"),
        ("entities", "0014_datos_ventanilla_unica"),
    ]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
