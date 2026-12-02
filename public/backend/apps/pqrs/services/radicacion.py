"""Puente PQRS ↔ servicio central de radicación de Correspondencia.

Una PQRS nunca genera su propio radicado oficial: lo obtiene de Correspondencia
(sentido entrada) y lo conserva vinculado; las actuaciones se reflejan en el
historial del radicado.
"""
from __future__ import annotations

import logging
from datetime import timedelta

from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.correspondencia import services as corr_svc
from apps.correspondencia.models import (
    Correspondencia,
    EstadoCorrespondencia,
    TipoEventoCorrespondencia,
)

logger = logging.getLogger(__name__)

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
CANAL_PQRS_A_CORRESPONDENCIA = {
    "web": "portal_web",
    "presencial": "presencial",
    "email": "correo",
    "telefono": "verbal",
    "carta": "fisico",
    "buzon": "fisico",
    "entrega_fisica": "fisico",
}


def radicar_pqrs_central(
    entity,
    *,
    user,
    tipo: str,
    canal_llegada: str,
    asunto: str,
    descripcion: str,
    dias: int,
    nombre: str | None = None,
    email: str | None = None,
    direccion: str | None = None,
    cedula: str | None = None,
    anonimo: bool = False,
    fecha_base=None,
    idempotency_key: str | None = None,
    ia: bool = False,
    sugerencia_ia: dict | None = None,
) -> Correspondencia:
    """Radica la solicitud en Correspondencia y devuelve el radicado oficial."""
    from apps.correspondencia.services import NATURALEZA_TERMINO_LEGAL

    naturaleza = TIPO_A_NATURALEZA.get(tipo, "otra_comunicacion_oficial")
    ahora = timezone.now()
    recepcion = fecha_base or ahora
    contingencia = ahora - recepcion > timedelta(hours=12)
    data = {
        "sentido": "entrada",
        "canal": CANAL_PQRS_A_CORRESPONDENCIA.get(canal_llegada, "otro"),
        "asunto": (asunto or "")[:500],
        "descripcion": descripcion or "",
        "remitente_nombre": nombre or "",
        "remitente_documento": cedula or "",
        "contacto_email": email or "",
        "contacto_direccion": direccion or "",
        "destinatario_nombre": entity.name if hasattr(entity, "name") else "Entidad",
        "anonimo": bool(anonimo or not nombre),
        "omitir_contacto": True,
        "naturaleza": naturaleza,
        "forma_documental": "formulario" if canal_llegada == "web" else "",
        "requiere_respuesta": "pendiente" if tipo == "felicitacion" else "si",
        "actuaciones_requeridas": ["respuesta"],
        "tipo_termino": "legal" if naturaleza in NATURALEZA_TERMINO_LEGAL else "administrativo",
        "dias_habiles_respuesta": dias,
        "fecha_recepcion": recepcion,
        "contingencia": contingencia,
        "contingencia_nota": "PQRS registrada con fecha de recepción anterior a la radicación."
        if contingencia
        else "",
        "clasificacion_validada": not ia,
        "sugerencia_ia": sugerencia_ia or ({"tipo_solicitud": tipo} if ia else {}),
    }
    return corr_svc.radicar_comunicacion(
        entity=entity, user=user, data=data, idempotency_key=idempotency_key
    )


def log_actuacion(pqrs, actor, accion: str, detalle: dict | None = None) -> None:
    corr = pqrs.correspondencia
    if not corr:
        return
    corr_svc.log_evento(
        corr,
        TipoEventoCorrespondencia.ACTUACION,
        actor,
        {"origen": "pqrs", "accion": accion, **(detalle or {})},
    )


def sincronizar_distribucion(pqrs, actor, justificacion: str = "") -> None:
    """Refleja en Correspondencia la dependencia principal y de apoyo de la PQRS."""
    corr = pqrs.correspondencia
    if not corr or corr.estado == EstadoCorrespondencia.ANULADA:
        return
    secretarias = list(pqrs.assigned_secretarias.all().order_by("nombre", "id"))
    if not secretarias:
        return
    principal = pqrs.assigned_to or secretarias[0]
    if corr.secretaria_id == principal.id and set(corr.dependencias_apoyo.values_list("id", flat=True)) == {
        s.id for s in secretarias if s.id != principal.id
    }:
        return
    try:
        corr_svc.distribuir(
            corr,
            principal=principal,
            apoyo=[s for s in secretarias if s.id != principal.id],
            actor=actor,
            justificacion=(justificacion or pqrs.justificacion_asignacion or "Asignación en PQRS").strip()
            or "Asignación en PQRS",
        )
    except ValidationError:
        logger.exception("No se pudo sincronizar distribución de %s", pqrs.numero_radicado)


def sincronizar_respuesta(pqrs, actor, texto: str) -> None:
    corr = pqrs.correspondencia
    if not corr or corr.estado == EstadoCorrespondencia.ANULADA:
        return
    corr.respuesta_texto = texto or corr.respuesta_texto
    corr.fecha_respuesta = pqrs.fecha_respuesta or timezone.now()
    corr.estado = EstadoCorrespondencia.RESPONDIDA
    corr.save(update_fields=["respuesta_texto", "fecha_respuesta", "estado", "updated_at"])
    log_actuacion(pqrs, actor, "respuesta")


def forzar_estado(pqrs, actor, estado: str, justificacion: str = "") -> None:
    """El flujo de PQRS es la autoridad de su propio ciclo: refleja el estado en el radicado."""
    corr = pqrs.correspondencia
    if not corr or corr.estado == EstadoCorrespondencia.ANULADA or corr.estado == estado:
        return
    anterior = corr.estado
    corr.estado = estado
    corr.save(update_fields=["estado", "updated_at"])
    corr_svc.log_evento(
        corr,
        TipoEventoCorrespondencia.CAMBIO_ESTADO,
        actor,
        {"desde": anterior, "hacia": estado, "origen": "pqrs", "justificacion": justificacion},
    )


def sincronizar_estado(pqrs, actor, estado: str, justificacion: str = "") -> None:
    forzar_estado(pqrs, actor, estado, justificacion)


def sincronizar_delegacion(pqrs, actor, usuarios, justificacion: str = "") -> None:
    """Refleja la delegación a contratistas como distribuciones a funcionarios."""
    from apps.correspondencia.models import DistribucionCorrespondencia, TipoDistribucion

    corr = pqrs.correspondencia
    if not corr or corr.estado == EstadoCorrespondencia.ANULADA:
        return
    actor_ok = actor if getattr(actor, "is_authenticated", False) else None
    for u in usuarios:
        DistribucionCorrespondencia.objects.create(
            correspondencia=corr,
            tipo=TipoDistribucion.DELEGACION,
            secretaria=corr.secretaria,
            funcionario=u,
            delegado_de=actor_ok,
            distribuido_por=actor_ok,
            justificacion=(justificacion or "Delegación en PQRS")[:500],
        )
    if usuarios and corr.estado in {
        EstadoCorrespondencia.RADICADA,
        EstadoCorrespondencia.DISTRIBUIDA,
        EstadoCorrespondencia.PENDIENTE_DISTRIBUCION,
    }:
        forzar_estado(pqrs, actor, EstadoCorrespondencia.ASIGNADA, justificacion)
    log_actuacion(pqrs, actor, "delegacion", {"usuarios": [u.id for u in usuarios]})
