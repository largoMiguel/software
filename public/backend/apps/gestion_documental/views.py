"""API — Gestión documental (SGDEA)."""
from __future__ import annotations

from django.contrib.auth import get_user_model
from django.db.models import Count, ProtectedError
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from apps.common.pagination import StandardPageNumberPagination
from apps.common.roles import user_roles
from apps.entities.models import Entity, Secretaria

from .access import (
    ensure_gd_access,
    expedientes_queryset,
    instrumentos_queryset,
    series_queryset,
    user_can_access_expediente,
)
from .export import build_fuid_excel, build_transferencias_excel, build_trd_excel
from .filters import (
    ExpedienteFilterSet,
    FuidFilterSet,
    InstrumentoFilterSet,
    SerieFilterSet,
    TransferenciaFilterSet,
)
from .models import (
    Disposicion,
    DocumentoExpediente,
    Expediente,
    EstadoExpediente,
    EstadoInstrumento,
    EstadoTransferencia,
    FuidRegistro,
    InstrumentoArchivistico,
    PlanTransferenciaAnual,
    SerieDocumental,
    TipoEventoGD,
    Transferencia,
    UnidadAdministrativa,
)
from .serializers import (
    DisposicionSerializer,
    DocumentoExpedienteSerializer,
    ExpedienteDetailSerializer,
    ExpedienteListSerializer,
    ExpedienteWriteSerializer,
    FuidRegistroSerializer,
    IndiceElectronicoSerializer,
    InstrumentoListSerializer,
    PlanTransferenciaSerializer,
    InstrumentoWriteSerializer,
    SerieListSerializer,
    SerieWriteSerializer,
    TransferenciaListSerializer,
    TransferenciaWriteSerializer,
    UnidadAdministrativaSerializer,
)
from .services import (
    activar_instrumento_vigente,
    actualizar_indice,
    aprobar_disposicion_comite,
    candidatos_retencion,
    cerrar_expediente,
    ensure_expediente_modificable,
    ejecutar_transferencia,
    incorporar_indice_firmado,
    nueva_version_instrumento,
    publicar_disposicion,
    reordenar_documentos,
    validar_cambio_estado_instrumento,
    validar_cierre,
    validar_expedientes_disposicion,
    validar_transferencia,
    verificar_integridad,
    importar_series_excel,
    log_evento,
    next_codigo_expediente,
    upload_documento_expediente,
    upload_instrumento_archivo,
)
from .stats import compute_stats

User = get_user_model()


def _entity_for_user(user) -> Entity:
    if not user.entity_id:
        raise PermissionDenied("Usuario sin entidad asignada.")
    return get_object_or_404(Entity, pk=user.entity_id)


def _is_admin(user) -> bool:
    return "admin" in user_roles(user)


def _contratista_only(user) -> bool:
    roles = user_roles(user)
    return "contratista" in roles and "admin" not in roles and "secretario" not in roles


class GdBaseViewSet(viewsets.ModelViewSet):
    permission_classes = (permissions.IsAuthenticated,)
    pagination_class = StandardPageNumberPagination

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.entity = _entity_for_user(request.user)
        ensure_gd_access(request.user, self.entity)


def _guardar_acta(entity_id: int, tipo: str, ref_id: int, uploaded_file) -> tuple[str, str]:
    from django.utils.text import get_valid_filename

    from .services import upload_to_b2
    from .storage_paths import acta_b2_key
    from .validators import validate_archivo

    validate_archivo(uploaded_file.name, uploaded_file.size)
    key = acta_b2_key(entity_id, tipo, ref_id, uploaded_file.name)
    upload_to_b2(key, uploaded_file.read(), uploaded_file.content_type or "")
    return key, get_valid_filename(uploaded_file.name)


def _delete_protegido(view, request, *, admin_only=True, permitido=None):
    """Borrado restringido: solo admin, solo si `permitido(obj)` y sin dependencias."""
    if admin_only and not _is_admin(request.user):
        raise PermissionDenied("Solo administradores pueden eliminar este registro.")
    obj = view.get_object()
    if permitido is not None:
        msg = permitido(obj)
        if msg:
            raise ValidationError(msg)
    try:
        obj.delete()
    except ProtectedError:
        raise ValidationError("El registro tiene información relacionada y no puede eliminarse.")
    return Response(status=status.HTTP_204_NO_CONTENT)


class InstrumentoViewSet(GdBaseViewSet):
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]
    parser_classes = (JSONParser, MultiPartParser, FormParser)

    def get_queryset(self):
        return instrumentos_queryset(self.request.user, self.entity)

    def get_serializer_class(self):
        if self.action in {"create", "partial_update"}:
            return InstrumentoWriteSerializer
        return InstrumentoListSerializer

    def filter_queryset(self, queryset):
        return InstrumentoFilterSet(self.request.query_params, queryset=queryset).qs

    def perform_create(self, serializer):
        if _contratista_only(self.request.user):
            raise PermissionDenied("Los contratistas no pueden crear instrumentos.")
        obj = serializer.save(entity=self.entity, created_by=self.request.user)
        log_evento(self.entity, TipoEventoGD.INSTRUMENTO, self.request.user, {"id": obj.id, "tipo": obj.tipo})

    def perform_update(self, serializer):
        if _contratista_only(self.request.user):
            raise PermissionDenied("Los contratistas no pueden modificar instrumentos.")
        inst = serializer.instance
        nuevo_estado = serializer.validated_data.get("estado", inst.estado)
        if inst.estado != EstadoInstrumento.BORRADOR:
            permitidos = {"estado", "codigo_rusd", "fecha_inscripcion_rusd", "fecha_publicacion",
                          "fecha_convalidacion", "acta_comite", "fecha_aprobacion_comite", "notas"}
            extra = set(serializer.validated_data) - permitidos
            if extra:
                raise ValidationError("Un instrumento aprobado no se modifica; cree una nueva versión.")
        for k, v in serializer.validated_data.items():
            if k != "estado":
                setattr(inst, k, v)
        validar_cambio_estado_instrumento(inst, nuevo_estado)
        obj = serializer.save()
        if obj.estado == EstadoInstrumento.VIGENTE:
            activar_instrumento_vigente(obj)
        log_evento(self.entity, TipoEventoGD.INSTRUMENTO, self.request.user, {"id": obj.id, "estado": obj.estado})

    def destroy(self, request, *args, **kwargs):
        return _delete_protegido(
            self,
            request,
            permitido=lambda o: None
            if o.estado == EstadoInstrumento.BORRADOR and not o.series.exists()
            else "Solo se eliminan instrumentos en borrador y sin series.",
        )

    @action(detail=True, methods=["post"], url_path="nueva-version")
    def nueva_version(self, request, pk=None):
        if _contratista_only(request.user):
            raise PermissionDenied("Sin permiso.")
        nuevo = nueva_version_instrumento(self.get_object(), request.user)
        return Response(InstrumentoListSerializer(nuevo).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="archivo")
    def upload_archivo(self, request, pk=None):
        if _contratista_only(request.user):
            raise PermissionDenied("Los contratistas no pueden subir instrumentos.")
        obj = self.get_object()
        archivo = request.FILES.get("archivo")
        if not archivo:
            raise ValidationError({"archivo": "Archivo requerido."})
        upload_instrumento_archivo(obj, archivo, request.user)
        return Response(InstrumentoListSerializer(obj).data)


class UnidadAdministrativaViewSet(GdBaseViewSet):
    serializer_class = UnidadAdministrativaSerializer
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_queryset(self):
        return UnidadAdministrativa.objects.filter(entity=self.entity).select_related("secretaria")

    def perform_create(self, serializer):
        if _contratista_only(self.request.user):
            raise PermissionDenied("Los contratistas no pueden crear unidades administrativas.")
        serializer.save(entity=self.entity)

    def destroy(self, request, *args, **kwargs):
        return _delete_protegido(
            self,
            request,
            permitido=lambda o: None
            if not (o.series.exists() or o.expedientes.exists() or o.hijas.exists())
            else "La unidad tiene series, expedientes o dependencias asociadas.",
        )


class SerieViewSet(GdBaseViewSet):
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]
    parser_classes = (JSONParser, MultiPartParser, FormParser)

    def get_queryset(self):
        return series_queryset(self.request.user, self.entity)

    def get_serializer_class(self):
        if self.action in {"create", "partial_update"}:
            return SerieWriteSerializer
        return SerieListSerializer

    def filter_queryset(self, queryset):
        return SerieFilterSet(self.request.query_params, queryset=queryset).qs

    def perform_create(self, serializer):
        if _contratista_only(self.request.user):
            raise PermissionDenied("Los contratistas no pueden crear series.")
        serializer.save(entity=self.entity)

    def perform_update(self, serializer):
        ser = serializer.instance
        if ser.instrumento_id and ser.instrumento.estado != EstadoInstrumento.BORRADOR:
            raise ValidationError("La serie pertenece a un instrumento aprobado; cree una nueva versión.")
        serializer.save()

    def destroy(self, request, *args, **kwargs):
        return _delete_protegido(
            self,
            request,
            permitido=lambda o: None
            if (not o.instrumento_id or o.instrumento.estado == EstadoInstrumento.BORRADOR)
            and not o.expedientes.exists()
            else "La serie está en un instrumento aprobado o tiene expedientes.",
        )

    @action(detail=False, methods=["post"], url_path="importar")
    def importar(self, request):
        if not _is_admin(request.user):
            raise PermissionDenied("Solo administradores pueden importar series.")
        archivo = request.FILES.get("archivo")
        if not archivo:
            raise ValidationError({"archivo": "Archivo Excel requerido."})
        instrumento_id = request.data.get("instrumento_id")
        iid = int(instrumento_id) if instrumento_id else None
        result = importar_series_excel(self.entity, archivo, request.user, instrumento_id=iid)
        return Response(result)


class ExpedienteViewSet(GdBaseViewSet):
    # Los expedientes son documentos oficiales de archivo: no se eliminan.
    http_method_names = ["get", "post", "patch", "head", "options"]
    parser_classes = (JSONParser, MultiPartParser, FormParser)

    def get_queryset(self):
        return expedientes_queryset(self.request.user, self.entity).annotate(
            documentos_count=Count("documentos")
        )

    def get_serializer_class(self):
        if self.action == "retrieve":
            return ExpedienteDetailSerializer
        if self.action in {"create", "partial_update"}:
            return ExpedienteWriteSerializer
        return ExpedienteListSerializer

    def filter_queryset(self, queryset):
        return ExpedienteFilterSet(self.request.query_params, queryset=queryset).qs

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        ctx["entity"] = self.entity
        return ctx

    def get_object(self):
        obj = get_object_or_404(self.get_queryset(), pk=self.kwargs["pk"])
        if not user_can_access_expediente(self.request.user, obj):
            raise PermissionDenied("Sin acceso a este expediente.")
        return obj

    def retrieve(self, request, *args, **kwargs):
        obj = (
            Expediente.objects.filter(pk=self.get_object().pk)
            .select_related("serie", "unidad", "secretaria", "responsable")
            .prefetch_related("documentos__uploaded_by")
            .first()
        )
        return Response(ExpedienteDetailSerializer(obj).data)

    def perform_update(self, serializer):
        ensure_expediente_modificable(serializer.instance)
        serializer.save()

    def perform_create(self, serializer):
        data = serializer.validated_data
        codigo = data.get("codigo") or next_codigo_expediente(self.entity.id)
        secretaria = data.get("secretaria")
        if not secretaria and self.request.user.secretaria_id:
            secretaria = Secretaria.objects.filter(pk=self.request.user.secretaria_id).first()
        obj = serializer.save(
            entity=self.entity,
            codigo=codigo,
            secretaria=secretaria,
            created_by=self.request.user,
        )
        log_evento(self.entity, TipoEventoGD.CREACION, self.request.user, {"expediente_id": obj.id})

    @action(detail=True, methods=["post"], url_path="documentos")
    def upload_documento(self, request, pk=None):
        obj = self.get_object()
        ensure_expediente_modificable(obj)  # aplica a TODOS los roles
        archivo = request.FILES.get("archivo")
        if not archivo:
            raise ValidationError({"archivo": "Archivo requerido."})
        doc = upload_documento_expediente(
            obj,
            archivo,
            request.user,
            tipo_documental=request.data.get("tipo_documental", ""),
            folio_inicio=request.data.get("folio_inicio") or None,
            folio_fin=request.data.get("folio_fin") or None,
            fecha_documento=request.data.get("fecha_documento") or None,
        )
        return Response(DocumentoExpedienteSerializer(doc).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="cerrar")
    def cerrar(self, request, pk=None):
        if _contratista_only(request.user):
            raise PermissionDenied("Los contratistas no pueden cerrar expedientes.")
        obj = self.get_object()
        cerrar_expediente(obj, request.user)
        obj.refresh_from_db()
        return Response(ExpedienteDetailSerializer(obj).data)

    @action(detail=True, methods=["get"], url_path="validar-cierre")
    def validar_cierre_action(self, request, pk=None):
        obj = self.get_object()
        errores = validar_cierre(obj)
        return Response({"puede_cerrar": not errores, "errores": errores})

    @action(detail=True, methods=["get"], url_path="indice")
    def indice(self, request, pk=None):
        obj = self.get_object()
        if obj.estado == EstadoExpediente.ABIERTO:
            actualizar_indice(obj)
        return Response(IndiceElectronicoSerializer(obj.indices.all(), many=True).data)

    @action(detail=True, methods=["post"], url_path="firmar-indice")
    def firmar_indice(self, request, pk=None):
        if _contratista_only(request.user):
            raise PermissionDenied("Sin permiso.")
        obj = self.get_object()
        archivo = request.FILES.get("archivo")
        if not archivo:
            raise ValidationError({"archivo": "Adjunte el índice firmado."})
        incorporar_indice_firmado(obj, archivo, request.data.get("firma_referencia", ""), request.user)
        obj.refresh_from_db()
        return Response(ExpedienteDetailSerializer(obj).data)

    @action(detail=True, methods=["get"], url_path="verificar-integridad")
    def verificar_integridad_action(self, request, pk=None):
        return Response(verificar_integridad(self.get_object()))

    @action(detail=True, methods=["post"], url_path="reordenar")
    def reordenar(self, request, pk=None):
        obj = self.get_object()
        reordenar_documentos(obj, [int(i) for i in request.data.get("orden", [])], request.user)
        return Response({"ok": True})


class FuidViewSet(GdBaseViewSet):
    serializer_class = FuidRegistroSerializer
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_queryset(self):
        return FuidRegistro.objects.filter(entity=self.entity).select_related("expediente")

    def filter_queryset(self, queryset):
        return FuidFilterSet(self.request.query_params, queryset=queryset).qs

    def perform_create(self, serializer):
        serializer.save(entity=self.entity)

    def destroy(self, request, *args, **kwargs):
        return _delete_protegido(self, request)

    @action(detail=False, methods=["post"], url_path="generar-desde-expedientes")
    def generar_desde_expedientes(self, request):
        if _contratista_only(request.user):
            raise PermissionDenied("Sin permiso.")
        qs = expedientes_queryset(request.user, self.entity).select_related("serie", "serie__parent")
        created = 0
        for exp in qs:
            if FuidRegistro.objects.filter(entity=self.entity, expediente=exp).exists():
                continue
            serie = exp.serie
            subserie_nombre = ""
            serie_nombre = serie.nombre
            if serie.es_subserie and serie.parent:
                subserie_nombre = serie.nombre
                serie_nombre = serie.parent.nombre
            FuidRegistro.objects.create(
                entity=self.entity,
                expediente=exp,
                codigo=exp.codigo,
                serie_nombre=serie_nombre,
                subserie_nombre=subserie_nombre,
                unidad_documental=exp.titulo,
                fecha_inicial=exp.fecha_extrema_inicial,
                fecha_final=exp.fecha_extrema_final,
                soporte_fisico=exp.soporte in {"fisico", "hibrido"},
                soporte_electronico=exp.soporte in {"electronico", "hibrido"},
                folios=exp.folios,
            )
            created += 1
        return Response({"created": created})


class TransferenciaViewSet(GdBaseViewSet):
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_queryset(self):
        return Transferencia.objects.filter(entity=self.entity).annotate(
            expedientes_count=Count("expedientes")
        )

    def get_serializer_class(self):
        if self.action in {"create", "partial_update"}:
            return TransferenciaWriteSerializer
        return TransferenciaListSerializer

    def filter_queryset(self, queryset):
        return TransferenciaFilterSet(self.request.query_params, queryset=queryset).qs

    def perform_create(self, serializer):
        if not _is_admin(self.request.user) and "secretario" not in user_roles(self.request.user):
            raise PermissionDenied("Sin permiso para crear transferencias.")
        ids = serializer.validated_data.pop("expediente_ids", [])
        obj = serializer.save(entity=self.entity, created_by=self.request.user)
        if ids:
            exps = expedientes_queryset(self.request.user, self.entity).filter(pk__in=ids)
            obj.expedientes.set(exps)

    def perform_update(self, serializer):
        if serializer.instance.estado == EstadoTransferencia.EJECUTADA:
            raise ValidationError("Una transferencia ejecutada no se modifica.")
        ids = serializer.validated_data.pop("expediente_ids", None)
        obj = serializer.save()
        if ids is not None:
            obj.expedientes.set(expedientes_queryset(self.request.user, self.entity).filter(pk__in=ids))

    def destroy(self, request, *args, **kwargs):
        return _delete_protegido(
            self,
            request,
            permitido=lambda o: None
            if o.estado == EstadoTransferencia.BORRADOR
            else "Una transferencia ejecutada no puede eliminarse.",
        )

    @action(detail=True, methods=["get"], url_path="validar")
    def validar(self, request, pk=None):
        errores = validar_transferencia(self.get_object())
        return Response({"puede_ejecutar": not errores, "errores": errores})

    @action(detail=True, methods=["post"], url_path="acta", parser_classes=(MultiPartParser, FormParser))
    def acta_archivo(self, request, pk=None):
        obj = self.get_object()
        if obj.estado == EstadoTransferencia.EJECUTADA:
            raise ValidationError("La transferencia ya fue ejecutada.")
        archivo = request.FILES.get("archivo")
        if not archivo:
            raise ValidationError({"archivo": "Archivo requerido."})
        obj.b2_key_acta, obj.nombre_acta = _guardar_acta(self.entity.id, "transferencia", obj.id, archivo)
        obj.save(update_fields=["b2_key_acta", "nombre_acta"])
        return Response(TransferenciaListSerializer(obj).data)

    @action(detail=True, methods=["post"], url_path="ejecutar")
    def ejecutar(self, request, pk=None):
        if not _is_admin(request.user):
            raise PermissionDenied("Solo administradores pueden ejecutar transferencias.")
        obj = self.get_object()
        if not obj.expedientes.exists():
            raise ValidationError({"expedientes": "Debe incluir al menos un expediente."})
        ejecutar_transferencia(obj, request.user)
        return Response(TransferenciaListSerializer(obj).data)


class DisposicionViewSet(GdBaseViewSet):
    """Flujo administrativo de disposición final. No elimina ni ejecuta nada."""

    serializer_class = DisposicionSerializer
    http_method_names = ["get", "post", "head", "options"]
    parser_classes = (JSONParser, MultiPartParser, FormParser)

    def get_queryset(self):
        return Disposicion.objects.filter(entity=self.entity).prefetch_related("expedientes")

    def _admin(self):
        if not _is_admin(self.request.user):
            raise PermissionDenied("Solo administradores gestionan la disposición final.")

    def perform_create(self, serializer):
        self._admin()
        ids = serializer.validated_data.pop("expediente_ids", [])
        exps = list(expedientes_queryset(self.request.user, self.entity).filter(pk__in=ids))
        if len(exps) != len(set(ids)):
            raise ValidationError({"expediente_ids": "Hay expedientes no disponibles."})
        validar_expedientes_disposicion(self.entity, exps)
        obj = serializer.save(entity=self.entity, created_by=self.request.user)
        obj.expedientes.set(exps)
        log_evento(self.entity, TipoEventoGD.DISPOSICION, self.request.user, {"id": obj.id})

    @action(detail=True, methods=["post"], url_path="inventario")
    def inventario(self, request, pk=None):
        self._admin()
        obj = self.get_object()
        archivo = request.FILES.get("archivo")
        if not archivo:
            raise ValidationError({"archivo": "Archivo requerido."})
        obj.b2_key_inventario, _ = _guardar_acta(self.entity.id, "disposicion-inventario", obj.id, archivo)
        obj.save(update_fields=["b2_key_inventario"])
        return Response(DisposicionSerializer(obj).data)

    @action(detail=True, methods=["post"], url_path="publicar")
    def publicar(self, request, pk=None):
        self._admin()
        obj = self.get_object()
        if request.data.get("codigo_rusd"):
            obj.codigo_rusd = request.data["codigo_rusd"]
        inicio = request.data.get("fecha_inicio") or str(timezone.localdate())
        from datetime import date

        publicar_disposicion(obj, date.fromisoformat(inicio), request.user)
        return Response(DisposicionSerializer(obj).data)

    @action(detail=True, methods=["post"], url_path="observaciones")
    def observaciones(self, request, pk=None):
        self._admin()
        obj = self.get_object()
        if obj.estado not in ("publicada", "suspendida"):
            raise ValidationError("Solo se registran observaciones durante la publicación.")
        lista = list(obj.observaciones_ciudadanas)
        idx = request.data.get("resolver")
        if idx is not None:
            lista[int(idx)]["resuelta"] = True
            lista[int(idx)]["respuesta"] = request.data.get("respuesta", "")
        else:
            lista.append(
                {
                    "fecha": str(timezone.localdate()),
                    "autor": request.data.get("autor", ""),
                    "texto": request.data.get("texto", ""),
                    "resuelta": False,
                }
            )
        obj.observaciones_ciudadanas = lista
        obj.save(update_fields=["observaciones_ciudadanas"])
        return Response(DisposicionSerializer(obj).data)

    @action(detail=True, methods=["post"], url_path="conceptos")
    def conceptos(self, request, pk=None):
        self._admin()
        obj = self.get_object()
        obj.conceptos_tecnicos = list(obj.conceptos_tecnicos) + [
            {
                "fecha": str(timezone.localdate()),
                "entidad": request.data.get("entidad", ""),
                "texto": request.data.get("texto", ""),
            }
        ]
        obj.save(update_fields=["conceptos_tecnicos"])
        return Response(DisposicionSerializer(obj).data)

    @action(detail=True, methods=["post"], url_path="suspender")
    def suspender(self, request, pk=None):
        self._admin()
        obj = self.get_object()
        motivo = (request.data.get("motivo") or "").strip()
        if not motivo:
            raise ValidationError({"motivo": "Indique el motivo de la suspensión."})
        obj.estado = "suspendida"
        obj.suspendida_motivo = motivo
        obj.save(update_fields=["estado", "suspendida_motivo"])
        return Response(DisposicionSerializer(obj).data)

    @action(detail=True, methods=["post"], url_path="aprobar-comite")
    def aprobar_comite(self, request, pk=None):
        self._admin()
        obj = self.get_object()
        from datetime import date

        fecha = request.data.get("fecha") or str(timezone.localdate())
        aprobar_disposicion_comite(
            obj, acta=request.data.get("acta", ""), fecha=date.fromisoformat(fecha), actor=request.user
        )
        return Response(DisposicionSerializer(obj).data)

    @action(detail=True, methods=["post"], url_path="acta-firmada")
    def acta_firmada(self, request, pk=None):
        self._admin()
        obj = self.get_object()
        if obj.estado != "aprobada_comite":
            raise ValidationError("El acta firmada se incorpora tras la aprobación del Comité.")
        archivo = request.FILES.get("archivo")
        if not archivo:
            raise ValidationError({"archivo": "Archivo requerido."})
        obj.b2_key_acta_firmada, nombre = _guardar_acta(self.entity.id, "disposicion-acta", obj.id, archivo)
        obj.b2_key_acta = obj.b2_key_acta_firmada
        obj.estado = "acta_firmada"
        obj.evidencias = list(obj.evidencias) + [
            {"tipo": "acta_firmada", "nombre": nombre, "fecha": str(timezone.localdate())}
        ]
        obj.save()
        return Response(DisposicionSerializer(obj).data)


class PlanTransferenciaViewSet(GdBaseViewSet):
    serializer_class = PlanTransferenciaSerializer
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_queryset(self):
        return PlanTransferenciaAnual.objects.filter(entity=self.entity)

    def perform_create(self, serializer):
        if _contratista_only(self.request.user):
            raise PermissionDenied("Sin permiso.")
        ids = serializer.validated_data.pop("expediente_ids", [])
        obj = serializer.save(entity=self.entity, created_by=self.request.user)
        obj.expedientes.set(expedientes_queryset(self.request.user, self.entity).filter(pk__in=ids))

    def perform_update(self, serializer):
        ids = serializer.validated_data.pop("expediente_ids", None)
        obj = serializer.save()
        if ids is not None:
            obj.expedientes.set(expedientes_queryset(self.request.user, self.entity).filter(pk__in=ids))


class GestionDocumentalStatsViewSet(viewsets.ViewSet):
    permission_classes = (permissions.IsAuthenticated,)

    def list(self, request):
        entity = _entity_for_user(request.user)
        ensure_gd_access(request.user, entity)
        return Response(compute_stats(entity))


class GestionDocumentalExportViewSet(viewsets.ViewSet):
    permission_classes = (permissions.IsAuthenticated,)

    def list(self, request):
        entity = _entity_for_user(request.user)
        ensure_gd_access(request.user, entity)
        tipo = request.query_params.get("tipo", "fuid")
        if tipo == "trd":
            buf, filename = build_trd_excel(entity)
        elif tipo == "transferencias":
            buf, filename = build_transferencias_excel(entity)
        else:
            buf, filename = build_fuid_excel(entity)
        resp = HttpResponse(
            buf.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        resp["Content-Disposition"] = f'attachment; filename="{filename}"'
        return resp

    @action(detail=False, methods=["get"], url_path="candidatos-disposicion")
    def candidatos_disposicion(self, request):
        entity = _entity_for_user(request.user)
        ensure_gd_access(request.user, entity)
        candidatos = candidatos_retencion(expedientes_queryset(request.user, entity))
        return Response({"candidatos": candidatos, "total": len(candidatos)})
