"""Serializers Correspondencia (Acuerdo 001/2024 AGN)."""
from __future__ import annotations

from rest_framework import serializers

from apps.entities.models import Secretaria

from .models import (
    ActuacionRequerida,
    AnulacionRadicado,
    CanalCorrespondencia,
    Correspondencia,
    CorrespondenciaAnexo,
    CorrespondenciaEvento,
    DistribucionCorrespondencia,
    EnvioCorrespondencia,
    EstadoCorrespondencia,
    FormaDocumental,
    MedioEnvio,
    NaturalezaCorrespondencia,
    NecesidadRespuesta,
    NotificacionActo,
    RegistroActoAdministrativo,
    RelacionCorrespondencia,
    SentidoCorrespondencia,
    TipologiaCorrespondencia,
    TipoActo,
    TipoAnexo,
    TipoRelacion,
    TipoTermino,
)
from .services import anexo_url


class CorrespondenciaAnexoSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()
    uploaded_by_nombre = serializers.CharField(
        source="uploaded_by.full_name", read_only=True, default=None
    )

    class Meta:
        model = CorrespondenciaAnexo
        fields = (
            "id",
            "tipo",
            "nombre",
            "content_type",
            "size",
            "url",
            "uploaded_by",
            "uploaded_by_nombre",
            "created_at",
        )
        read_only_fields = fields

    def get_url(self, obj) -> str | None:
        return anexo_url(obj)


class CorrespondenciaEventoSerializer(serializers.ModelSerializer):
    actor_nombre = serializers.CharField(source="actor.full_name", read_only=True, default=None)

    class Meta:
        model = CorrespondenciaEvento
        fields = ("id", "tipo", "detalle", "actor", "actor_nombre", "created_at")
        read_only_fields = fields


class DistribucionSerializer(serializers.ModelSerializer):
    secretaria_nombre = serializers.CharField(source="secretaria.nombre", read_only=True, default=None)
    funcionario_nombre = serializers.CharField(source="funcionario.full_name", read_only=True, default=None)
    distribuido_por_nombre = serializers.CharField(
        source="distribuido_por.full_name", read_only=True, default=None
    )
    recibido_por_nombre = serializers.CharField(source="recibido_por.full_name", read_only=True, default=None)
    tipo_label = serializers.CharField(source="get_tipo_display", read_only=True)

    class Meta:
        model = DistribucionCorrespondencia
        fields = (
            "id",
            "tipo",
            "tipo_label",
            "secretaria",
            "secretaria_nombre",
            "es_principal",
            "funcionario",
            "funcionario_nombre",
            "delegado_de",
            "justificacion",
            "distribuido_por_nombre",
            "fecha_distribucion",
            "recibido_por_nombre",
            "fecha_recepcion",
            "activa",
        )
        read_only_fields = fields


class EnvioSerializer(serializers.ModelSerializer):
    estado_label = serializers.CharField(source="get_estado_display", read_only=True)
    medio_label = serializers.CharField(source="get_medio_display", read_only=True)

    class Meta:
        model = EnvioCorrespondencia
        fields = (
            "id",
            "destinatario_nombre",
            "destinatario_contacto",
            "medio",
            "medio_label",
            "estado",
            "estado_label",
            "fecha_envio",
            "fecha_entrega",
            "evidencia_nombre",
            "observaciones",
            "reenvio_de",
            "created_at",
        )
        read_only_fields = fields


class RelacionSerializer(serializers.ModelSerializer):
    origen_radicado = serializers.CharField(source="origen.numero_radicado", read_only=True)
    destino_radicado = serializers.CharField(source="destino.numero_radicado", read_only=True)
    origen_sentido = serializers.CharField(source="origen.sentido", read_only=True)
    destino_sentido = serializers.CharField(source="destino.sentido", read_only=True)
    tipo_label = serializers.CharField(source="get_tipo_display", read_only=True)

    class Meta:
        model = RelacionCorrespondencia
        fields = (
            "id",
            "origen",
            "origen_radicado",
            "origen_sentido",
            "destino",
            "destino_radicado",
            "destino_sentido",
            "tipo",
            "tipo_label",
            "created_at",
        )
        read_only_fields = fields


class AnulacionSerializer(serializers.ModelSerializer):
    solicitante_nombre = serializers.CharField(source="solicitante.full_name", read_only=True, default=None)
    responsable_nombre = serializers.CharField(source="responsable.full_name", read_only=True, default=None)

    class Meta:
        model = AnulacionRadicado
        fields = (
            "id",
            "numero_radicado",
            "motivo",
            "justificacion",
            "solicitante_nombre",
            "responsable_nombre",
            "fecha",
            "acta_nombre",
        )
        read_only_fields = fields


class CorrespondenciaListSerializer(serializers.ModelSerializer):
    secretaria_nombre = serializers.CharField(source="secretaria.nombre", read_only=True, default=None)
    assigned_to_nombre = serializers.CharField(
        source="assigned_to.full_name", read_only=True, default=None
    )
    sla_status = serializers.SerializerMethodField()
    sentido_label = serializers.CharField(source="get_sentido_display", read_only=True)
    estado_label = serializers.CharField(source="get_estado_display", read_only=True)
    tipologia_label = serializers.CharField(source="get_tipologia_display", read_only=True)
    naturaleza_label = serializers.CharField(source="get_naturaleza_display", read_only=True)
    forma_documental_label = serializers.CharField(source="get_forma_documental_display", read_only=True)
    canal_label = serializers.CharField(source="get_canal_display", read_only=True)
    expediente_codigo = serializers.CharField(source="expediente.codigo", read_only=True, default=None)
    pqrs_id = serializers.SerializerMethodField()
    pqrs_estado = serializers.SerializerMethodField()
    tipo_solicitud = serializers.SerializerMethodField()

    class Meta:
        model = Correspondencia
        fields = (
            "id",
            "numero_radicado",
            "sentido",
            "sentido_label",
            "tipologia",
            "tipologia_label",
            "forma_documental",
            "forma_documental_label",
            "naturaleza",
            "naturaleza_label",
            "requiere_respuesta",
            "tipo_termino",
            "fecha_radicacion",
            "fecha_recepcion",
            "remitente_nombre",
            "destinatario_nombre",
            "asunto",
            "canal",
            "canal_label",
            "secretaria",
            "secretaria_nombre",
            "assigned_to",
            "assigned_to_nombre",
            "estado",
            "estado_label",
            "dias_habiles_respuesta",
            "fecha_vencimiento",
            "sla_status",
            "expediente",
            "expediente_codigo",
            "clasificacion_validada",
            "pqrs_id",
            "pqrs_estado",
            "tipo_solicitud",
            "anonimo",
            "created_at",
        )

    def get_sla_status(self, obj) -> str:
        return obj.sla_status()

    def _pqrs(self, obj):
        try:
            return obj.pqrs
        except Exception:  # noqa: BLE001 (RelatedObjectDoesNotExist)
            return None

    def get_pqrs_id(self, obj):
        pq = self._pqrs(obj)
        return pq.id if pq else None

    def get_pqrs_estado(self, obj):
        pq = self._pqrs(obj)
        return pq.estado if pq else None

    def get_tipo_solicitud(self, obj):
        pq = self._pqrs(obj)
        return pq.tipo_solicitud if pq else None


class CorrespondenciaDetailSerializer(CorrespondenciaListSerializer):
    anexos = CorrespondenciaAnexoSerializer(many=True, read_only=True)
    eventos = CorrespondenciaEventoSerializer(many=True, read_only=True)
    distribuciones = DistribucionSerializer(many=True, read_only=True)
    envios = EnvioSerializer(many=True, read_only=True)
    anulacion = AnulacionSerializer(read_only=True)
    relaciones = serializers.SerializerMethodField()
    historial = serializers.SerializerMethodField()
    dependencias_apoyo = serializers.SerializerMethodField()
    unidad_emisora_nombre = serializers.CharField(source="unidad_emisora.nombre", read_only=True, default=None)
    unidad_receptora_nombre = serializers.CharField(
        source="unidad_receptora.nombre", read_only=True, default=None
    )
    created_by_nombre = serializers.CharField(
        source="created_by.full_name", read_only=True, default=None
    )

    class Meta(CorrespondenciaListSerializer.Meta):
        fields = CorrespondenciaListSerializer.Meta.fields + (
            "remitente_documento",
            "remitente_dependencia",
            "destinatario_documento",
            "destinatario_dependencia",
            "contacto_email",
            "contacto_direccion",
            "descripcion",
            "numero_folios",
            "respuesta_texto",
            "fecha_respuesta",
            "actuaciones_requeridas",
            "justificacion_sin_respuesta",
            "contingencia",
            "contingencia_nota",
            "firmado",
            "firma_referencia",
            "sugerencia_ia",
            "unidad_emisora",
            "unidad_emisora_nombre",
            "unidad_receptora",
            "unidad_receptora_nombre",
            "dependencias_apoyo",
            "created_by",
            "created_by_nombre",
            "updated_at",
            "anexos",
            "eventos",
            "distribuciones",
            "envios",
            "anulacion",
            "relaciones",
            "historial",
        )

    def get_historial(self, obj):
        """Línea de tiempo ÚNICA: eventos del radicado + auditoría PQRS no reflejada en eventos."""
        items = []
        for ev in obj.eventos.all():
            d = ev.detalle or {}
            items.append(
                {
                    "fecha": ev.created_at,
                    "tipo": ev.tipo,
                    "accion": d.get("accion"),
                    "actor": getattr(ev.actor, "full_name", None) or getattr(ev.actor, "email", None),
                    "texto": d.get("justificacion") or "",
                    "detalle": d,
                    "origen": "radicado",
                }
            )
        pq = self._pqrs(obj)
        if pq is not None:
            migrado = any((e.detalle or {}).get("migrado_desde_pqrs") for e in obj.eventos.all())
            for a in pq.auditoria.all():
                if migrado or a.accion in {"edicion", "creacion_ia"}:
                    items.append(
                        {
                            "fecha": a.fecha_asignacion,
                            "tipo": a.accion,
                            "accion": a.accion,
                            "actor": getattr(a.usuario_nuevo or a.usuario_anterior, "full_name", None),
                            "texto": a.justificacion or "",
                            "detalle": {},
                            "origen": "pqrs",
                        }
                    )
        items.sort(key=lambda i: i["fecha"] or 0, reverse=True)
        return items

    def get_dependencias_apoyo(self, obj):
        return [{"id": s.id, "nombre": s.nombre} for s in obj.dependencias_apoyo.all()]

    def get_relaciones(self, obj):
        sal = RelacionSerializer(obj.relaciones_salientes.select_related("origen", "destino"), many=True).data
        ent = RelacionSerializer(obj.relaciones_entrantes.select_related("origen", "destino"), many=True).data
        return {"salientes": sal, "entrantes": ent}


class CorrespondenciaWriteSerializer(serializers.Serializer):
    sentido = serializers.ChoiceField(choices=SentidoCorrespondencia.choices)
    tipologia = serializers.ChoiceField(
        choices=TipologiaCorrespondencia.choices, default=TipologiaCorrespondencia.OFICIO
    )
    forma_documental = serializers.ChoiceField(
        choices=FormaDocumental.choices, required=False, allow_blank=True
    )
    naturaleza = serializers.ChoiceField(
        choices=NaturalezaCorrespondencia.choices, required=False, allow_blank=True
    )
    actuaciones_requeridas = serializers.ListField(
        child=serializers.ChoiceField(choices=ActuacionRequerida.choices), required=False
    )
    requiere_respuesta = serializers.ChoiceField(
        choices=NecesidadRespuesta.choices, default=NecesidadRespuesta.PENDIENTE
    )
    justificacion_sin_respuesta = serializers.CharField(required=False, allow_blank=True)
    tipo_termino = serializers.ChoiceField(choices=TipoTermino.choices, required=False)
    dias_habiles_respuesta = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    fecha_recepcion = serializers.DateTimeField(required=False)
    contingencia = serializers.BooleanField(required=False, default=False)
    contingencia_nota = serializers.CharField(required=False, allow_blank=True)
    anonimo = serializers.BooleanField(required=False, default=False)
    remitente_nombre = serializers.CharField(max_length=250, required=False, allow_blank=True)
    remitente_documento = serializers.CharField(max_length=50, required=False, allow_blank=True)
    remitente_dependencia = serializers.CharField(max_length=250, required=False, allow_blank=True)
    destinatario_nombre = serializers.CharField(max_length=250, required=False, allow_blank=True)
    destinatario_documento = serializers.CharField(max_length=50, required=False, allow_blank=True)
    destinatario_dependencia = serializers.CharField(max_length=250, required=False, allow_blank=True)
    canal = serializers.ChoiceField(choices=CanalCorrespondencia.choices)
    contacto_email = serializers.EmailField(required=False, allow_blank=True)
    contacto_direccion = serializers.CharField(max_length=400, required=False, allow_blank=True)
    asunto = serializers.CharField(max_length=500)
    descripcion = serializers.CharField(required=False, allow_blank=True)
    numero_folios = serializers.IntegerField(min_value=1, default=1)
    secretaria_id = serializers.IntegerField(required=False, allow_null=True)
    assigned_to_id = serializers.IntegerField(required=False, allow_null=True)
    unidad_emisora_id = serializers.IntegerField(required=False, allow_null=True)
    unidad_receptora_id = serializers.IntegerField(required=False, allow_null=True)
    firmado = serializers.BooleanField(required=False, default=False)
    firma_referencia = serializers.CharField(max_length=300, required=False, allow_blank=True)

    def validate(self, attrs):
        if attrs.get("sentido") != SentidoCorrespondencia.SALIDA:
            if not attrs.get("anonimo") and not (attrs.get("remitente_nombre") or "").strip():
                raise serializers.ValidationError({"remitente_nombre": "El remitente es obligatorio."})
        else:
            if not (attrs.get("destinatario_nombre") or "").strip():
                raise serializers.ValidationError({"destinatario_nombre": "El destinatario es obligatorio."})
        if attrs.get("sentido") != SentidoCorrespondencia.ENTRADA and not (attrs.get("destinatario_nombre") or "").strip():
            raise serializers.ValidationError({"destinatario_nombre": "El destinatario es obligatorio."})
        return attrs

    def resolve_secretaria(self, entity):
        sec_id = self.validated_data.get("secretaria_id")
        if not sec_id:
            return None
        sec = Secretaria.objects.filter(pk=sec_id, entity=entity, is_active=True).first()
        if not sec:
            raise serializers.ValidationError({"secretaria_id": "Secretaría inválida."})
        return sec


class RectificarSerializer(serializers.Serializer):
    justificacion = serializers.CharField()
    remitente_nombre = serializers.CharField(max_length=250, required=False)
    remitente_documento = serializers.CharField(max_length=50, required=False, allow_blank=True)
    remitente_dependencia = serializers.CharField(max_length=250, required=False, allow_blank=True)
    destinatario_nombre = serializers.CharField(max_length=250, required=False)
    destinatario_documento = serializers.CharField(max_length=50, required=False, allow_blank=True)
    destinatario_dependencia = serializers.CharField(max_length=250, required=False, allow_blank=True)
    canal = serializers.ChoiceField(choices=CanalCorrespondencia.choices, required=False)
    contacto_email = serializers.EmailField(required=False, allow_blank=True)
    contacto_direccion = serializers.CharField(max_length=400, required=False, allow_blank=True)
    asunto = serializers.CharField(max_length=500, required=False)
    descripcion = serializers.CharField(required=False, allow_blank=True)
    numero_folios = serializers.IntegerField(min_value=1, required=False)
    tipologia = serializers.ChoiceField(choices=TipologiaCorrespondencia.choices, required=False)


class ClasificarSerializer(serializers.Serializer):
    forma_documental = serializers.ChoiceField(choices=FormaDocumental.choices, required=False)
    naturaleza = serializers.ChoiceField(choices=NaturalezaCorrespondencia.choices)
    actuaciones_requeridas = serializers.ListField(
        child=serializers.ChoiceField(choices=ActuacionRequerida.choices), required=False
    )
    requiere_respuesta = serializers.ChoiceField(choices=NecesidadRespuesta.choices)
    justificacion_sin_respuesta = serializers.CharField(required=False, allow_blank=True)


class DistribuirSerializer(serializers.Serializer):
    secretaria_id = serializers.IntegerField()
    apoyo_ids = serializers.ListField(child=serializers.IntegerField(), required=False)
    assigned_to_id = serializers.IntegerField(required=False, allow_null=True)
    justificacion = serializers.CharField(required=False, allow_blank=True)


class DelegarSerializer(serializers.Serializer):
    assigned_to_id = serializers.IntegerField()
    justificacion = serializers.CharField()


class TerminoSerializer(serializers.Serializer):
    tipo_termino = serializers.ChoiceField(choices=TipoTermino.choices)
    dias_habiles_respuesta = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    justificacion = serializers.CharField()


class AsignarSerializer(serializers.Serializer):
    secretaria_id = serializers.IntegerField()
    assigned_to_id = serializers.IntegerField(required=False, allow_null=True)
    justificacion = serializers.CharField(required=False, allow_blank=True)


class CambiarEstadoSerializer(serializers.Serializer):
    estado = serializers.ChoiceField(choices=EstadoCorrespondencia.choices)
    justificacion = serializers.CharField(required=False, allow_blank=True)


class ResponderSerializer(serializers.Serializer):
    respuesta_texto = serializers.CharField()


class AnexoUploadSerializer(serializers.Serializer):
    tipo = serializers.ChoiceField(choices=TipoAnexo.choices, default=TipoAnexo.SOLICITUD)
    file = serializers.FileField()


class AnularSerializer(serializers.Serializer):
    motivo = serializers.CharField(max_length=200)
    justificacion = serializers.CharField()
    acta = serializers.FileField()


class RadicarSalidaSerializer(serializers.Serializer):
    tipo_relacion = serializers.ChoiceField(choices=TipoRelacion.choices, default=TipoRelacion.RESPUESTA_DEFINITIVA)
    asunto = serializers.CharField(max_length=500, required=False)
    descripcion = serializers.CharField(required=False, allow_blank=True)
    canal = serializers.ChoiceField(choices=CanalCorrespondencia.choices, required=False)
    firmado = serializers.BooleanField()
    firma_referencia = serializers.CharField(max_length=300, required=False, allow_blank=True)
    entradas_adicionales = serializers.ListField(child=serializers.IntegerField(), required=False)
    numero_folios = serializers.IntegerField(min_value=1, default=1)


class RelacionarSerializer(serializers.Serializer):
    destino_id = serializers.IntegerField()
    tipo = serializers.ChoiceField(choices=TipoRelacion.choices, default=TipoRelacion.RELACIONADA)


class EnvioRegistrarSerializer(serializers.Serializer):
    medio = serializers.ChoiceField(choices=MedioEnvio.choices)
    observaciones = serializers.CharField(required=False, allow_blank=True)
    evidencia = serializers.FileField(required=False)


class EntregaSerializer(serializers.Serializer):
    entregado = serializers.BooleanField()
    observaciones = serializers.CharField(required=False, allow_blank=True)
    evidencia = serializers.FileField(required=False)


class ExpedienteVincularSerializer(serializers.Serializer):
    expediente_id = serializers.IntegerField(required=False)
    crear_serie_id = serializers.IntegerField(required=False)
    crear_titulo = serializers.CharField(max_length=400, required=False)
    crear_unidad_id = serializers.IntegerField(required=False, allow_null=True)

    def validate(self, attrs):
        if not attrs.get("expediente_id") and not (attrs.get("crear_serie_id") and attrs.get("crear_titulo")):
            raise serializers.ValidationError("Indique un expediente existente o los datos para crear uno.")
        return attrs


class NotificacionActoSerializer(serializers.ModelSerializer):
    class Meta:
        model = NotificacionActo
        fields = ("id", "fecha", "medio", "destinatario", "observaciones", "evidencia_nombre", "correspondencia")
        read_only_fields = fields


class ActoSerializer(serializers.ModelSerializer):
    tipo_label = serializers.CharField(source="get_tipo_display", read_only=True)
    oficina_nombre = serializers.CharField(source="oficina_responsable.nombre", read_only=True, default=None)
    expediente_codigo = serializers.CharField(source="expediente.codigo", read_only=True, default=None)
    radicado_remision = serializers.CharField(
        source="correspondencia.numero_radicado", read_only=True, default=None
    )
    notificaciones = NotificacionActoSerializer(many=True, read_only=True)

    class Meta:
        model = RegistroActoAdministrativo
        fields = (
            "id",
            "tipo",
            "tipo_label",
            "tipo_otro",
            "numero",
            "anio",
            "consecutivo",
            "fecha",
            "oficina_responsable",
            "oficina_nombre",
            "descripcion",
            "documento_nombre",
            "expediente",
            "expediente_codigo",
            "correspondencia",
            "radicado_remision",
            "notificaciones",
            "created_at",
        )
        read_only_fields = (
            "numero",
            "anio",
            "consecutivo",
            "documento_nombre",
            "created_at",
            "notificaciones",
        )


class ActoWriteSerializer(serializers.Serializer):
    tipo = serializers.ChoiceField(choices=TipoActo.choices)
    tipo_otro = serializers.CharField(max_length=60, required=False, allow_blank=True)
    fecha = serializers.DateField(required=False)
    oficina_responsable_id = serializers.IntegerField(required=False, allow_null=True)
    descripcion = serializers.CharField()
    expediente_id = serializers.IntegerField(required=False, allow_null=True)
    correspondencia_id = serializers.IntegerField(required=False, allow_null=True)
    documento = serializers.FileField(required=False)


class NotificacionWriteSerializer(serializers.Serializer):
    medio = serializers.CharField(max_length=60, required=False, allow_blank=True)
    destinatario = serializers.CharField(max_length=250, required=False, allow_blank=True)
    observaciones = serializers.CharField(required=False, allow_blank=True)
    correspondencia_id = serializers.IntegerField(required=False, allow_null=True)
    evidencia = serializers.FileField(required=False)
