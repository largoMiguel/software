"""Datos: marca pendientes de clasificación y ordena documentos; no inventa fechas ni firmas."""
from django.db import migrations


def forwards(apps, schema_editor):
    Exp = apps.get_model("gestion_documental", "Expediente")
    Doc = apps.get_model("gestion_documental", "DocumentoExpediente")
    Serie = apps.get_model("gestion_documental", "SerieDocumental")
    Exp.objects.filter(unidad__isnull=True).update(pendiente_clasificacion=True)
    for e in Exp.objects.filter(fecha_apertura__isnull=True).only("id", "created_at"):
        Exp.objects.filter(pk=e.pk).update(fecha_apertura=e.created_at.date())
    # MD es una técnica de reproducción, no una disposición: se marca para revisión humana.
    Serie.objects.filter(disposicion_final="MD").update(revisar_disposicion=True)
    prev = None
    n = 0
    for d in Doc.objects.order_by("expediente_id", "created_at", "id").only("id", "expediente_id"):
        n = 1 if d.expediente_id != prev else n + 1
        prev = d.expediente_id
        Doc.objects.filter(pk=d.pk).update(orden=n)


class Migration(migrations.Migration):
    dependencies = [("gestion_documental", "0002_acuerdo_001_2024")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
