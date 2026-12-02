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
    acuerdo: dict | None = None,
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
    # Campos del Acuerdo 001/2024 capturados en el formulario único de radicación.
    a = acuerdo or {}
    for k in (
        "forma_documental", "naturaleza", "actuaciones_requeridas", "requiere_respuesta",
        "justificacion_sin_respuesta", "tipo_termino", "dias_habiles_respuesta",
        "contingencia", "contingencia_nota", "remitente_dependencia",
    ):
        v = a.get(k)
        if v not in (None, "", []):
            data[k] = v
    if a.get("fecha_recepcion"):
        data["fecha_recepcion"] = a["fecha_recepcion"]
    if a.get("anonimo") is not None:
        data["anonimo"] = bool(a["anonimo"])
    return corr_svc.radicar_comunicacion(
        entity=entity, user=user, data=data, idempotency_key=idempotency_key
    )


def parse_acuerdo(request_data) -> dict:
    """Extrae del request (JSON o multipart) los campos del Acuerdo; ignora lo inválido."""
    from django.utils.dateparse import parse_datetime

    def _get(k):
        return request_data.get(k)

    def _bool(v):
        return str(v).lower() in {"1", "true", "si", "sí", "on"}

    out: dict = {}
    for k in ("forma_documental", "naturaleza", "requiere_respuesta", "justificacion_sin_respuesta",
              "tipo_termino", "contingencia_nota", "remitente_dependencia"):
        v = _get(k)
        if v not in (None, ""):
            out[k] = str(v)
    if hasattr(request_data, "getlist"):
        acts = request_data.getlist("actuaciones_requeridas") or request_data.getlist("actuaciones_requeridas[]")
    else:
        acts = request_data.get("actuaciones_requeridas") or []
    if acts:
        out["actuaciones_requeridas"] = [str(a) for a in acts]
    if _get("dias_habiles_respuesta") not in (None, ""):
        try:
            out["dias_habiles_respuesta"] = int(_get("dias_habiles_respuesta"))
        except (TypeError, ValueError):
            pass
    if _get("contingencia") is not None:
        out["contingencia"] = _bool(_get("contingencia"))
    if _get("anonimo") is not None:
        out["anonimo"] = _bool(_get("anonimo"))
    if _get("fecha_recepcion"):
        dt = parse_datetime(str(_get("fecha_recepcion")))
        if dt:
            out["fecha_recepcion"] = dt
    return out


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


MEDIO_RESPUESTA_A_CANAL = {"email": "correo", "correo": "correo", "fisico": "fisico", "presencial": "presencial"}
TIPO_RESPUESTA_A_RELACION = {
    "parcial": "respuesta_parcial",
    "definitiva": "respuesta_definitiva",
    "complementaria": "respuesta_complementaria",
}


def radicar_salida_pqrs(pqrs, respuesta, user, *, enviada_por_correo: bool, firma_referencia: str = ""):
    """La respuesta de una PQRS genera el radicado oficial de SALIDA, lo relaciona con la entrada
    y registra el envío (Acuerdo 001/2024, arts. 4.1.3 y 4.2.7). Idempotente por respuesta."""
    from apps.correspondencia.models import EstadoEnvio, MedioEnvio

    corr = pqrs.correspondencia
    if not corr or corr.estado == EstadoCorrespondencia.ANULADA:
        return None
    if respuesta.correspondencia_salida_id:
        return respuesta.correspondencia_salida
    firma = (firma_referencia or "").strip() or (
        f"Respuesta emitida desde la plataforma por {getattr(user, 'email', 'usuario autenticado')}"
    )
    salida = corr_svc.radicar_salida(
        corr,
        entity=pqrs.entity,
        user=user,
        data={
            "canal": MEDIO_RESPUESTA_A_CANAL.get((pqrs.medio_respuesta or "").lower(), "otro"),
            "firmado": True,
            "firma_referencia": firma,
            "asunto": f"Respuesta a {pqrs.numero_radicado}: {pqrs.asunto}"[:500],
            "descripcion": (respuesta.texto or "")[:4000],
            "contacto_email": pqrs.email_ciudadano or "",
            "contacto_direccion": pqrs.direccion_ciudadano or "",
            "omitir_contacto": True,
            "requiere_respuesta": "no",
            "justificacion_sin_respuesta": "Salida oficial (respuesta a PQRS)",
            "secretaria": corr.secretaria,
        },
        tipo_relacion=TIPO_RESPUESTA_A_RELACION.get(respuesta.tipo, "respuesta_definitiva"),
    )
    respuesta.correspondencia_salida = salida
    respuesta.save(update_fields=["correspondencia_salida"])
    if enviada_por_correo:
        envio = salida.envios.first()
        if envio and envio.estado == EstadoEnvio.PENDIENTE:
            corr_svc.registrar_envio(
                envio, medio=MedioEnvio.CORREO_ELECTRONICO, actor=user,
                observaciones="Envío por correo desde la gestión de la solicitud",
            )
    return salida
