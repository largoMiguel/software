"""Datos: conserva radicados históricos; clasifica solo lo inequívoco."""
from django.db import migrations
from django.db.models import F


def forwards(apps, schema_editor):
    C = apps.get_model("correspondencia", "Correspondencia")
    # Fecha real de recepción = fecha de radicación (única evidencia disponible).
    C.objects.filter(fecha_recepcion__isnull=True).update(fecha_recepcion=F("fecha_radicacion"))
    # El término histórico fue asignado manualmente → administrativo (se conserva tal cual).
    C.objects.filter(fecha_vencimiento__isnull=False).update(tipo_termino="administrativo")
    # Tipología → forma documental / naturaleza solo donde es inequívoco.
    for tip, forma in (("oficio", "oficio"), ("memorando", "memorando"), ("circular", "circular")):
        C.objects.filter(tipologia=tip, forma_documental="").update(forma_documental=forma)
    C.objects.filter(tipologia="derecho_peticion", naturaleza="").update(
        naturaleza="peticion_interes_particular"
    )
    C.objects.filter(tipologia="remision", naturaleza="").update(naturaleza="remision_documentos")
    # Históricas con estado cerrado/archivado ya no requieren decisión de respuesta.
    C.objects.filter(estado__in=["cerrada", "archivada"]).update(clasificacion_validada=True)


class Migration(migrations.Migration):
    dependencies = [("correspondencia", "0003_acuerdo_001_2024")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
