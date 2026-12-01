"""Servicios: almacenamiento, eventos, radicados, importación."""
from __future__ import annotations

import hashlib
import logging
import uuid
from io import BytesIO

from dateutil.relativedelta import relativedelta
from django.db import transaction
from django.utils import timezone
from django.utils.text import get_valid_filename
from openpyxl import load_workbook
from rest_framework.exceptions import ValidationError

from apps.common.file_delivery import signed_gestion_documental_url
from apps.common.storages import gestion_documental_file_storage
from apps.entities.models import Entity

from .models import (
    DisposicionFinal,
    DocumentoExpediente,
    EstadoDisposicion,
    EstadoInstrumento,
    IndiceElectronico,
    TipoInstrumento,
    EstadoExpediente,
    EstadoTransferencia,
    EtapaExpediente,
    EventoGD,
    Expediente,
    InstrumentoArchivistico,
    SerieDocumental,
    TipoEventoGD,
    TipoTransferencia,
    Transferencia,
)
from .storage_paths import acta_b2_key, documento_b2_key, instrumento_b2_key
from .validators import validate_archivo

logger = logging.getLogger(__name__)


def log_evento(entity: Entity, tipo: str, actor, detalle: dict | None = None) -> EventoGD:
    return EventoGD.objects.create(
        entity=entity,
        tipo=tipo,
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        detalle=detalle or {},
    )


def next_codigo_expediente(entity_id: int) -> str:
    prefix = f"EXP-{timezone.localtime().strftime('%Y%m%d')}-"
    last = (
        Expediente.objects.filter(entity_id=entity_id, codigo__startswith=prefix)
        .order_by("-codigo")
        .values_list("codigo", flat=True)
        .first()
    )
    seq = 1
    if last:
        try:
            seq = int(last.rsplit("-", 1)[-1]) + 1
        except ValueError:
            seq = 1
    return f"{prefix}{seq:04d}"


def upload_to_b2(key: str, content: bytes, content_type: str = "") -> None:
    storage = gestion_documental_file_storage()
    storage.save(key, BytesIO(content))
    logger.debug("GD upload %s (%s bytes)", key, len(content))


def upload_instrumento_archivo(instrumento: InstrumentoArchivistico, uploaded_file, actor) -> InstrumentoArchivistico:
    validate_archivo(uploaded_file.name, uploaded_file.size)
    content = uploaded_file.read()
    key = instrumento_b2_key(instrumento.entity_id, instrumento.id, uploaded_file.name)
    upload_to_b2(key, content, uploaded_file.content_type or "")
    instrumento.b2_key = key
    instrumento.nombre_archivo = get_valid_filename(uploaded_file.name)
    instrumento.content_type = uploaded_file.content_type or ""
    instrumento.size = len(content)
    instrumento.save(
        update_fields=["b2_key", "nombre_archivo", "content_type", "size", "updated_at"]
    )
    log_evento(
        instrumento.entity,
        TipoEventoGD.INSTRUMENTO,
        actor,
        {"instrumento_id": instrumento.id, "archivo": instrumento.nombre_archivo},
    )
    return instrumento


def upload_documento_expediente(expediente: Expediente, uploaded_file, actor, **meta) -> "DocumentoExpediente":
    ensure_expediente_modificable(expediente)
    validate_archivo(uploaded_file.name, uploaded_file.size)
    content = uploaded_file.read()
    sha = hashlib.sha256(content).hexdigest()
    key = documento_b2_key(expediente.entity_id, expediente.id, uploaded_file.name)
    upload_to_b2(key, content, uploaded_file.content_type or "")

    last_version = (
        DocumentoExpediente.objects.filter(expediente=expediente, nombre=uploaded_file.name)
        .order_by("-version")
        .values_list("version", flat=True)
        .first()
    )
    version = (last_version or 0) + 1

    doc = DocumentoExpediente.objects.create(
        expediente=expediente,
        entity=expediente.entity,
        nombre=get_valid_filename(uploaded_file.name),
        tipo_documental=meta.get("tipo_documental", ""),
        b2_key=key,
        content_type=uploaded_file.content_type or "",
        size=len(content),
        sha256=sha,
        version=version,
        folio_inicio=meta.get("folio_inicio"),
        folio_fin=meta.get("folio_fin"),
        fecha_documento=meta.get("fecha_documento"),
        orden=_siguiente_orden(expediente),
        uploaded_by=actor,
    )
    fd = doc.fecha_documento
    if isinstance(fd, str):
        from datetime import date as _date

        try:
            fd = _date.fromisoformat(fd)
        except ValueError:
            fd = None
    _actualizar_extremas(expediente, fd)
    actualizar_indice(expediente)
    log_evento(
        expediente.entity,
        TipoEventoGD.DOCUMENTO,
        actor,
        {"expediente_id": expediente.id, "documento_id": doc.id, "nombre": doc.nombre},
    )
    return doc


def importar_series_excel(entity: Entity, uploaded_file, actor, *, instrumento_id: int | None = None) -> dict:
    if instrumento_id:
        _inst = InstrumentoArchivistico.objects.filter(pk=instrumento_id, entity=entity).first()
        if _inst and _inst.estado != EstadoInstrumento.BORRADOR:
            raise ValidationError(
                "Solo se pueden importar series en una versión en borrador. "
                "Cree una nueva versión de la TRD para modificarla."
            )
    wb = load_workbook(uploaded_file, read_only=True, data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(min_row=2, values_only=True))
    created = 0
    updated = 0
    instrumento = None
    if instrumento_id:
        instrumento = InstrumentoArchivistico.objects.filter(pk=instrumento_id, entity=entity).first()
        if instrumento and instrumento.estado != EstadoInstrumento.BORRADOR:
            raise ValidationError(
                "Solo se pueden importar series en una versión en borrador. "
                "Cree una nueva versión de la TRD para modificarla."
            )

    for row in rows:
        if not row or not row[0]:
            continue
        codigo = str(row[0]).strip()
        nombre = str(row[1] or "").strip() or codigo
        es_subserie = str(row[2] or "").strip().lower() in {"1", "true", "si", "sí", "subserie"}
        parent_codigo = str(row[3] or "").strip() if row[3] else ""
        ret_g = int(row[4] or 0) if row[4] is not None else 0
        ret_c = int(row[5] or 0) if row[5] is not None else 0
        disp = str(row[6] or "CT").strip().upper()[:2]
        if disp not in {c.value for c in DisposicionFinal}:
            disp = DisposicionFinal.CT
        parent = None
        if parent_codigo:
            parent = SerieDocumental.objects.filter(
                entity=entity, codigo=parent_codigo, es_subserie=False, instrumento=instrumento
            ).first()
        lookup = {"entity": entity, "codigo": codigo}
        if instrumento:
            lookup["instrumento"] = instrumento
        else:
            lookup["instrumento__isnull"] = True
        obj, was_created = SerieDocumental.objects.update_or_create(
            **lookup,
            defaults={
                "nombre": nombre,
                "es_subserie": es_subserie,
                "parent": parent,
                "retencion_gestion_anios": ret_g,
                "retencion_central_anios": ret_c,
                "disposicion_final": disp,
                "is_active": True,
            },
        )
        if was_created:
            created += 1
        else:
            updated += 1

    log_evento(entity, TipoEventoGD.INSTRUMENTO, actor, {"import_series": {"created": created, "updated": updated}})
    return {"created": created, "updated": updated, "total_rows": len(rows)}


def archivo_url(b2_key: str, filename: str | None = None, origen: str = "gd") -> str | None:
    if not b2_key:
        return None
    from django.conf import settings

    from apps.common.file_delivery import (
        signed_correspondencia_url,
        signed_pqrs_url,
    )

    if settings.USE_B2_STORAGE and settings.FILE_DELIVERY_SIGNING_KEY:
        signer = {
            "gd": signed_gestion_documental_url,
            "correspondencia": signed_correspondencia_url,
            "pqrs": signed_pqrs_url,
        }.get(origen, signed_gestion_documental_url)
        return signer(b2_key, filename=filename)
    return None


# ---------------------------------------------------------------------------
# Expedientes: inmutabilidad, incorporación de comunicaciones e índice electrónico
# (Acuerdo 001/2024, arts. 4.3.1.7, 4.3.2.1 a 4.3.2.4)
# ---------------------------------------------------------------------------

import json  # noqa: E402


def ensure_expediente_modificable(expediente: Expediente) -> None:
    """Un expediente cerrado, pendiente de cierre o transferido no admite cambios ordinarios."""
    if expediente.estado in (EstadoExpediente.CERRADO, EstadoExpediente.PENDIENTE_CIERRE):
        raise ValidationError(
            "El expediente está cerrado o pendiente de cierre; no admite modificaciones ordinarias."
        )
    if expediente.etapa != EtapaExpediente.GESTION:
        raise ValidationError(
            "El expediente ya fue transferido; no se pueden incorporar nuevos documentos."
        )


def _storage_para(origen: str):
    from apps.common.storages import correspondencia_file_storage, pqrs_file_storage

    return {
        "gd": gestion_documental_file_storage,
        "correspondencia": correspondencia_file_storage,
        "pqrs": pqrs_file_storage,
    }[origen]()


def calcular_sha256_storage(origen: str, key: str) -> str:
    """Hash del objeto almacenado (lectura en streaming). '' si no se puede leer."""
    try:
        h = hashlib.sha256()
        with _storage_para(origen).open(key, "rb") as fh:
            for chunk in iter(lambda: fh.read(1024 * 1024), b""):
                h.update(chunk)
        return h.hexdigest()
    except Exception as exc:  # noqa: BLE001
        logger.warning("No se pudo calcular sha256 de %s/%s: %s", origen, key, exc)
        return ""


def _siguiente_orden(expediente: Expediente) -> int:
    from django.db.models import Max

    return (
        DocumentoExpediente.objects.filter(expediente=expediente).aggregate(m=Max("orden"))["m"] or 0
    ) + 1


def _actualizar_extremas(expediente: Expediente, fecha) -> None:
    if not fecha:
        return
    cambio = False
    if not expediente.fecha_extrema_inicial or fecha < expediente.fecha_extrema_inicial:
        expediente.fecha_extrema_inicial = fecha
        cambio = True
    if not expediente.fecha_extrema_final or fecha > expediente.fecha_extrema_final:
        expediente.fecha_extrema_final = fecha
        cambio = True
    if cambio:
        expediente.save(update_fields=["fecha_extrema_inicial", "fecha_extrema_final", "updated_at"])


def _incorporar_referencia(
    expediente: Expediente,
    *,
    origen: str,
    origen_tipo: str,
    origen_id: int,
    nombre: str,
    key: str,
    content_type: str,
    size: int,
    tipo_documental: str,
    fecha_documento,
    actor,
) -> DocumentoExpediente | None:
    """Incorpora por referencia (sin duplicar el archivo en almacenamiento)."""
    if DocumentoExpediente.objects.filter(
        expediente=expediente, origen_tipo=origen_tipo, origen_id=origen_id
    ).exists():
        return None
    doc = DocumentoExpediente.objects.create(
        expediente=expediente,
        entity=expediente.entity,
        nombre=nombre,
        tipo_documental=tipo_documental,
        b2_key=key,
        content_type=content_type or "",
        size=size or 0,
        sha256=calcular_sha256_storage(origen, key),
        storage_origen=origen,
        origen_tipo=origen_tipo,
        origen_id=origen_id,
        orden=_siguiente_orden(expediente),
        fecha_documento=fecha_documento,
        uploaded_by=actor if getattr(actor, "is_authenticated", False) else None,
    )
    _actualizar_extremas(expediente, fecha_documento)
    return doc


def incorporar_anexo_comunicacion(expediente: Expediente, corr, anexo, actor):
    if anexo.tipo == "borrador":
        return None
    doc = _incorporar_referencia(
        expediente,
        origen="correspondencia",
        origen_tipo="correspondencia_anexo",
        origen_id=anexo.id,
        nombre=anexo.nombre,
        key=anexo.b2_key,
        content_type=anexo.content_type,
        size=anexo.size,
        tipo_documental=f"{corr.numero_radicado} · {anexo.get_tipo_display()}",
        fecha_documento=timezone.localtime(corr.fecha_radicacion).date(),
        actor=actor,
    )
    if doc:
        actualizar_indice(expediente)
    return doc


def incorporar_archivo_pqrs(expediente: Expediente, pqrs, archivo, actor):
    if archivo.retirado:
        return None
    return _incorporar_referencia(
        expediente,
        origen="pqrs",
        origen_tipo="pqrs_archivo",
        origen_id=archivo.id,
        nombre=archivo.nombre_original or archivo.archivo.name.rsplit("/", 1)[-1],
        key=archivo.archivo.name,
        content_type=archivo.content_type,
        size=archivo.size,
        tipo_documental=f"{pqrs.numero_radicado} · Anexo del ciudadano",
        fecha_documento=timezone.localtime(archivo.created_at).date(),
        actor=actor,
    )


@transaction.atomic
def incorporar_comunicacion(expediente: Expediente, corr, actor) -> int:
    """Incorpora las actuaciones y documentos de una comunicación (y su PQRS) al expediente."""
    ensure_expediente_modificable(expediente)
    n = 0
    for anexo in corr.anexos.exclude(tipo="borrador"):
        if incorporar_anexo_comunicacion(expediente, corr, anexo, actor):
            n += 1
    pqrs = getattr(corr, "pqrs", None) if hasattr(corr, "pqrs") else None
    if pqrs is not None:
        for arch in pqrs.archivos.filter(retirado=False):
            if incorporar_archivo_pqrs(expediente, pqrs, arch, actor):
                n += 1
    _actualizar_extremas(expediente, timezone.localtime(corr.fecha_radicacion).date())
    actualizar_indice(expediente)
    log_evento(
        expediente.entity,
        TipoEventoGD.COMUNICACION,
        actor,
        {"expediente_id": expediente.id, "radicado": corr.numero_radicado, "documentos": n},
    )
    return n


def _item_indice(doc: DocumentoExpediente) -> dict:
    ext = doc.nombre.rsplit(".", 1)[-1].lower() if "." in doc.nombre else ""
    return {
        "id": doc.id,
        "orden": doc.orden,
        "nombre": doc.nombre,
        "tipo_documental": doc.tipo_documental,
        "fecha_documento": doc.fecha_documento.isoformat() if doc.fecha_documento else None,
        "formato": ext or doc.content_type,
        "tamano": doc.size,
        "sha256": doc.sha256,
        "referencia": f"{doc.storage_origen}:{doc.b2_key}",
        "folio_inicio": doc.folio_inicio,
        "folio_fin": doc.folio_fin,
        "soporte_fisico": doc.soporte_fisico,
    }


def _hash_items(items: list[dict]) -> str:
    payload = json.dumps(items, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def actualizar_indice(expediente: Expediente, *, definitivo: bool = False) -> IndiceElectronico:
    """Actualiza el índice provisional (o genera la representación definitiva)."""
    items = [
        _item_indice(d)
        for d in DocumentoExpediente.objects.filter(expediente=expediente).order_by("orden", "id")
    ]
    h = _hash_items(items)
    if definitivo:
        ultima = expediente.indices.order_by("-version").first()
        version = (ultima.version if ultima else 0) + 1
        return IndiceElectronico.objects.create(
            entity=expediente.entity,
            expediente=expediente,
            version=version,
            es_definitivo=True,
            items=items,
            hash_indice=h,
        )
    prov = expediente.indices.filter(es_definitivo=False).first()
    if prov:
        prov.items, prov.hash_indice = items, h
        prov.save(update_fields=["items", "hash_indice", "generado_at"])
        return prov
    ultima = expediente.indices.order_by("-version").first()
    return IndiceElectronico.objects.create(
        entity=expediente.entity,
        expediente=expediente,
        version=(ultima.version if ultima else 0) + 1,
        es_definitivo=False,
        items=items,
        hash_indice=h,
    )


def verificar_integridad(expediente: Expediente) -> dict:
    """Recalcula los hashes de cada documento contra el almacenamiento."""
    resultados = []
    for d in DocumentoExpediente.objects.filter(expediente=expediente).order_by("orden", "id"):
        actual = calcular_sha256_storage(d.storage_origen, d.b2_key) if d.b2_key else ""
        resultados.append(
            {
                "id": d.id,
                "nombre": d.nombre,
                "orden": d.orden,
                "sha256_registrado": d.sha256,
                "sha256_actual": actual,
                "ok": bool(d.sha256) and d.sha256 == actual,
            }
        )
    indice = expediente.indices.order_by("-version").first()
    indice_ok = True
    if indice and indice.es_definitivo:
        indice_ok = _hash_items([_item_indice(d) for d in expediente.documentos.order_by("orden", "id")]) == indice.hash_indice
    return {
        "expediente_id": expediente.id,
        "integro": all(r["ok"] for r in resultados) and indice_ok,
        "indice_coincide": indice_ok,
        "documentos": resultados,
    }


def reordenar_documentos(expediente: Expediente, orden_ids: list[int], actor) -> None:
    ensure_expediente_modificable(expediente)
    ids = list(
        DocumentoExpediente.objects.filter(expediente=expediente).values_list("id", flat=True)
    )
    if sorted(ids) != sorted(orden_ids):
        raise ValidationError("La lista debe contener exactamente los documentos del expediente.")
    for i, doc_id in enumerate(orden_ids, start=1):
        DocumentoExpediente.objects.filter(pk=doc_id).update(orden=i)
    actualizar_indice(expediente)
    log_evento(expediente.entity, TipoEventoGD.INDICE, actor, {"expediente_id": expediente.id, "reordenado": True})


# ---------------------------------------------------------------------------
# Retención (TRD vigente al cierre, años calendario) y cierre
# ---------------------------------------------------------------------------


def calcular_elegibilidad(fecha_cierre, gestion_anios: int, central_anios: int):
    """(elegible transferencia primaria, elegible disposición final) con años calendario."""
    fecha_transferencia = fecha_cierre + relativedelta(years=int(gestion_anios or 0))
    fecha_disposicion = fecha_transferencia + relativedelta(years=int(central_anios or 0))
    return fecha_transferencia, fecha_disposicion


def trd_vigente(entity, fecha=None) -> InstrumentoArchivistico | None:
    fecha = fecha or timezone.localdate()
    qs = InstrumentoArchivistico.objects.filter(
        entity=entity, tipo=TipoInstrumento.TRD, estado=EstadoInstrumento.VIGENTE
    )
    for inst in qs.order_by("-vigente_desde", "-vigencia", "-id"):
        if inst.vigente_desde and inst.vigente_desde > fecha:
            continue
        if inst.vigente_hasta and inst.vigente_hasta < fecha:
            continue
        return inst
    return None


def _snapshot_retencion(expediente: Expediente, fecha_cierre):
    trd = trd_vigente(expediente.entity, fecha_cierre)
    serie = expediente.serie
    if trd:
        equivalente = SerieDocumental.objects.filter(
            entity=expediente.entity, instrumento=trd, codigo=serie.codigo
        ).first()
        if equivalente:
            serie = equivalente
    inst = trd or serie.instrumento
    return inst, serie.retencion_gestion_anios, serie.retencion_central_anios, serie.disposicion_final


def validar_cierre(expediente: Expediente) -> list[str]:
    """Lista de incumplimientos que impiden cerrar (vacía = cumple)."""
    errores: list[str] = []
    docs = list(DocumentoExpediente.objects.filter(expediente=expediente).order_by("orden", "id"))
    if not docs:
        errores.append("El expediente no tiene documentos.")
    if expediente.pendiente_clasificacion or not expediente.serie_id:
        errores.append("Falta la clasificación archivística (oficina productora / serie).")
    if not expediente.unidad_id:
        errores.append("Falta la oficina productora.")
    if any(not d.sha256 for d in docs):
        errores.append("Hay documentos sin hash SHA-256 verificable.")
    if [d.orden for d in docs] != list(range(1, len(docs) + 1)):
        errores.append("El orden documental no es consecutivo.")
    from apps.correspondencia.models import ESTADOS_ABIERTOS

    abiertas = [
        c.numero_radicado for c in expediente.comunicaciones.all() if c.estado in ESTADOS_ABIERTOS
    ]
    if abiertas:
        errores.append("Trámites sin finalizar: " + ", ".join(abiertas[:5]))
    for c in expediente.comunicaciones.all():
        pq = getattr(c, "pqrs", None) if hasattr(c, "pqrs") else None
        if pq is not None and pq.estado not in ("respondida", "cerrada"):
            errores.append(f"La PQRS {pq.numero_radicado} no ha sido respondida.")
    return errores


@transaction.atomic
def cerrar_expediente(expediente: Expediente, actor) -> Expediente:
    """Cierra el expediente solo si la actuación terminó y el índice está firmado.

    Sin firma válida del índice queda en 'pendiente_cierre' (no se cierra).
    """
    if expediente.estado == EstadoExpediente.CERRADO:
        return expediente
    errores = validar_cierre(expediente)
    if errores:
        raise ValidationError({"cierre": errores})
    indice = expediente.indices.filter(es_definitivo=True).order_by("-version").first()
    actuales = [_item_indice(d) for d in expediente.documentos.order_by("orden", "id")]
    if not indice or indice.hash_indice != _hash_items(actuales):
        indice = actualizar_indice(expediente, definitivo=True)
        log_evento(expediente.entity, TipoEventoGD.INDICE, actor, {"expediente_id": expediente.id, "definitivo": indice.version})
    if not indice.firmado:
        expediente.estado = EstadoExpediente.PENDIENTE_CIERRE
        expediente.save(update_fields=["estado", "updated_at"])
        log_evento(
            expediente.entity,
            TipoEventoGD.CAMBIO_ESTADO,
            actor,
            {"expediente_id": expediente.id, "estado": EstadoExpediente.PENDIENTE_CIERRE},
        )
        return expediente
    hoy = timezone.localdate()
    inst, g, c, disp = _snapshot_retencion(expediente, hoy)
    elegible_t, elegible_d = calcular_elegibilidad(hoy, g, c)
    expediente.estado = EstadoExpediente.CERRADO
    expediente.fecha_cierre = hoy
    expediente.cerrado_por = actor
    expediente.trd_instrumento = inst
    expediente.retencion_gestion_anios = g
    expediente.retencion_central_anios = c
    expediente.disposicion_final_snapshot = disp
    expediente.fecha_elegibilidad_transferencia = elegible_t
    expediente.fecha_elegibilidad_disposicion = elegible_d
    expediente.save()
    log_evento(
        expediente.entity,
        TipoEventoGD.CAMBIO_ESTADO,
        actor,
        {"expediente_id": expediente.id, "estado": EstadoExpediente.CERRADO},
    )
    return expediente


@transaction.atomic
def incorporar_indice_firmado(
    expediente: Expediente, uploaded_file, firma_referencia: str, actor
) -> Expediente:
    """Incorpora el índice firmado con un mecanismo válido existente (sin firma digital propia)."""
    if expediente.estado != EstadoExpediente.PENDIENTE_CIERRE:
        raise ValidationError("El expediente debe estar pendiente de cierre para incorporar el índice firmado.")
    if not (firma_referencia or "").strip():
        raise ValidationError({"firma_referencia": "Indique el mecanismo de firma utilizado."})
    validate_archivo(uploaded_file.name, uploaded_file.size)
    indice = expediente.indices.filter(es_definitivo=True).order_by("-version").first()
    if not indice:
        raise ValidationError("No existe índice definitivo.")
    content = uploaded_file.read()
    key = documento_b2_key(expediente.entity_id, expediente.id, uploaded_file.name)
    upload_to_b2(key, content, uploaded_file.content_type or "")
    indice.firmado = True
    indice.firma_referencia = firma_referencia.strip()
    indice.b2_key_firmado = key
    indice.nombre_firmado = get_valid_filename(uploaded_file.name)
    indice.firmado_por = actor
    indice.fecha_firma = timezone.now()
    indice.save()
    log_evento(expediente.entity, TipoEventoGD.INDICE, actor, {"expediente_id": expediente.id, "firmado": True})
    expediente.estado = EstadoExpediente.ABIERTO  # permite re-evaluar el cierre
    expediente.save(update_fields=["estado", "updated_at"])
    return cerrar_expediente(expediente, actor)


def candidatos_retencion(expedientes_qs) -> list[dict]:
    """Expedientes cerrados cuya retención se cumplió (no autoriza eliminar nada)."""
    hoy = timezone.localdate()
    out = []
    for exp in expedientes_qs.filter(estado=EstadoExpediente.CERRADO).select_related("serie"):
        if not exp.fecha_cierre:
            continue
        g = exp.retencion_gestion_anios if exp.retencion_gestion_anios is not None else exp.serie.retencion_gestion_anios
        c = exp.retencion_central_anios if exp.retencion_central_anios is not None else exp.serie.retencion_central_anios
        disp = exp.disposicion_final_snapshot or exp.serie.disposicion_final
        et, ed = calcular_elegibilidad(exp.fecha_cierre, g, c)
        if exp.etapa == EtapaExpediente.GESTION and et <= hoy:
            accion = "transferencia_primaria"
        elif exp.etapa == EtapaExpediente.CENTRAL and ed <= hoy:
            accion = "disposicion_final" if disp == DisposicionFinal.E else "transferencia_secundaria"
        else:
            continue
        out.append(
            {
                "id": exp.id,
                "codigo": exp.codigo,
                "titulo": exp.titulo,
                "etapa": exp.etapa,
                "fecha_cierre": exp.fecha_cierre.isoformat(),
                "fecha_elegibilidad_transferencia": et.isoformat(),
                "fecha_elegibilidad_disposicion": ed.isoformat(),
                "retencion_gestion_anios": g,
                "retencion_central_anios": c,
                "disposicion_final": disp,
                "accion_sugerida": accion,
            }
        )
    return out


# ---------------------------------------------------------------------------
# Instrumentos: estados por tipo y versionado de TRD/TVD
# ---------------------------------------------------------------------------

FLUJO_RUSD = [
    EstadoInstrumento.BORRADOR,
    EstadoInstrumento.APROBADO_COMITE,
    EstadoInstrumento.PRESENTADO_CONSEJO,
    EstadoInstrumento.CONVALIDADO,
    EstadoInstrumento.INSCRITO_RUSD,
    EstadoInstrumento.VIGENTE,
]
FLUJO_SIMPLE = [EstadoInstrumento.BORRADOR, EstadoInstrumento.APROBADO_COMITE, EstadoInstrumento.VIGENTE]


def flujo_instrumento(tipo: str) -> list[str]:
    return FLUJO_RUSD if tipo in (TipoInstrumento.TRD, TipoInstrumento.TVD) else FLUJO_SIMPLE


def validar_cambio_estado_instrumento(inst: InstrumentoArchivistico, nuevo: str) -> None:
    flujo = [str(e) for e in flujo_instrumento(inst.tipo)]
    if nuevo == inst.estado:
        return
    if nuevo == EstadoInstrumento.REEMPLAZADO:
        return
    if nuevo not in flujo:
        raise ValidationError({"estado": f"El estado '{nuevo}' no aplica a instrumentos {inst.tipo.upper()}."})
    if inst.estado not in flujo:
        raise ValidationError({"estado": "Estado actual fuera del flujo del instrumento."})
    if flujo.index(nuevo) != flujo.index(inst.estado) + 1:
        raise ValidationError(
            {"estado": f"Transición no permitida: siga el flujo {' → '.join(flujo)}."}
        )
    if nuevo == EstadoInstrumento.APROBADO_COMITE and not (inst.acta_comite or "").strip():
        raise ValidationError({"acta_comite": "Registre el acta del comité."})
    if nuevo == EstadoInstrumento.CONVALIDADO and not inst.fecha_convalidacion:
        raise ValidationError({"fecha_convalidacion": "Registre la fecha de convalidación."})
    if nuevo == EstadoInstrumento.INSCRITO_RUSD and not (inst.codigo_rusd or "").strip():
        raise ValidationError({"codigo_rusd": "Registre el código de inscripción en el RUSD."})


@transaction.atomic
def activar_instrumento_vigente(inst: InstrumentoArchivistico) -> None:
    """Al quedar vigente, la versión previa del mismo tipo se conserva como 'reemplazado'."""
    hoy = timezone.localdate()
    inst.vigente_desde = inst.vigente_desde or hoy
    inst.save(update_fields=["vigente_desde", "updated_at"])
    previos = InstrumentoArchivistico.objects.filter(
        entity=inst.entity, tipo=inst.tipo, estado=EstadoInstrumento.VIGENTE
    ).exclude(pk=inst.pk)
    previos.update(estado=EstadoInstrumento.REEMPLAZADO, vigente_hasta=hoy)


@transaction.atomic
def nueva_version_instrumento(inst: InstrumentoArchivistico, actor) -> InstrumentoArchivistico:
    """Clona el instrumento (y sus series) como nueva versión en borrador; no toca la anterior."""
    if inst.estado == EstadoInstrumento.BORRADOR:
        raise ValidationError("La versión actual ya es un borrador; edítela directamente.")
    versiones = InstrumentoArchivistico.objects.filter(entity=inst.entity, tipo=inst.tipo).count()
    nuevo = InstrumentoArchivistico.objects.create(
        entity=inst.entity,
        tipo=inst.tipo,
        vigencia=timezone.localdate().year,
        version=f"{versiones + 1}.0",
        estado=EstadoInstrumento.BORRADOR,
        titulo=inst.titulo,
        version_anterior=inst,
        created_by=actor,
    )
    mapa: dict[int, SerieDocumental] = {}
    originales = list(inst.series.order_by("es_subserie", "id"))
    for s in originales:
        mapa[s.id] = SerieDocumental.objects.create(
            entity=s.entity,
            unidad=s.unidad,
            instrumento=nuevo,
            parent=None,
            codigo=s.codigo,
            nombre=s.nombre,
            es_subserie=s.es_subserie,
            tipos_documentales=s.tipos_documentales,
            retencion_gestion_anios=s.retencion_gestion_anios,
            retencion_central_anios=s.retencion_central_anios,
            disposicion_final=s.disposicion_final,
            procedimiento=s.procedimiento,
            tecnica_reproduccion=s.tecnica_reproduccion,
            revisar_disposicion=s.revisar_disposicion,
            is_active=s.is_active,
        )
    for s in originales:
        if s.parent_id and s.parent_id in mapa:
            SerieDocumental.objects.filter(pk=mapa[s.id].pk).update(parent=mapa[s.parent_id])
    log_evento(inst.entity, TipoEventoGD.INSTRUMENTO, actor, {"nueva_version": nuevo.id, "de": inst.id})
    return nuevo


# ---------------------------------------------------------------------------
# Transferencias y disposición final (flujo administrativo, sin borrado)
# ---------------------------------------------------------------------------


def validar_transferencia(transferencia: Transferencia) -> list[str]:
    errores: list[str] = []
    hoy = timezone.localdate()
    origen = (
        EtapaExpediente.GESTION
        if transferencia.tipo == TipoTransferencia.PRIMARIA
        else EtapaExpediente.CENTRAL
    )
    if not transferencia.b2_key_acta:
        errores.append("Falta cargar el acta de entrega y recepción.")
    if not (transferencia.entregado_por or "").strip() or not (transferencia.recibido_por or "").strip():
        errores.append("Registre quién entrega y quién recibe.")
    exps = list(transferencia.expedientes.filter(entity=transferencia.entity))
    if not exps:
        errores.append("La transferencia no incluye expedientes.")
    for exp in exps:
        pref = exp.codigo
        if exp.estado != EstadoExpediente.CERRADO:
            errores.append(f"{pref}: no se pueden transferir expedientes abiertos.")
            continue
        if exp.etapa != origen:
            errores.append(f"{pref}: la etapa actual ({exp.etapa}) no corresponde a una transferencia {transferencia.tipo}.")
        elegible = (
            exp.fecha_elegibilidad_transferencia
            if transferencia.tipo == TipoTransferencia.PRIMARIA
            else exp.fecha_elegibilidad_disposicion
        )
        if not elegible or elegible > hoy:
            errores.append(f"{pref}: retención no cumplida.")
        ind = exp.indices.filter(es_definitivo=True, firmado=True).exists()
        if not ind:
            errores.append(f"{pref}: falta el índice electrónico definitivo firmado.")
    return errores


def ejecutar_transferencia(transferencia: Transferencia, actor) -> Transferencia:
    if transferencia.estado == EstadoTransferencia.EJECUTADA:
        return transferencia
    errores = validar_transferencia(transferencia)
    if errores:
        raise ValidationError({"transferencia": errores})
    nueva_etapa = {
        TipoTransferencia.PRIMARIA: EtapaExpediente.CENTRAL,
        TipoTransferencia.SECUNDARIA: EtapaExpediente.HISTORICO,
    }[transferencia.tipo]
    hoy = timezone.localdate()
    with transaction.atomic():
        for exp in transferencia.expedientes.filter(entity=transferencia.entity):
            exp.etapa = nueva_etapa
            if nueva_etapa == EtapaExpediente.CENTRAL:
                exp.fecha_transferencia_central = hoy
            else:
                exp.fecha_transferencia_historico = hoy
            exp.save(update_fields=["etapa", "fecha_transferencia_central", "fecha_transferencia_historico", "updated_at"])
        transferencia.estado = EstadoTransferencia.EJECUTADA
        transferencia.ejecutada_at = timezone.now()
        transferencia.save(update_fields=["estado", "ejecutada_at"])
    log_evento(
        transferencia.entity,
        TipoEventoGD.TRANSFERENCIA,
        actor,
        {"transferencia_id": transferencia.id, "tipo": transferencia.tipo, "etapa": nueva_etapa},
    )
    return transferencia


def validar_expedientes_disposicion(entity, expedientes) -> None:
    hoy = timezone.localdate()
    for exp in expedientes:
        if exp.entity_id != entity.id:
            raise ValidationError("Hay expedientes de otra entidad.")
        if exp.estado != EstadoExpediente.CERRADO or not exp.fecha_elegibilidad_disposicion:
            raise ValidationError(f"{exp.codigo}: debe estar cerrado y con retención calculada.")
        if exp.fecha_elegibilidad_disposicion > hoy:
            raise ValidationError(f"{exp.codigo}: la retención en archivo central no se ha cumplido.")


def _evento_disp(disp, actor, accion: str, **extra):
    log_evento(
        disp.entity, TipoEventoGD.DISPOSICION, actor, {"disposicion_id": disp.id, "accion": accion, **extra}
    )


def publicar_disposicion(disp, inicio, actor):
    from apps.pqrs.models import sumar_dias_habiles

    if disp.disposicion_final != DisposicionFinal.E:
        raise ValidationError("La publicación de 60 días hábiles aplica a la eliminación documental.")
    if not (disp.codigo_rusd or "").strip() or not disp.b2_key_inventario:
        raise ValidationError("Registre la inscripción RUSD y el inventario documental antes de publicar.")
    disp.fecha_publicacion_inicio = inicio
    disp.fecha_publicacion_fin = sumar_dias_habiles(
        timezone.make_aware(timezone.datetime.combine(inicio, timezone.datetime.min.time())), 60
    ).date()
    disp.estado = EstadoDisposicion.PUBLICADA
    disp.save()
    _evento_disp(disp, actor, "publicada", fin=disp.fecha_publicacion_fin.isoformat())
    return disp


def aprobar_disposicion_comite(disp, *, acta: str, fecha, actor):
    if disp.estado == EstadoDisposicion.SUSPENDIDA:
        raise ValidationError("La disposición está suspendida.")
    if disp.disposicion_final == DisposicionFinal.E:
        if disp.estado != EstadoDisposicion.PUBLICADA or not disp.fecha_publicacion_fin:
            raise ValidationError("La eliminación debe publicarse antes de su aprobación.")
        if disp.fecha_publicacion_fin > timezone.localdate():
            raise ValidationError("No ha terminado el periodo de publicación de 60 días hábiles.")
        pendientes = [o for o in disp.observaciones_ciudadanas if not o.get("resuelta")]
        if pendientes:
            raise ValidationError("Hay observaciones ciudadanas sin resolver.")
    if not (acta or "").strip():
        raise ValidationError({"acta": "Registre el acta del Comité Institucional de Gestión y Desempeño."})
    disp.acta_comite = acta.strip()
    disp.fecha_aprobacion_comite = fecha
    disp.estado = EstadoDisposicion.APROBADA_COMITE
    disp.save()
    _evento_disp(disp, actor, "aprobada_comite", acta=disp.acta_comite)
    return disp
