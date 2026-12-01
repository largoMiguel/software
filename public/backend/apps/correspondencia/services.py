"""Servicios: radicados, SLA, anexos, eventos, stats."""
from __future__ import annotations

import logging
import uuid
import re
from datetime import datetime, timedelta

from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.utils import timezone
from django.utils.text import get_valid_filename
from rest_framework.exceptions import ValidationError

from apps.common.file_delivery import signed_correspondencia_url
from apps.common.storages import correspondencia_file_storage
from apps.pqrs.models import sumar_dias_habiles
from apps.pqrs.validators import validate_uploaded_file

from .models import (
    ESTADOS_ABIERTOS,
    ESTADOS_CERRADOS,
    CanalCorrespondencia,
    ConsecutivoRadicacion,
    Correspondencia,
    CorrespondenciaAnexo,
    CorrespondenciaEvento,
    DistribucionCorrespondencia,
    EnvioCorrespondencia,
    EstadoCorrespondencia,
    EstadoEnvio,
    NaturalezaCorrespondencia,
    NecesidadRespuesta,
    RegistroActoAdministrativo,
    NotificacionActo,
    RelacionCorrespondencia,
    SentidoCorrespondencia,
    TipoActo,
    TipoAnexo,
    TipoDistribucion,
    TipoEventoCorrespondencia,
    TipoRelacion,
    TipoTermino,
    AnulacionRadicado,
)

logger = logging.getLogger(__name__)

MAX_ANEXO_BYTES = 15 * 1024 * 1024  # 15 MB
MAX_ARCHIVOS = 4


def compute_fecha_vencimiento(fecha_radicacion: datetime, dias: int) -> datetime:
    return sumar_dias_habiles(fecha_radicacion, dias)


def validate_canal_contacto(*, canal: str, email: str, direccion: str) -> None:
    email = (email or "").strip()
    direccion = (direccion or "").strip()
    if canal == CanalCorrespondencia.CORREO and not email:
        raise ValidationError({"contacto_email": "El correo es obligatorio para canal correo."})
    if canal == CanalCorrespondencia.FISICO and not (direccion or email):
        raise ValidationError(
            {"contacto_direccion": "Indique dirección o correo de contacto para correspondencia física."}
        )


def log_evento(
    correspondencia: Correspondencia,
    tipo: str,
    actor,
    detalle: dict | None = None,
) -> CorrespondenciaEvento:
    return CorrespondenciaEvento.objects.create(
        correspondencia=correspondencia,
        tipo=tipo,
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        detalle=detalle or {},
    )


def anexo_b2_key(entity_id: int, correspondencia_id: int, tipo: str, filename: str) -> str:
    safe = get_valid_filename(filename) or "archivo"
    return f"{entity_id}/{correspondencia_id}/{tipo}/{uuid.uuid4().hex}_{safe}"


def upload_anexo(
    correspondencia: Correspondencia,
    *,
    uploaded_file,
    tipo: str,
    uploaded_by,
) -> CorrespondenciaAnexo:
    if tipo not in {c.value for c in TipoAnexo}:
        raise ValidationError({"tipo": "Tipo de anexo inválido."})
    if correspondencia.estado == EstadoCorrespondencia.ANULADA:
        raise ValidationError("El radicado está anulado.")
    name = get_valid_filename(getattr(uploaded_file, "name", "") or "archivo")
    size = int(getattr(uploaded_file, "size", 0) or 0)
    if size <= 0:
        raise ValidationError({"file": "Archivo vacío."})
    if size > MAX_ANEXO_BYTES:
        raise ValidationError({"file": "El archivo supera el tamaño máximo (15 MB)."})

    content_type = getattr(uploaded_file, "content_type", "") or ""
    key = anexo_b2_key(correspondencia.entity_id, correspondencia.id, tipo, name)
    storage = correspondencia_file_storage()
    storage.save(key, uploaded_file)

    anexo = CorrespondenciaAnexo.objects.create(
        correspondencia=correspondencia,
        tipo=tipo,
        nombre=name,
        b2_key=key,
        content_type=content_type,
        size=size,
        uploaded_by=uploaded_by,
    )
    log_evento(
        correspondencia,
        TipoEventoCorrespondencia.ANEXO,
        uploaded_by,
        {"anexo_id": anexo.id, "nombre": name, "tipo": tipo},
    )
    if correspondencia.expediente_id and tipo != TipoAnexo.BORRADOR:
        from apps.gestion_documental import services as gd

        gd.incorporar_anexo_comunicacion(correspondencia.expediente, correspondencia, anexo, uploaded_by)
    return anexo


def attach_anexos_from_uploads(
    correspondencia: Correspondencia,
    files: list,
    uploaded_by,
    *,
    tipo: str = TipoAnexo.SOLICITUD,
) -> None:
    """Adjunta uno o más archivos al radicar (mismo criterio PQRS)."""
    files = [f for f in (files or []) if f]
    if not files:
        return
    if len(files) > MAX_ARCHIVOS:
        raise ValidationError(
            {"archivos": f"Máximo {MAX_ARCHIVOS} archivos permitidos."}
        )
    existentes = correspondencia.anexos.count()
    if existentes + len(files) > MAX_ARCHIVOS:
        raise ValidationError(
            {
                "archivos": (
                    f"Solo puedes adjuntar {MAX_ARCHIVOS - existentes} archivo(s) más "
                    f"(máx {MAX_ARCHIVOS})."
                )
            }
        )
    for uploaded_file in files:
        name = get_valid_filename(getattr(uploaded_file, "name", "") or "archivo")
        size = int(getattr(uploaded_file, "size", 0) or 0)
        validate_uploaded_file(name, size, field="archivos")
        upload_anexo(correspondencia, uploaded_file=uploaded_file, tipo=tipo, uploaded_by=uploaded_by)


def delete_anexo(anexo: CorrespondenciaAnexo, actor) -> None:
    """Solo se eliminan borradores que aún no son documentos oficiales de archivo."""
    if anexo.tipo != TipoAnexo.BORRADOR:
        raise ValidationError(
            "Los anexos oficiales no pueden eliminarse; solo los borradores de respuesta."
        )
    if anexo.correspondencia.estado == EstadoCorrespondencia.ANULADA:
        raise ValidationError("El radicado está anulado.")
    key = (anexo.b2_key or "").lstrip("/")
    if key:
        try:
            correspondencia_file_storage().delete(key)
        except Exception as exc:  # noqa: BLE001
            logger.warning("No se pudo borrar borrador %s: %s", key, exc)
    corr = anexo.correspondencia
    detalle = {"anexo_id": anexo.id, "nombre": anexo.nombre, "accion": "borrador_eliminado"}
    anexo.delete()
    log_evento(corr, TipoEventoCorrespondencia.ANEXO, actor, detalle)


def anexo_url(anexo: CorrespondenciaAnexo) -> str | None:
    if not anexo.b2_key:
        return None
    try:
        return signed_correspondencia_url(anexo.b2_key, filename=anexo.nombre)
    except RuntimeError:
        storage = correspondencia_file_storage()
        try:
            return storage.url(anexo.b2_key)
        except Exception:  # noqa: BLE001
            return None


# ---------------------------------------------------------------------------
# Radicación central (Acuerdo 001/2024 AGN, art. 4.2.x)
# ---------------------------------------------------------------------------

NATURALEZA_TERMINO_LEGAL: dict[str, int] = {
    "peticion_interes_general": 15,
    "peticion_interes_particular": 15,
    "solicitud_informacion": 10,
    "solicitud_documentos": 10,
    "consulta": 30,
    "queja": 15,
    "reclamo": 15,
    "sugerencia": 15,
    "denuncia": 15,
}
# Naturalezas que generan obligación de respuesta: no se puede marcar "no requiere respuesta".
NATURALEZAS_RESPUESTA_OBLIGATORIA = {
    "peticion_interes_general",
    "peticion_interes_particular",
    "solicitud_informacion",
    "solicitud_documentos",
    "consulta",
    "queja",
    "reclamo",
    "denuncia",
    "requerimiento_judicial",
}
CANALES_CON_CONTACTO_OPCIONAL = {"presencial", "verbal", "portal_web", "formulario", "sede_electronica", "otro", "digital"}


def serie_radicado(sentido: str, unidad_emisora=None) -> str:
    if sentido == SentidoCorrespondencia.ENTRADA:
        return "E"
    if sentido == SentidoCorrespondencia.SALIDA:
        return "S"
    codigo = re.sub(r"[^A-Za-z0-9]", "", (getattr(unidad_emisora, "codigo", "") or "")).upper()
    if not codigo:
        raise ValidationError(
            {"unidad_emisora": "La comunicación interna requiere una dependencia emisora con código."}
        )
    return f"I-{codigo}"


def formatear_radicado(serie: str, anio: int, n: int) -> str:
    if serie.startswith("I-"):
        return f"I-{anio}-{serie[2:]}-{n:06d}"
    if serie in {"E", "S"}:
        return f"{serie}-{anio}-{n:06d}"
    return f"{serie}-{anio}-{n:04d}"


def _max_existente(entity_id: int, serie: str, anio: int) -> int:
    prefix = formatear_radicado(serie, anio, 0).rsplit("-", 1)[0] + "-"
    maximo = 0
    qs = Correspondencia.objects.filter(entity_id=entity_id, numero_radicado__startswith=prefix)
    for num in qs.values_list("numero_radicado", flat=True):
        try:
            maximo = max(maximo, int(num.rsplit("-", 1)[-1]))
        except ValueError:
            continue
    return maximo


def siguiente_consecutivo(entity_id: int, serie: str, anio: int) -> int:
    """Asigna el siguiente número (estricto, sin saltos, sin reutilización).

    Debe llamarse dentro de la transacción que crea el registro: si ésta falla el
    incremento se revierte y no se pierde ningún número oficial.
    """
    with transaction.atomic():
        try:
            row = ConsecutivoRadicacion.objects.select_for_update().get(
                entity_id=entity_id, serie=serie, anio=anio
            )
        except ConsecutivoRadicacion.DoesNotExist:
            try:
                with transaction.atomic():
                    row = ConsecutivoRadicacion.objects.create(
                        entity_id=entity_id,
                        serie=serie,
                        anio=anio,
                        ultimo=_max_existente(entity_id, serie, anio),
                    )
            except IntegrityError:
                pass
            row = ConsecutivoRadicacion.objects.select_for_update().get(
                entity_id=entity_id, serie=serie, anio=anio
            )
        row.ultimo += 1
        row.save(update_fields=["ultimo"])
        return row.ultimo


def calcular_dias_termino(tipo_termino: str, naturaleza: str, dias_manual=None) -> int | None:
    if tipo_termino == TipoTermino.SIN_TERMINO:
        return None
    if tipo_termino == TipoTermino.LEGAL:
        return NATURALEZA_TERMINO_LEGAL.get(naturaleza)
    if dias_manual in (None, ""):
        raise ValidationError(
            {"dias_habiles_respuesta": "Indique los días hábiles para el término especial/administrativo."}
        )
    dias = int(dias_manual)
    if dias < 1 or dias > 365:
        raise ValidationError({"dias_habiles_respuesta": "Término fuera de rango (1-365)."})
    return dias


def _aplicar_termino(obj: Correspondencia, dias_manual=None) -> None:
    dias = calcular_dias_termino(obj.tipo_termino, obj.naturaleza, dias_manual)
    obj.dias_habiles_respuesta = dias
    base = obj.fecha_recepcion or obj.fecha_radicacion
    obj.fecha_vencimiento = compute_fecha_vencimiento(base, dias) if dias else None


def validate_respuesta_requerida(
    naturaleza: str, requiere: str, justificacion: str, sentido: str = "entrada"
) -> None:
    if requiere != NecesidadRespuesta.NO:
        return
    if sentido != SentidoCorrespondencia.ENTRADA:
        return  # una salida/interna no genera obligación de respuesta
    if len((justificacion or "").strip()) < 10:
        raise ValidationError(
            {"justificacion_sin_respuesta": "Justifique por qué no requiere respuesta (mín. 10 caracteres)."}
        )
    if naturaleza in NATURALEZAS_RESPUESTA_OBLIGATORIA:
        raise ValidationError(
            {
                "requiere_respuesta": (
                    "Esta naturaleza genera obligación legal de respuesta; no puede marcarse "
                    "como 'no requiere respuesta'."
                )
            }
        )


def _estado_inicial(obj: Correspondencia) -> str:
    if obj.sentido == SentidoCorrespondencia.ENTRADA:
        if not obj.naturaleza:
            return EstadoCorrespondencia.PENDIENTE_CLASIFICACION
        if not obj.secretaria_id:
            return EstadoCorrespondencia.PENDIENTE_DISTRIBUCION
        return (
            EstadoCorrespondencia.ASIGNADA if obj.assigned_to_id else EstadoCorrespondencia.DISTRIBUIDA
        )
    if obj.sentido == SentidoCorrespondencia.INTERNA and obj.secretaria_id:
        return EstadoCorrespondencia.DISTRIBUIDA
    return EstadoCorrespondencia.RADICADA


@transaction.atomic
def radicar_comunicacion(
    *, entity, user, data: dict, idempotency_key: str | None = None
) -> Correspondencia:
    """Único punto de radicación oficial (todos los canales y módulos)."""
    key = (idempotency_key or data.get("idempotency_key") or "").strip() or None
    if key:
        existente = Correspondencia.objects.filter(entity=entity, idempotency_key=key).first()
        if existente:
            return existente

    sentido = data["sentido"]
    canal = data["canal"]
    anonimo = bool(data.get("anonimo"))
    if not anonimo and not data.get("omitir_contacto") and canal not in CANALES_CON_CONTACTO_OPCIONAL:
        validate_canal_contacto(
            canal=canal,
            email=data.get("contacto_email", ""),
            direccion=data.get("contacto_direccion", ""),
        )

    now = timezone.now()
    recepcion = data.get("fecha_recepcion") or now
    if recepcion > now + timedelta(minutes=5):
        raise ValidationError({"fecha_recepcion": "La fecha de recepción no puede ser futura."})
    contingencia = bool(data.get("contingencia"))
    if now - recepcion > timedelta(hours=12) and not contingencia:
        raise ValidationError(
            {"fecha_recepcion": "Recepción anterior a hoy: marque la radicación como contingencia."}
        )
    if contingencia and not (data.get("contingencia_nota") or "").strip():
        raise ValidationError({"contingencia_nota": "Describa la contingencia y sus evidencias."})

    unidad_emisora = data.get("unidad_emisora")
    serie = serie_radicado(sentido, unidad_emisora)
    if sentido == SentidoCorrespondencia.SALIDA and not data.get("firmado"):
        raise ValidationError(
            {"firmado": "La salida solo se radica con el documento firmado (no se simulan firmas)."}
        )
    if sentido == SentidoCorrespondencia.INTERNA and not data.get("unidad_receptora"):
        raise ValidationError({"unidad_receptora": "Indique la dependencia receptora."})

    remitente = (data.get("remitente_nombre") or "").strip()
    if not remitente and anonimo:
        remitente = "Anónimo"
    if not remitente:
        raise ValidationError({"remitente_nombre": "El remitente es obligatorio."})

    anio = timezone.localtime(now).year
    n = siguiente_consecutivo(entity.id, serie, anio)
    requiere = data.get("requiere_respuesta") or NecesidadRespuesta.PENDIENTE
    naturaleza = data.get("naturaleza") or ""
    validate_respuesta_requerida(
        naturaleza, requiere, data.get("justificacion_sin_respuesta", ""), sentido
    )

    tipo_termino = data.get("tipo_termino") or (
        TipoTermino.LEGAL if sentido == SentidoCorrespondencia.ENTRADA else TipoTermino.SIN_TERMINO
    )
    secretaria = data.get("secretaria")
    unidad_rec = data.get("unidad_receptora")
    if sentido == SentidoCorrespondencia.INTERNA and not secretaria and unidad_rec:
        secretaria = unidad_rec.secretaria

    obj = Correspondencia(
        entity=entity,
        numero_radicado=formatear_radicado(serie, anio, n),
        anio=anio,
        consecutivo=n,
        sentido=sentido,
        tipologia=data.get("tipologia") or "oficio",
        forma_documental=data.get("forma_documental") or "",
        naturaleza=naturaleza,
        actuaciones_requeridas=list(data.get("actuaciones_requeridas") or []),
        requiere_respuesta=requiere,
        justificacion_sin_respuesta=data.get("justificacion_sin_respuesta") or "",
        tipo_termino=tipo_termino,
        fecha_radicacion=now,
        fecha_recepcion=recepcion,
        contingencia=contingencia,
        contingencia_nota=data.get("contingencia_nota") or "",
        anonimo=anonimo,
        idempotency_key=key,
        remitente_nombre=remitente,
        remitente_documento=data.get("remitente_documento") or "",
        remitente_dependencia=data.get("remitente_dependencia") or "",
        destinatario_nombre=data.get("destinatario_nombre") or "",
        destinatario_documento=data.get("destinatario_documento") or "",
        destinatario_dependencia=data.get("destinatario_dependencia") or "",
        canal=canal,
        contacto_email=data.get("contacto_email") or "",
        contacto_direccion=data.get("contacto_direccion") or "",
        asunto=data["asunto"],
        descripcion=data.get("descripcion") or "",
        numero_folios=int(data.get("numero_folios") or 1),
        secretaria=secretaria,
        assigned_to=data.get("assigned_to"),
        unidad_emisora=unidad_emisora,
        unidad_receptora=unidad_rec,
        firmado=bool(data.get("firmado")),
        firma_referencia=data.get("firma_referencia") or "",
        clasificacion_validada=data.get("clasificacion_validada", True),
        sugerencia_ia=data.get("sugerencia_ia") or {},
        created_by=user if getattr(user, "is_authenticated", False) else None,
    )
    _aplicar_termino(obj, data.get("dias_habiles_respuesta"))
    obj.estado = _estado_inicial(obj)
    obj.save()
    log_evento(
        obj,
        TipoEventoCorrespondencia.CREACION,
        user,
        {
            "numero_radicado": obj.numero_radicado,
            "sentido": obj.sentido,
            "canal": obj.canal,
            "fecha_recepcion": obj.fecha_recepcion.isoformat(),
            "contingencia": obj.contingencia,
        },
    )
    if obj.secretaria_id:
        DistribucionCorrespondencia.objects.create(
            correspondencia=obj,
            tipo=TipoDistribucion.DISTRIBUCION,
            secretaria=obj.secretaria,
            es_principal=True,
            distribuido_por=user if getattr(user, "is_authenticated", False) else None,
            justificacion="Distribución inicial en la radicación",
        )
        if obj.assigned_to_id:
            DistribucionCorrespondencia.objects.create(
                correspondencia=obj,
                tipo=TipoDistribucion.ASIGNACION,
                secretaria=obj.secretaria,
                funcionario=obj.assigned_to,
                distribuido_por=user if getattr(user, "is_authenticated", False) else None,
            )
    return obj


def crear_correspondencia(*, entity, user, data: dict) -> Correspondencia:
    """Compatibilidad: alias de `radicar_comunicacion`."""
    return radicar_comunicacion(entity=entity, user=user, data=data)


def _ensure_modificable(obj: Correspondencia) -> None:
    if obj.estado == EstadoCorrespondencia.ANULADA:
        raise ValidationError("El radicado está anulado y no admite modificaciones.")


def clasificar(obj: Correspondencia, data: dict, actor) -> Correspondencia:
    """Clasificación de la comunicación (forma, naturaleza, actuación, respuesta, término)."""
    _ensure_modificable(obj)
    antes = {
        k: getattr(obj, k)
        for k in ("forma_documental", "naturaleza", "actuaciones_requeridas", "requiere_respuesta")
    }
    naturaleza = data.get("naturaleza") or obj.naturaleza
    requiere = data.get("requiere_respuesta") or obj.requiere_respuesta
    justif = data.get("justificacion_sin_respuesta", obj.justificacion_sin_respuesta)
    validate_respuesta_requerida(naturaleza, requiere, justif, obj.sentido)
    obj.forma_documental = data.get("forma_documental") or obj.forma_documental
    obj.naturaleza = naturaleza
    if "actuaciones_requeridas" in data:
        obj.actuaciones_requeridas = list(data["actuaciones_requeridas"] or [])
    obj.requiere_respuesta = requiere
    obj.justificacion_sin_respuesta = justif or ""
    obj.clasificacion_validada = True
    if obj.tipo_termino == TipoTermino.LEGAL and not obj.fecha_vencimiento:
        _aplicar_termino(obj)
    if obj.estado == EstadoCorrespondencia.PENDIENTE_CLASIFICACION and obj.naturaleza:
        if obj.secretaria_id:
            obj.estado = (
                EstadoCorrespondencia.ASIGNADA if obj.assigned_to_id else EstadoCorrespondencia.DISTRIBUIDA
            )
        else:
            obj.estado = EstadoCorrespondencia.PENDIENTE_DISTRIBUCION
    obj.save()
    log_evento(
        obj,
        TipoEventoCorrespondencia.CLASIFICACION,
        actor,
        {
            "antes": {k: v for k, v in antes.items()},
            "despues": {
                k: getattr(obj, k)
                for k in ("forma_documental", "naturaleza", "actuaciones_requeridas", "requiere_respuesta")
            },
        },
    )
    return obj


CAMPOS_RECTIFICABLES = (
    "remitente_nombre",
    "remitente_documento",
    "remitente_dependencia",
    "destinatario_nombre",
    "destinatario_documento",
    "destinatario_dependencia",
    "canal",
    "contacto_email",
    "contacto_direccion",
    "asunto",
    "descripcion",
    "numero_folios",
    "tipologia",
)


def rectificar(obj: Correspondencia, cambios: dict, justificacion: str, actor) -> Correspondencia:
    """Rectifica metadatos conservando valor anterior, nuevo y justificación.

    El número y el sentido del radicado NO son rectificables.
    """
    _ensure_modificable(obj)
    if len((justificacion or "").strip()) < 5:
        raise ValidationError({"justificacion": "La justificación de la rectificación es obligatoria."})
    prohibidos = {"numero_radicado", "sentido", "anio", "consecutivo", "fecha_radicacion"} & set(cambios)
    if prohibidos:
        raise ValidationError(
            {k: "Este dato del radicado no puede modificarse." for k in prohibidos}
        )
    diff: dict = {}
    for campo, valor in cambios.items():
        if campo not in CAMPOS_RECTIFICABLES:
            continue
        actual = getattr(obj, campo)
        if actual != valor:
            diff[campo] = {"antes": actual, "despues": valor}
            setattr(obj, campo, valor)
    if not diff:
        return obj
    obj.save()
    log_evento(
        obj,
        TipoEventoCorrespondencia.RECTIFICACION,
        actor,
        {"cambios": diff, "justificacion": justificacion.strip()},
    )
    return obj


def cambiar_termino(
    obj: Correspondencia,
    *,
    tipo_termino: str,
    dias,
    justificacion: str,
    actor,
) -> Correspondencia:
    """Ampliación o modificación justificada del término (no se reinicia por reasignación)."""
    _ensure_modificable(obj)
    if len((justificacion or "").strip()) < 5:
        raise ValidationError({"justificacion": "La justificación es obligatoria."})
    antes = {
        "tipo_termino": obj.tipo_termino,
        "dias": obj.dias_habiles_respuesta,
        "fecha_vencimiento": obj.fecha_vencimiento.isoformat() if obj.fecha_vencimiento else None,
    }
    obj.tipo_termino = tipo_termino
    _aplicar_termino(obj, dias)
    obj.save()
    log_evento(
        obj,
        TipoEventoCorrespondencia.TERMINO,
        actor,
        {
            "antes": antes,
            "despues": {
                "tipo_termino": obj.tipo_termino,
                "dias": obj.dias_habiles_respuesta,
                "fecha_vencimiento": obj.fecha_vencimiento.isoformat() if obj.fecha_vencimiento else None,
            },
            "justificacion": justificacion.strip(),
        },
    )
    return obj


# ---------------------------------------------------------------------------
# Distribución, recepción, traslados y delegación (art. 4.2.5)
# ---------------------------------------------------------------------------


def distribuir(
    obj: Correspondencia,
    *,
    principal,
    apoyo=None,
    funcionario=None,
    actor=None,
    justificacion: str = "",
) -> Correspondencia:
    """Distribuye/traslada sin generar nuevo radicado ni modificar el término."""
    _ensure_modificable(obj)
    if obj.estado in ESTADOS_CERRADOS and obj.estado != EstadoCorrespondencia.RESPONDIDA:
        raise ValidationError("La comunicación ya está cerrada; no puede distribuirse.")
    cambio = bool(obj.secretaria_id and obj.secretaria_id != principal.id) or bool(
        obj.assigned_to_id and funcionario and obj.assigned_to_id != funcionario.id
    )
    if cambio and len((justificacion or "").strip()) < 5:
        raise ValidationError({"justificacion": "Todo traslado o reasignación requiere justificación."})
    anterior = {"secretaria_id": obj.secretaria_id, "assigned_to_id": obj.assigned_to_id}
    tipo = TipoDistribucion.REASIGNACION if cambio else TipoDistribucion.DISTRIBUCION
    actor_ok = actor if getattr(actor, "is_authenticated", False) else None

    obj.distribuciones.filter(es_principal=True, activa=True).update(activa=False)
    obj.secretaria = principal
    obj.assigned_to = funcionario
    DistribucionCorrespondencia.objects.create(
        correspondencia=obj,
        tipo=tipo,
        secretaria=principal,
        es_principal=True,
        distribuido_por=actor_ok,
        justificacion=(justificacion or "").strip(),
    )
    if funcionario:
        DistribucionCorrespondencia.objects.create(
            correspondencia=obj,
            tipo=TipoDistribucion.ASIGNACION,
            secretaria=principal,
            funcionario=funcionario,
            distribuido_por=actor_ok,
            justificacion=(justificacion or "").strip(),
        )
    if apoyo is not None:
        previos = set(obj.dependencias_apoyo.values_list("id", flat=True))
        obj.dependencias_apoyo.set([a for a in apoyo if a.id != principal.id])
        for dep in obj.dependencias_apoyo.exclude(id__in=previos):
            DistribucionCorrespondencia.objects.create(
                correspondencia=obj,
                tipo=TipoDistribucion.APOYO,
                secretaria=dep,
                distribuido_por=actor_ok,
            )
    if obj.estado in {
        EstadoCorrespondencia.RADICADA,
        EstadoCorrespondencia.PENDIENTE_DISTRIBUCION,
        EstadoCorrespondencia.DISTRIBUIDA,
        EstadoCorrespondencia.PENDIENTE_CLASIFICACION,
    }:
        if obj.estado != EstadoCorrespondencia.PENDIENTE_CLASIFICACION:
            obj.estado = (
                EstadoCorrespondencia.ASIGNADA if funcionario else EstadoCorrespondencia.DISTRIBUIDA
            )
    elif funcionario and obj.estado == EstadoCorrespondencia.DISTRIBUIDA:
        obj.estado = EstadoCorrespondencia.ASIGNADA
    obj.save()
    log_evento(
        obj,
        TipoEventoCorrespondencia.TRASLADO if cambio else TipoEventoCorrespondencia.DISTRIBUCION,
        actor,
        {
            "anterior": anterior,
            "secretaria_id": principal.id,
            "assigned_to_id": funcionario.id if funcionario else None,
            "apoyo": [a.id for a in (apoyo or [])],
            "justificacion": (justificacion or "").strip(),
        },
    )
    return obj


def asignar(obj: Correspondencia, *, secretaria, assigned_to=None, actor=None, justificacion: str = ""):
    """Compatibilidad: asignación = distribución con funcionario."""
    return distribuir(
        obj, principal=secretaria, funcionario=assigned_to, actor=actor, justificacion=justificacion
    )


def delegar(obj: Correspondencia, *, funcionario, actor, justificacion: str) -> Correspondencia:
    _ensure_modificable(obj)
    if len((justificacion or "").strip()) < 5:
        raise ValidationError({"justificacion": "La delegación requiere justificación."})
    DistribucionCorrespondencia.objects.create(
        correspondencia=obj,
        tipo=TipoDistribucion.DELEGACION,
        secretaria=obj.secretaria,
        funcionario=funcionario,
        delegado_de=actor,
        distribuido_por=actor,
        justificacion=justificacion.strip(),
    )
    obj.assigned_to = funcionario
    if obj.estado in {EstadoCorrespondencia.DISTRIBUIDA, EstadoCorrespondencia.PENDIENTE_DISTRIBUCION}:
        obj.estado = EstadoCorrespondencia.ASIGNADA
    obj.save()
    log_evento(
        obj,
        TipoEventoCorrespondencia.TRASLADO,
        actor,
        {"delegacion_a": funcionario.id, "justificacion": justificacion.strip()},
    )
    return obj


def recibir(obj: Correspondencia, actor, *, es_admin: bool = False) -> list[DistribucionCorrespondencia]:
    """Constancia de recepción por el funcionario/dependencia competente."""
    _ensure_modificable(obj)
    pendientes = obj.distribuciones.filter(activa=True, fecha_recepcion__isnull=True).filter(
        Q(funcionario_id=actor.id) | Q(secretaria_id=getattr(actor, "secretaria_id", None))
    )
    if es_admin:
        pendientes = obj.distribuciones.filter(activa=True, fecha_recepcion__isnull=True)
    ahora = timezone.now()
    marcadas = list(pendientes)
    for d in marcadas:
        d.recibido_por = actor
        d.fecha_recepcion = ahora
        d.save(update_fields=["recibido_por", "fecha_recepcion"])
    if not marcadas:
        raise ValidationError("No hay distribuciones pendientes de recepción para este usuario.")
    log_evento(
        obj,
        TipoEventoCorrespondencia.RECEPCION,
        actor,
        {"distribuciones": [d.id for d in marcadas], "fecha": ahora.isoformat()},
    )
    return marcadas


# ---------------------------------------------------------------------------
# Estados
# ---------------------------------------------------------------------------


def cambiar_estado(
    obj: Correspondencia, nuevo_estado: str, actor, justificacion: str = ""
) -> Correspondencia:
    if nuevo_estado not in {c.value for c in EstadoCorrespondencia}:
        raise ValidationError({"estado": "Estado inválido."})
    anterior = obj.estado
    if anterior == nuevo_estado:
        return obj
    _ensure_modificable(obj)
    if nuevo_estado == EstadoCorrespondencia.ANULADA:
        raise ValidationError({"estado": "Un radicado solo se anula mediante el procedimiento de anulación."})
    if nuevo_estado in {
        EstadoCorrespondencia.PENDIENTE_CLASIFICACION,
        EstadoCorrespondencia.PENDIENTE_DISTRIBUCION,
    }:
        raise ValidationError({"estado": "Estado gestionado por el sistema (clasificación/distribución)."})
    if anterior in {EstadoCorrespondencia.FINALIZADA, EstadoCorrespondencia.CERRADA}:
        if nuevo_estado != EstadoCorrespondencia.ARCHIVADA:
            raise ValidationError({"estado": "La comunicación finalizada no puede reabrirse."})
    if nuevo_estado == EstadoCorrespondencia.GESTIONADA_SIN_RESPUESTA:
        validate_respuesta_requerida(
            obj.naturaleza, NecesidadRespuesta.NO, obj.justificacion_sin_respuesta, obj.sentido
        )
        if obj.requiere_respuesta != NecesidadRespuesta.NO:
            raise ValidationError(
                {"estado": "Solo si la comunicación está marcada como 'no requiere respuesta'."}
            )
    if nuevo_estado == EstadoCorrespondencia.RESPONDIDA and obj.sentido == SentidoCorrespondencia.ENTRADA:
        if not obj.relaciones_salientes.exists() and not obj.respuesta_texto:
            raise ValidationError({"estado": "Registre la respuesta (salida radicada) antes de marcarla respondida."})
    if nuevo_estado in {EstadoCorrespondencia.FINALIZADA, EstadoCorrespondencia.CERRADA}:
        if (
            obj.sentido == SentidoCorrespondencia.ENTRADA
            and obj.requiere_respuesta == NecesidadRespuesta.SI
            and anterior != EstadoCorrespondencia.RESPONDIDA
        ):
            raise ValidationError({"estado": "Debe estar respondida antes de finalizar."})
        if obj.requiere_respuesta == NecesidadRespuesta.PENDIENTE and obj.sentido == SentidoCorrespondencia.ENTRADA \
                and anterior not in {EstadoCorrespondencia.RESPONDIDA, EstadoCorrespondencia.GESTIONADA_SIN_RESPUESTA}:
            raise ValidationError({"estado": "Determine si requiere respuesta antes de finalizar."})
    obj.estado = nuevo_estado
    obj.save(update_fields=["estado", "updated_at"])
    log_evento(
        obj,
        TipoEventoCorrespondencia.CAMBIO_ESTADO,
        actor,
        {"desde": anterior, "hacia": nuevo_estado, "justificacion": (justificacion or "").strip()},
    )
    return obj


def responder(obj: Correspondencia, texto: str, actor) -> Correspondencia:
    """Registro de respuesta en el radicado de entrada (la salida se radica aparte)."""
    _ensure_modificable(obj)
    texto = (texto or "").strip()
    if not texto:
        raise ValidationError({"respuesta_texto": "La respuesta es obligatoria."})
    obj.respuesta_texto = texto
    obj.fecha_respuesta = timezone.now()
    obj.estado = EstadoCorrespondencia.RESPONDIDA
    obj.save(update_fields=["respuesta_texto", "fecha_respuesta", "estado", "updated_at"])
    log_evento(
        obj,
        TipoEventoCorrespondencia.RESPUESTA,
        actor,
        {"fecha_respuesta": obj.fecha_respuesta.isoformat()},
    )
    return obj


# ---------------------------------------------------------------------------
# Salida, relaciones y envíos (arts. 4.1.3 y 4.2.7)
# ---------------------------------------------------------------------------


def relacionar(origen: Correspondencia, destino: Correspondencia, tipo: str, actor):
    if origen.id == destino.id:
        raise ValidationError("No se puede relacionar una comunicación consigo misma.")
    if origen.entity_id != destino.entity_id:
        raise ValidationError("Las comunicaciones pertenecen a entidades distintas.")
    if tipo not in {t.value for t in TipoRelacion}:
        raise ValidationError({"tipo": "Tipo de relación inválido."})
    rel, creada = RelacionCorrespondencia.objects.get_or_create(
        origen=origen, destino=destino, tipo=tipo, defaults={"created_by": actor}
    )
    if creada:
        for c, otro in ((origen, destino), (destino, origen)):
            log_evento(
                c,
                TipoEventoCorrespondencia.RELACION,
                actor,
                {"tipo": tipo, "relacionada": otro.numero_radicado},
            )
    return rel


@transaction.atomic
def radicar_salida(
    entrada: Correspondencia | None,
    *,
    entity,
    user,
    data: dict,
    tipo_relacion: str = TipoRelacion.RESPUESTA_DEFINITIVA,
    entradas_adicionales=None,
) -> Correspondencia:
    """Radica una salida (opcionalmente respondiendo una o varias entradas) y crea su envío."""
    data = {**data, "sentido": SentidoCorrespondencia.SALIDA}
    if entrada is not None:
        _ensure_modificable(entrada)
        data.setdefault("destinatario_nombre", entrada.remitente_nombre)
        data.setdefault("destinatario_documento", entrada.remitente_documento)
        data.setdefault("contacto_email", entrada.contacto_email)
        data.setdefault("contacto_direccion", entrada.contacto_direccion)
        data.setdefault("remitente_nombre", entrada.secretaria.nombre if entrada.secretaria_id else "Entidad")
        data.setdefault("asunto", f"Respuesta a {entrada.numero_radicado}: {entrada.asunto}"[:500])
        if not data.get("secretaria"):
            data["secretaria"] = entrada.secretaria
    elif not data.get("remitente_nombre"):
        data["remitente_nombre"] = data["secretaria"].nombre if data.get("secretaria") else "Entidad"
    salida = radicar_comunicacion(entity=entity, user=user, data=data)
    todas = ([entrada] if entrada else []) + list(entradas_adicionales or [])
    for ent in todas:
        relacionar(ent, salida, tipo_relacion, user)
        if tipo_relacion == TipoRelacion.RESPUESTA_DEFINITIVA and ent.estado in ESTADOS_ABIERTOS:
            ent.estado = EstadoCorrespondencia.RESPONDIDA
            ent.fecha_respuesta = ent.fecha_respuesta or salida.fecha_radicacion
            ent.save(update_fields=["estado", "fecha_respuesta", "updated_at"])
            log_evento(
                ent,
                TipoEventoCorrespondencia.RESPUESTA,
                user,
                {"salida": salida.numero_radicado, "tipo": tipo_relacion},
            )
    EnvioCorrespondencia.objects.create(
        correspondencia=salida,
        destinatario_nombre=salida.destinatario_nombre,
        destinatario_contacto=salida.contacto_email or salida.contacto_direccion,
        registrado_por=user,
    )
    return salida


def _evidencia_key(corr: Correspondencia, filename: str) -> str:
    safe = get_valid_filename(filename) or "evidencia"
    return f"{corr.entity_id}/{corr.id}/evidencia/{uuid.uuid4().hex}_{safe}"


def _guardar_evidencia(corr: Correspondencia, uploaded_file) -> tuple[str, str]:
    if not uploaded_file:
        return "", ""
    name = get_valid_filename(getattr(uploaded_file, "name", "") or "evidencia")
    size = int(getattr(uploaded_file, "size", 0) or 0)
    validate_uploaded_file(name, size, field="evidencia")
    key = _evidencia_key(corr, name)
    correspondencia_file_storage().save(key, uploaded_file)
    return key, name


def registrar_envio(
    envio: EnvioCorrespondencia, *, medio: str, actor, evidencia=None, observaciones: str = ""
) -> EnvioCorrespondencia:
    corr = envio.correspondencia
    _ensure_modificable(corr)
    if envio.estado != EstadoEnvio.PENDIENTE:
        raise ValidationError("El envío ya fue registrado.")
    if not corr.firmado:
        raise ValidationError("El documento está pendiente de firma; no puede enviarse.")
    key, name = _guardar_evidencia(corr, evidencia)
    envio.medio = medio
    envio.estado = EstadoEnvio.ENVIADO
    envio.fecha_envio = timezone.now()
    envio.observaciones = observaciones
    if key:
        envio.evidencia_b2_key, envio.evidencia_nombre = key, name
    envio.registrado_por = actor
    envio.save()
    log_evento(
        corr,
        TipoEventoCorrespondencia.ENVIO,
        actor,
        {"envio_id": envio.id, "estado": envio.estado, "medio": medio, "fecha_envio": envio.fecha_envio.isoformat()},
    )
    return envio


def registrar_entrega(
    envio: EnvioCorrespondencia, *, entregado: bool, actor, evidencia=None, observaciones: str = ""
) -> EnvioCorrespondencia:
    corr = envio.correspondencia
    if envio.estado not in {EstadoEnvio.ENVIADO, EstadoEnvio.NO_ENTREGADO}:
        raise ValidationError("Registre primero el envío.")
    key, name = _guardar_evidencia(corr, evidencia)
    envio.estado = EstadoEnvio.ENTREGADO if entregado else EstadoEnvio.NO_ENTREGADO
    envio.fecha_entrega = timezone.now() if entregado else None
    if observaciones:
        envio.observaciones = (envio.observaciones + "\n" + observaciones).strip()
    if key:
        envio.evidencia_b2_key, envio.evidencia_nombre = key, name
    envio.save()
    detalle = {"envio_id": envio.id, "estado": envio.estado}
    log_evento(corr, TipoEventoCorrespondencia.ENVIO, actor, detalle)
    if entregado:
        if corr.estado in ESTADOS_ABIERTOS:
            corr.estado = EstadoCorrespondencia.FINALIZADA
            corr.save(update_fields=["estado", "updated_at"])
    else:
        # Devolver al área competente para verificar datos y gestionar de nuevo la entrega.
        if corr.secretaria_id:
            DistribucionCorrespondencia.objects.create(
                correspondencia=corr,
                tipo=TipoDistribucion.DEVOLUCION,
                secretaria=corr.secretaria,
                distribuido_por=actor,
                justificacion=(observaciones or "No entregado: verificar datos del destinatario"),
            )
        if corr.estado in ESTADOS_ABIERTOS or corr.estado == EstadoCorrespondencia.RESPONDIDA:
            corr.estado = EstadoCorrespondencia.PENDIENTE_INFORMACION
            corr.save(update_fields=["estado", "updated_at"])
    return envio


def reenviar(envio: EnvioCorrespondencia, actor, *, destinatario_contacto: str = "") -> EnvioCorrespondencia:
    """Reenvío del mismo documento: nuevo envío, NO nuevo radicado."""
    corr = envio.correspondencia
    _ensure_modificable(corr)
    nuevo = EnvioCorrespondencia.objects.create(
        correspondencia=corr,
        destinatario_nombre=envio.destinatario_nombre,
        destinatario_contacto=destinatario_contacto or envio.destinatario_contacto,
        reenvio_de=envio,
        registrado_por=actor,
    )
    if corr.estado == EstadoCorrespondencia.PENDIENTE_INFORMACION:
        corr.estado = EstadoCorrespondencia.RADICADA
        corr.save(update_fields=["estado", "updated_at"])
    log_evento(
        corr,
        TipoEventoCorrespondencia.ENVIO,
        actor,
        {"envio_id": nuevo.id, "estado": nuevo.estado, "reenvio_de": envio.id},
    )
    return nuevo


# ---------------------------------------------------------------------------
# Anulación (art. 4.2.3, parágrafo 4)
# ---------------------------------------------------------------------------


@transaction.atomic
def anular(
    obj: Correspondencia, *, motivo: str, justificacion: str, actor, acta_file, responsable=None
) -> AnulacionRadicado:
    if obj.estado == EstadoCorrespondencia.ANULADA:
        raise ValidationError("El radicado ya está anulado.")
    if not (motivo or "").strip() or len((justificacion or "").strip()) < 10:
        raise ValidationError(
            {"justificacion": "Indique motivo y justificación (mín. 10 caracteres)."}
        )
    if not acta_file:
        raise ValidationError(
            {"acta": "Adjunte el acta o documento equivalente firmado por el jefe del área responsable."}
        )
    key, name = _guardar_evidencia(obj, acta_file)
    anulacion = AnulacionRadicado.objects.create(
        correspondencia=obj,
        numero_radicado=obj.numero_radicado,
        motivo=motivo.strip(),
        justificacion=justificacion.strip(),
        solicitante=actor,
        responsable=responsable or actor,
        acta_b2_key=key,
        acta_nombre=name,
    )
    anterior = obj.estado
    obj.estado = EstadoCorrespondencia.ANULADA
    obj.save(update_fields=["estado", "updated_at"])
    log_evento(
        obj,
        TipoEventoCorrespondencia.ANULACION,
        actor,
        {"desde": anterior, "motivo": motivo.strip(), "acta": name},
    )
    return anulacion


# ---------------------------------------------------------------------------
# Actos administrativos (arts. 4.2.9 y 4.2.10)
# ---------------------------------------------------------------------------

SERIE_ACTO = {TipoActo.DECRETO: "DEC", TipoActo.RESOLUCION: "RES", TipoActo.OTRO: "ACT"}


@transaction.atomic
def crear_acto(*, entity, user, data: dict, documento=None) -> RegistroActoAdministrativo:
    tipo = data["tipo"]
    if tipo == TipoActo.OTRO and not (data.get("tipo_otro") or "").strip():
        raise ValidationError({"tipo_otro": "Indique el tipo de acto administrativo."})
    serie = SERIE_ACTO[tipo]
    anio = timezone.localdate().year
    n = siguiente_consecutivo_acto(entity.id, serie, anio)
    key = name = ""
    acto = RegistroActoAdministrativo(
        entity=entity,
        tipo=tipo,
        tipo_otro=data.get("tipo_otro") or "",
        anio=anio,
        consecutivo=n,
        numero=formatear_radicado(serie, anio, n),
        fecha=data.get("fecha") or timezone.localdate(),
        oficina_responsable=data.get("oficina_responsable"),
        descripcion=data["descripcion"],
        expediente=data.get("expediente"),
        correspondencia=data.get("correspondencia"),
        created_by=user,
    )
    acto.save()
    if documento:
        nombre = get_valid_filename(getattr(documento, "name", "") or "acto")
        validate_uploaded_file(nombre, int(getattr(documento, "size", 0) or 0), field="documento")
        key = f"{entity.id}/actos/{acto.id}/{uuid.uuid4().hex}_{nombre}"
        correspondencia_file_storage().save(key, documento)
        acto.documento_b2_key, acto.documento_nombre = key, nombre
        acto.save(update_fields=["documento_b2_key", "documento_nombre"])
    return acto


def siguiente_consecutivo_acto(entity_id: int, serie: str, anio: int) -> int:
    prefix = f"{serie}-{anio}-"
    existentes = RegistroActoAdministrativo.objects.filter(
        entity_id=entity_id, numero__startswith=prefix
    ).values_list("consecutivo", flat=True)
    # inicializa sin colisión con números ya asignados
    with transaction.atomic():
        row, creada = ConsecutivoRadicacion.objects.select_for_update().get_or_create(
            entity_id=entity_id, serie=serie, anio=anio, defaults={"ultimo": max(existentes, default=0)}
        )
        row.ultimo += 1
        row.save(update_fields=["ultimo"])
        return row.ultimo


def notificar_acto(acto: RegistroActoAdministrativo, *, actor, data: dict, evidencia=None):
    key = name = ""
    if evidencia:
        nombre = get_valid_filename(getattr(evidencia, "name", "") or "evidencia")
        validate_uploaded_file(nombre, int(getattr(evidencia, "size", 0) or 0), field="evidencia")
        key = f"{acto.entity_id}/actos/{acto.id}/notif/{uuid.uuid4().hex}_{nombre}"
        correspondencia_file_storage().save(key, evidencia)
        name = nombre
    return NotificacionActo.objects.create(
        acto=acto,
        medio=data.get("medio", ""),
        destinatario=data.get("destinatario", ""),
        observaciones=data.get("observaciones", ""),
        correspondencia=data.get("correspondencia"),
        evidencia_b2_key=key,
        evidencia_nombre=name,
        registrado_por=actor,
    )


# ---------------------------------------------------------------------------
# Expediente (integración archivística, art. 4.2.5 parágrafo)
# ---------------------------------------------------------------------------


def vincular_expediente(obj: Correspondencia, expediente, actor) -> Correspondencia:
    from apps.gestion_documental import services as gd

    _ensure_modificable(obj)
    if expediente.entity_id != obj.entity_id:
        raise ValidationError({"expediente": "El expediente pertenece a otra entidad."})
    if obj.expediente_id and obj.expediente_id != expediente.id:
        raise ValidationError({"expediente": "La comunicación ya está vinculada a otro expediente."})
    gd.ensure_expediente_modificable(expediente)
    obj.expediente = expediente
    obj.save(update_fields=["expediente", "updated_at"])
    gd.incorporar_comunicacion(expediente, obj, actor)
    log_evento(
        obj,
        TipoEventoCorrespondencia.EXPEDIENTE,
        actor,
        {"expediente_id": expediente.id, "codigo": expediente.codigo},
    )
    return obj


def compute_stats(qs) -> dict:
    today = timezone.localdate()
    now = timezone.now()
    base = qs
    abiertos = list(ESTADOS_ABIERTOS)
    hoy = base.filter(fecha_radicacion__date=today).count()
    en_tramite = base.filter(estado__in=abiertos).count()
    vencidas = base.filter(fecha_vencimiento__lt=now, estado__in=abiertos).count()
    por_sentido = {
        row["sentido"]: row["c"] for row in base.values("sentido").annotate(c=Count("id"))
    }
    por_estado = {
        row["estado"]: row["c"] for row in base.values("estado").annotate(c=Count("id"))
    }
    return {
        "hoy": hoy,
        "en_tramite": en_tramite,
        "vencidas": vencidas,
        "total": base.count(),
        "pendientes_clasificacion": por_estado.get("pendiente_clasificacion", 0),
        "pendientes_distribucion": por_estado.get("pendiente_distribucion", 0),
        "anuladas": por_estado.get("anulada", 0),
        "por_sentido": {
            "entrada": por_sentido.get("entrada", 0),
            "salida": por_sentido.get("salida", 0),
            "interna": por_sentido.get("interna", 0),
        },
        "por_estado": por_estado,
    }
