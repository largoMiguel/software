"""API Correspondencia — Ventanilla Única, radicación central, distribución y salidas."""
from __future__ import annotations

from django.contrib.auth import get_user_model
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from apps.common.pagination import StandardPageNumberPagination
from apps.common.roles import user_roles
from apps.entities.models import Entity, Secretaria
from apps.gestion_documental.models import Expediente, SerieDocumental, UnidadAdministrativa

from .access import correspondencia_queryset, ensure_correspondencia_access, user_can_access_correspondencia
from .export import build_excel, build_pdf
from .filters import CorrespondenciaFilterSet
from .models import (
    Correspondencia,
    CorrespondenciaAnexo,
    EnvioCorrespondencia,
    EstadoCorrespondencia,
    RegistroActoAdministrativo,
    SentidoCorrespondencia,
    TipoAnexo,
)
from .serializers import (
    ActoSerializer,
    ActoWriteSerializer,
    AnexoUploadSerializer,
    AnularSerializer,
    AsignarSerializer,
    CambiarEstadoSerializer,
    ClasificarSerializer,
    CorrespondenciaAnexoSerializer,
    CorrespondenciaDetailSerializer,
    CorrespondenciaListSerializer,
    CorrespondenciaWriteSerializer,
    DelegarSerializer,
    DistribuirSerializer,
    EntregaSerializer,
    EnvioRegistrarSerializer,
    EnvioSerializer,
    ExpedienteVincularSerializer,
    NotificacionActoSerializer,
    NotificacionWriteSerializer,
    RadicarSalidaSerializer,
    RectificarSerializer,
    RelacionarSerializer,
    ResponderSerializer,
    TerminoSerializer,
)
from . import services as svc

User = get_user_model()


def _contratista_only(user) -> bool:
    """True si no es admin/secretario (contratista o ciudadano): acciones de operación vedadas."""
    return not ({"admin", "secretario"} & user_roles(user))


def _solo_lectura(user) -> bool:
    """El ciudadano solo consulta sus propias solicitudes (list/retrieve)."""
    roles = user_roles(user)
    return "ciudadano" in roles and not ({"admin", "secretario", "contratista"} & roles)


def _is_admin(user) -> bool:
    return "admin" in user_roles(user)


def _entity_for_user(user) -> Entity:
    if not user.entity_id:
        raise PermissionDenied("Usuario sin entidad asignada.")
    return get_object_or_404(Entity, pk=user.entity_id)


def _detail(pk):
    return CorrespondenciaDetailSerializer(
        Correspondencia.objects.filter(pk=pk)
        .select_related("secretaria", "assigned_to", "created_by", "expediente", "unidad_emisora", "unidad_receptora")
        .prefetch_related(
            "anexos", "eventos__actor", "distribuciones", "envios", "dependencias_apoyo", "pqrs__auditoria__usuario_nuevo", "pqrs__auditoria__usuario_anterior"
        )
        .first()
    ).data


class CorrespondenciaViewSet(viewsets.ModelViewSet):
    permission_classes = (permissions.IsAuthenticated,)
    pagination_class = StandardPageNumberPagination
    parser_classes = (JSONParser, MultiPartParser, FormParser)
    # Los radicados oficiales NO se eliminan (Acuerdo 001/2024 art. 4.2.3): se anulan.
    http_method_names = ["get", "post", "patch", "head", "options"]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        entity = _entity_for_user(request.user)
        ensure_correspondencia_access(request.user, entity)
        if _solo_lectura(request.user) and getattr(self, "action", None) not in {"list", "retrieve"}:
            raise PermissionDenied("Solo puede consultar sus solicitudes.")
        self.entity = entity

    def get_queryset(self):
        return correspondencia_queryset(self.request.user, self.entity)

    def filter_queryset(self, queryset):
        qs = CorrespondenciaFilterSet(self.request.query_params, queryset=queryset).qs
        if str(self.request.query_params.get("mis", "")).lower() in {"1", "true"}:
            from django.db.models import Q

            qs = qs.filter(
                Q(assigned_to_id=self.request.user.id)
                | Q(distribuciones__funcionario_id=self.request.user.id)
            ).distinct()
        return qs

    def get_serializer_class(self):
        if self.action == "retrieve":
            return CorrespondenciaDetailSerializer
        if self.action in {"create", "partial_update"}:
            return CorrespondenciaWriteSerializer
        return CorrespondenciaListSerializer

    def get_object(self):
        obj = get_object_or_404(self.get_queryset(), pk=self.kwargs["pk"])
        if not user_can_access_correspondencia(self.request.user, obj):
            raise PermissionDenied("Sin acceso a este radicado.")
        return obj

    def _no_contratista(self, msg="Los contratistas no pueden realizar esta acción."):
        if _contratista_only(self.request.user):
            raise PermissionDenied(msg)

    # ------------------------------------------------------------------ CRUD
    def list(self, request, *args, **kwargs):
        qs = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(qs)
        return self.get_paginated_response(CorrespondenciaListSerializer(page, many=True).data)

    def retrieve(self, request, *args, **kwargs):
        obj = self.get_object()
        return Response(_detail(obj.pk))

    def _resolver_actores(self, ser):
        secretaria = ser.resolve_secretaria(self.entity)
        roles = user_roles(self.request.user)
        if secretaria and "secretario" in roles and "admin" not in roles:
            if not self.request.user.secretaria_id or secretaria.id != self.request.user.secretaria_id:
                raise PermissionDenied("Solo puede radicar en su secretaría.")
        assigned_to = None
        aid = ser.validated_data.get("assigned_to_id")
        if aid:
            assigned_to = User.objects.filter(pk=aid, entity=self.entity, is_active=True).first()
            if not assigned_to:
                raise ValidationError({"assigned_to_id": "Usuario inválido."})
        unidades = {}
        for campo in ("unidad_emisora", "unidad_receptora"):
            uid = ser.validated_data.get(f"{campo}_id")
            unidades[campo] = None
            if uid:
                u = UnidadAdministrativa.objects.filter(pk=uid, entity=self.entity, is_active=True).first()
                if not u:
                    raise ValidationError({f"{campo}_id": "Dependencia inválida."})
                unidades[campo] = u
        return secretaria, assigned_to, unidades

    def create(self, request, *args, **kwargs):
        self._no_contratista("Los contratistas no pueden radicar correspondencia.")
        ser = CorrespondenciaWriteSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        secretaria, assigned_to, unidades = self._resolver_actores(ser)
        data = {**ser.validated_data, "secretaria": secretaria, "assigned_to": assigned_to, **unidades}
        for k in ("secretaria_id", "assigned_to_id", "unidad_emisora_id", "unidad_receptora_id"):
            data.pop(k, None)
        files = request.FILES.getlist("archivos") or request.FILES.getlist("archivos[]")
        with transaction.atomic():
            obj = svc.radicar_comunicacion(entity=self.entity, user=request.user, data=data)
            if files:
                tipo = TipoAnexo.RESPUESTA if obj.sentido == SentidoCorrespondencia.SALIDA else TipoAnexo.SOLICITUD
                svc.attach_anexos_from_uploads(obj, files, request.user, tipo=tipo)
            if obj.sentido == SentidoCorrespondencia.SALIDA:
                svc.EnvioCorrespondencia.objects.create(
                    correspondencia=obj,
                    destinatario_nombre=obj.destinatario_nombre,
                    destinatario_contacto=obj.contacto_email or obj.contacto_direccion,
                    registrado_por=request.user,
                )
        return Response(_detail(obj.pk), status=status.HTTP_201_CREATED)

    def partial_update(self, request, *args, **kwargs):
        """Rectificación de metadatos con justificación. Número y sentido son inmutables."""
        self._no_contratista("Los contratistas no pueden rectificar radicados.")
        obj = self.get_object()
        ser = RectificarSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        datos = dict(ser.validated_data)
        justificacion = datos.pop("justificacion")
        for prohibido in ("sentido", "numero_radicado"):
            if prohibido in request.data and str(request.data[prohibido]) != str(getattr(obj, prohibido)):
                raise ValidationError({prohibido: "Este dato del radicado no puede modificarse."})
        svc.rectificar(obj, datos, justificacion, request.user)
        return Response(_detail(obj.pk))

    # ------------------------------------------------------------ Estadísticas
    @action(detail=False, methods=["get"])
    def stats(self, request):
        params = request.query_params.copy()
        params["incluir_anuladas"] = "1"
        qs = CorrespondenciaFilterSet(params, queryset=self.get_queryset()).qs
        return Response(svc.compute_stats(qs))

    # ---------------------------------------------------- Clasificación / flujo
    @action(detail=True, methods=["post"])
    def clasificar(self, request, pk=None):
        self._no_contratista()
        obj = self.get_object()
        ser = ClasificarSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        svc.clasificar(obj, ser.validated_data, request.user)
        return Response(_detail(obj.pk))

    @action(detail=True, methods=["post"], url_path="validar-clasificacion")
    def validar_clasificacion(self, request, pk=None):
        """El responsable valida la clasificación sugerida por la IA."""
        self._no_contratista()
        obj = self.get_object()
        if not obj.naturaleza:
            raise ValidationError("Clasifique la comunicación antes de validarla.")
        obj.clasificacion_validada = True
        obj.save(update_fields=["clasificacion_validada", "updated_at"])
        svc.log_evento(obj, "clasificacion", request.user, {"validada": True})
        return Response(_detail(obj.pk))

    @action(detail=True, methods=["post"])
    def termino(self, request, pk=None):
        self._no_contratista()
        obj = self.get_object()
        ser = TerminoSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        svc.cambiar_termino(
            obj,
            tipo_termino=d["tipo_termino"],
            dias=d.get("dias_habiles_respuesta"),
            justificacion=d["justificacion"],
            actor=request.user,
        )
        return Response(_detail(obj.pk))

    # --------------------------------------------------------- Distribución
    def _secretaria_valida(self, sec_id) -> Secretaria:
        sec = Secretaria.objects.filter(pk=sec_id, entity=self.entity, is_active=True).first()
        if not sec:
            raise ValidationError({"secretaria_id": "Secretaría inválida."})
        roles = user_roles(self.request.user)
        if "secretario" in roles and "admin" not in roles:
            if sec.id != self.request.user.secretaria_id:
                # Un secretario puede trasladar a otra dependencia solo con justificación (se valida en el servicio)
                pass
        return sec

    def _usuario(self, uid):
        if not uid:
            return None
        u = User.objects.filter(pk=uid, entity=self.entity, is_active=True).first()
        if not u:
            raise ValidationError({"assigned_to_id": "Usuario inválido."})
        return u

    @action(detail=True, methods=["post"])
    def distribuir(self, request, pk=None):
        self._no_contratista("Los contratistas no pueden distribuir correspondencia.")
        obj = self.get_object()
        ser = DistribuirSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        apoyo = list(
            Secretaria.objects.filter(pk__in=d.get("apoyo_ids", []), entity=self.entity, is_active=True)
        ) if "apoyo_ids" in d else None
        svc.distribuir(
            obj,
            principal=self._secretaria_valida(d["secretaria_id"]),
            apoyo=apoyo,
            funcionario=self._usuario(d.get("assigned_to_id")),
            actor=request.user,
            justificacion=d.get("justificacion", ""),
        )
        return Response(_detail(obj.pk))

    @action(detail=True, methods=["post"])
    def asignar(self, request, pk=None):
        self._no_contratista("Los contratistas no pueden reasignar correspondencia.")
        obj = self.get_object()
        ser = AsignarSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        sec = self._secretaria_valida(d["secretaria_id"])
        roles = user_roles(request.user)
        if "secretario" in roles and "admin" not in roles and sec.id != request.user.secretaria_id:
            raise PermissionDenied("Solo puede asignar dentro de su secretaría.")
        svc.asignar(
            obj,
            secretaria=sec,
            assigned_to=self._usuario(d.get("assigned_to_id")),
            actor=request.user,
            justificacion=d.get("justificacion", ""),
        )
        return Response(_detail(obj.pk))

    @action(detail=True, methods=["post"])
    def delegar(self, request, pk=None):
        self._no_contratista()
        obj = self.get_object()
        ser = DelegarSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        svc.delegar(
            obj,
            funcionario=self._usuario(ser.validated_data["assigned_to_id"]),
            actor=request.user,
            justificacion=ser.validated_data["justificacion"],
        )
        return Response(_detail(obj.pk))

    @action(detail=True, methods=["post"])
    def recibir(self, request, pk=None):
        obj = self.get_object()
        svc.recibir(obj, request.user, es_admin=_is_admin(request.user))
        return Response(_detail(obj.pk))

    # --------------------------------------------------------------- Estados
    @action(detail=True, methods=["post"], url_path="cambiar-estado")
    def cambiar_estado_action(self, request, pk=None):
        obj = self.get_object()
        ser = CambiarEstadoSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        svc.cambiar_estado(obj, ser.validated_data["estado"], request.user, ser.validated_data.get("justificacion", ""))
        return Response(_detail(obj.pk))

    @action(detail=True, methods=["post"])
    def responder(self, request, pk=None):
        obj = self.get_object()
        ser = ResponderSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        svc.responder(obj, ser.validated_data["respuesta_texto"], request.user)
        return Response(_detail(obj.pk))

    @action(detail=True, methods=["post"], url_path="cerrar")
    def cerrar(self, request, pk=None):
        obj = self.get_object()
        svc.cambiar_estado(obj, EstadoCorrespondencia.FINALIZADA, request.user)
        return Response(_detail(obj.pk))

    # ---------------------------------------------------------------- Anexos
    @action(detail=True, methods=["get", "post"], parser_classes=(MultiPartParser, FormParser))
    def anexos(self, request, pk=None):
        obj = self.get_object()
        if request.method == "GET":
            return Response(CorrespondenciaAnexoSerializer(obj.anexos.all(), many=True).data)
        ser = AnexoUploadSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        anexo = svc.upload_anexo(
            obj,
            uploaded_file=ser.validated_data["file"],
            tipo=ser.validated_data["tipo"],
            uploaded_by=request.user,
        )
        return Response(CorrespondenciaAnexoSerializer(anexo).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["delete"], url_path=r"anexos/(?P<anexo_id>\d+)")
    def eliminar_anexo(self, request, pk=None, anexo_id=None):
        obj = self.get_object()
        anexo = get_object_or_404(CorrespondenciaAnexo, pk=anexo_id, correspondencia=obj)
        svc.delete_anexo(anexo, request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)

    # ---------------------------------------------------------- Salida / envío
    @action(detail=True, methods=["post"], url_path="radicar-salida", parser_classes=(JSONParser, MultiPartParser, FormParser))
    def radicar_salida(self, request, pk=None):
        self._no_contratista()
        entrada = self.get_object()
        if entrada.sentido == SentidoCorrespondencia.SALIDA:
            raise ValidationError("Solo se responde una comunicación recibida o interna.")
        ser = RadicarSalidaSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        adicionales = list(
            self.get_queryset().filter(pk__in=d.get("entradas_adicionales", [])).exclude(pk=entrada.pk)
        )
        data = {
            "canal": d.get("canal") or entrada.canal,
            "firmado": d["firmado"],
            "firma_referencia": d.get("firma_referencia", ""),
            "numero_folios": d.get("numero_folios", 1),
            "descripcion": d.get("descripcion", ""),
            "secretaria": entrada.secretaria,
            "requiere_respuesta": "no",
            "justificacion_sin_respuesta": "Salida oficial (respuesta)",
        }
        if d.get("asunto"):
            data["asunto"] = d["asunto"]
        files = request.FILES.getlist("archivos") or request.FILES.getlist("archivos[]")
        with transaction.atomic():
            salida = svc.radicar_salida(
                entrada,
                entity=self.entity,
                user=request.user,
                data=data,
                tipo_relacion=d["tipo_relacion"],
                entradas_adicionales=adicionales,
            )
            if files:
                svc.attach_anexos_from_uploads(salida, files, request.user, tipo=TipoAnexo.RESPUESTA)
        return Response(_detail(salida.pk), status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def relacionar(self, request, pk=None):
        self._no_contratista()
        obj = self.get_object()
        ser = RelacionarSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        destino = get_object_or_404(self.get_queryset(), pk=ser.validated_data["destino_id"])
        svc.relacionar(obj, destino, ser.validated_data["tipo"], request.user)
        return Response(_detail(obj.pk))

    def _envio(self, obj, envio_id) -> EnvioCorrespondencia:
        return get_object_or_404(EnvioCorrespondencia, pk=envio_id, correspondencia=obj)

    @action(detail=True, methods=["post"], url_path=r"envios/(?P<envio_id>\d+)/registrar", parser_classes=(MultiPartParser, FormParser, JSONParser))
    def registrar_envio(self, request, pk=None, envio_id=None):
        self._no_contratista()
        obj = self.get_object()
        ser = EnvioRegistrarSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        svc.registrar_envio(
            self._envio(obj, envio_id),
            medio=d["medio"],
            actor=request.user,
            evidencia=d.get("evidencia"),
            observaciones=d.get("observaciones", ""),
        )
        return Response(_detail(obj.pk))

    @action(detail=True, methods=["post"], url_path=r"envios/(?P<envio_id>\d+)/entrega", parser_classes=(MultiPartParser, FormParser, JSONParser))
    def registrar_entrega(self, request, pk=None, envio_id=None):
        self._no_contratista()
        obj = self.get_object()
        ser = EntregaSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        svc.registrar_entrega(
            self._envio(obj, envio_id),
            entregado=d["entregado"],
            actor=request.user,
            evidencia=d.get("evidencia"),
            observaciones=d.get("observaciones", ""),
        )
        return Response(_detail(obj.pk))

    @action(detail=True, methods=["post"], url_path=r"envios/(?P<envio_id>\d+)/reenviar")
    def reenviar(self, request, pk=None, envio_id=None):
        self._no_contratista()
        obj = self.get_object()
        nuevo = svc.reenviar(
            self._envio(obj, envio_id), request.user,
            destinatario_contacto=request.data.get("destinatario_contacto", ""),
        )
        return Response(EnvioSerializer(nuevo).data, status=status.HTTP_201_CREATED)

    # --------------------------------------------------------------- Anulación
    @action(detail=True, methods=["post"], parser_classes=(MultiPartParser, FormParser))
    def anular(self, request, pk=None):
        if not _is_admin(request.user):
            raise PermissionDenied("Solo administradores pueden anular radicados.")
        obj = self.get_object()
        ser = AnularSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        svc.anular(
            obj,
            motivo=d["motivo"],
            justificacion=d["justificacion"],
            actor=request.user,
            acta_file=d["acta"],
        )
        return Response(_detail(obj.pk))

    # -------------------------------------------------------------- Expediente
    @action(detail=True, methods=["post"])
    def expediente(self, request, pk=None):
        """Vincula a un expediente existente o crea uno nuevo (nunca automático)."""
        self._no_contratista()
        from apps.gestion_documental.services import next_codigo_expediente

        obj = self.get_object()
        ser = ExpedienteVincularSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        if d.get("expediente_id"):
            exp = get_object_or_404(Expediente, pk=d["expediente_id"], entity=self.entity)
        else:
            serie = get_object_or_404(SerieDocumental, pk=d["crear_serie_id"], entity=self.entity)
            unidad = None
            if d.get("crear_unidad_id"):
                unidad = get_object_or_404(UnidadAdministrativa, pk=d["crear_unidad_id"], entity=self.entity)
            exp = Expediente.objects.create(
                entity=self.entity,
                codigo=next_codigo_expediente(self.entity.id),
                titulo=d["crear_titulo"],
                serie=serie,
                unidad=unidad,
                secretaria=obj.secretaria,
                responsable=request.user,
                fecha_apertura=obj.fecha_radicacion.date(),
                pendiente_clasificacion=unidad is None,
                created_by=request.user,
            )
        svc.vincular_expediente(obj, exp, request.user)
        return Response(_detail(obj.pk))

    # ------------------------------------------------------------------ Export
    @action(detail=False, methods=["get"])
    def export(self, request):
        qs = self.filter_queryset(self.get_queryset())[:5000]
        fmt = (request.query_params.get("format") or "xlsx").lower()
        if fmt == "pdf":
            response = HttpResponse(build_pdf(qs), content_type="application/pdf")
            response["Content-Disposition"] = 'attachment; filename="correspondencia.pdf"'
            return response
        response = HttpResponse(
            build_excel(qs),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Content-Disposition"] = 'attachment; filename="correspondencia.xlsx"'
        return response


class ActoAdministrativoViewSet(viewsets.ModelViewSet):
    """Registro de actos administrativos (decretos, resoluciones). Sin edición ni borrado."""

    permission_classes = (permissions.IsAuthenticated,)
    pagination_class = StandardPageNumberPagination
    parser_classes = (JSONParser, MultiPartParser, FormParser)
    http_method_names = ["get", "post", "head", "options"]
    serializer_class = ActoSerializer

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.entity = _entity_for_user(request.user)
        ensure_correspondencia_access(request.user, self.entity)
        if _solo_lectura(request.user):
            raise PermissionDenied("Sin acceso a actos administrativos.")

    def get_queryset(self):
        qs = (
            RegistroActoAdministrativo.objects.filter(entity=self.entity)
            .select_related("oficina_responsable", "expediente", "correspondencia")
            .prefetch_related("notificaciones")
        )
        tipo = self.request.query_params.get("tipo")
        if tipo:
            qs = qs.filter(tipo=tipo)
        anio = self.request.query_params.get("anio")
        if anio:
            qs = qs.filter(anio=anio)
        return qs

    def create(self, request, *args, **kwargs):
        if _contratista_only(request.user):
            raise PermissionDenied("Los contratistas no pueden registrar actos administrativos.")
        ser = ActoWriteSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = dict(ser.validated_data)
        documento = d.pop("documento", None)
        oficina = None
        if d.pop("oficina_responsable_id", None) or False:
            pass
        oid = ser.validated_data.get("oficina_responsable_id")
        if oid:
            oficina = get_object_or_404(Secretaria, pk=oid, entity=self.entity)
        expediente = None
        if ser.validated_data.get("expediente_id"):
            expediente = get_object_or_404(Expediente, pk=ser.validated_data["expediente_id"], entity=self.entity)
        corr = None
        if ser.validated_data.get("correspondencia_id"):
            corr = get_object_or_404(
                correspondencia_queryset(request.user, self.entity), pk=ser.validated_data["correspondencia_id"]
            )
        d.pop("expediente_id", None)
        d.pop("correspondencia_id", None)
        d.update({"oficina_responsable": oficina, "expediente": expediente, "correspondencia": corr})
        acto = svc.crear_acto(entity=self.entity, user=request.user, data=d, documento=documento)
        return Response(ActoSerializer(acto).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], parser_classes=(MultiPartParser, FormParser, JSONParser))
    def notificar(self, request, pk=None):
        acto = self.get_object()
        ser = NotificacionWriteSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = dict(ser.validated_data)
        evidencia = d.pop("evidencia", None)
        cid = d.pop("correspondencia_id", None)
        d["correspondencia"] = (
            get_object_or_404(correspondencia_queryset(request.user, self.entity), pk=cid) if cid else None
        )
        n = svc.notificar_acto(acto, actor=request.user, data=d, evidencia=evidencia)
        return Response(NotificacionActoSerializer(n).data, status=status.HTTP_201_CREATED)
