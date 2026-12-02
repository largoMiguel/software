"""Datos: cada PQRS histórica sin radicado central recibe su registro en Correspondencia.

Conserva el `numero_radicado` actual (no renumera ni consume consecutivos). Idempotente:
solo procesa las PQRS que aún no tienen `correspondencia`.
"""
from django.db import migrations
from django.utils import timezone

TIPO_A_NATURALEZA = {
    "peticion": "peticion_interes_particular",
    "queja": "queja",
    "reclamo": "reclamo",
    "sugerencia": "sugerencia",
    "denuncia": "denuncia",
    "felicitacion": "felicitacion",
    "solicitud_informacion": "solicitud_informacion",
    "copia": "solicitud_documentos",
    "consulta": "consulta",
    "otro": "otra_comunicacion_oficial",
}
LEGALES = {
    "peticion_interes_particular", "solicitud_informacion", "solicitud_documentos",
    "consulta", "queja", "reclamo", "sugerencia", "denuncia",
}
CANAL = {
    "web": "portal_web",
    "presencial": "presencial",
    "email": "correo",
    "telefono": "verbal",
    "carta": "fisico",
    "buzon": "fisico",
    "entrega_fisica": "fisico",
}
ESTADO = {
    "recibida": "radicada",
    "en_proceso": "en_tramite",
    "respondida": "respondida",
    "cerrada": "finalizada",
    "rechazada_asignacion": "pendiente_distribucion",
}


def forwards(apps, schema_editor):
    PQRS = apps.get_model("pqrs", "PQRS")
    Corr = apps.get_model("correspondencia", "Correspondencia")
    Dist = apps.get_model("correspondencia", "DistribucionCorrespondencia")
    Evento = apps.get_model("correspondencia", "CorrespondenciaEvento")

    pendientes = (
        PQRS.objects.filter(correspondencia__isnull=True)
        .select_related("entity")
        .prefetch_related("assigned_secretarias", "assigned_users")
        .order_by("id")
    )
    for p in pendientes.iterator(chunk_size=200):
        naturaleza = TIPO_A_NATURALEZA.get(p.tipo_solicitud, "otra_comunicacion_oficial")
        usuarios = list(p.assigned_users.all())
        secretarias = list(p.assigned_secretarias.all())
        principal_id = p.assigned_to_id or (secretarias[0].id if secretarias else None)
        if p.estado == "asignada":
            estado = "asignada" if usuarios else "distribuida"
        else:
            estado = ESTADO.get(p.estado, "radicada")
        fecha = p.fecha_solicitud or p.created_at or timezone.now()
        nombre = (p.nombre_ciudadano or "").strip()

        corr = Corr.objects.filter(entity_id=p.entity_id, numero_radicado=p.numero_radicado).first()
        if corr is None:
            corr = Corr.objects.create(
                entity_id=p.entity_id,
                numero_radicado=p.numero_radicado,
                sentido="entrada",
                tipologia="derecho_peticion" if p.tipo_solicitud == "peticion" else "otro",
                naturaleza=naturaleza,
                requiere_respuesta="si",
                tipo_termino="legal" if naturaleza in LEGALES else "administrativo",
                fecha_radicacion=fecha,
                fecha_recepcion=fecha,
                remitente_nombre=nombre or "Anónimo",
                remitente_documento=p.cedula_ciudadano or "",
                destinatario_nombre=getattr(p.entity, "name", "") or "Entidad",
                canal=CANAL.get(p.canal_llegada, "otro"),
                contacto_email=p.email_ciudadano or "",
                contacto_direccion=p.direccion_ciudadano or "",
                asunto=(p.asunto or "")[:500],
                descripcion=p.descripcion or "",
                secretaria_id=principal_id,
                estado=estado,
                dias_habiles_respuesta=p.dias_respuesta,
                fecha_vencimiento=p.fecha_vencimiento,
                respuesta_texto=p.respuesta or "",
                fecha_respuesta=p.fecha_respuesta,
                anonimo=not nombre,
                clasificacion_validada=True,
                created_by_id=p.created_by_id,
            )
            apoyo = [s.id for s in secretarias if s.id != principal_id]
            if apoyo:
                corr.dependencias_apoyo.add(*apoyo)
            fecha_dist = p.fecha_delegacion or fecha
            if principal_id:
                Dist.objects.create(
                    correspondencia=corr, tipo="distribucion", secretaria_id=principal_id,
                    es_principal=True, fecha_distribucion=fecha_dist,
                    justificacion="Migrado desde PQRS",
                )
            for sid in apoyo:
                Dist.objects.create(
                    correspondencia=corr, tipo="apoyo", secretaria_id=sid,
                    fecha_distribucion=fecha_dist, justificacion="Migrado desde PQRS",
                )
            for u in usuarios:
                Dist.objects.create(
                    correspondencia=corr, tipo="asignacion", secretaria_id=principal_id,
                    funcionario_id=u.id, fecha_distribucion=fecha_dist,
                    justificacion="Migrado desde PQRS",
                )
            Evento.objects.create(
                correspondencia=corr, tipo="creacion",
                detalle={"migrado_desde_pqrs": True, "pqrs_id": p.id, "radicado": p.numero_radicado},
            )
        PQRS.objects.filter(pk=p.pk).update(correspondencia_id=corr.id)


class Migration(migrations.Migration):
    dependencies = [
        ("pqrs", "0021_datos_acuerdo_001_2024"),
        ("correspondencia", "0005_numero_radicado_64"),
    ]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
