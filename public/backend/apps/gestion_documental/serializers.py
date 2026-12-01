"""Serializers — Gestión documental."""
from __future__ import annotations

from rest_framework import serializers

from apps.entities.models import Secretaria

from .models import (
    Disposicion,
    DocumentoExpediente,
    Expediente,
    FuidRegistro,
    IndiceElectronico,
    InstrumentoArchivistico,
    PlanTransferenciaAnual,
    SerieDocumental,
    Transferencia,
    UnidadAdministrativa,
)
from .services import archivo_url


class InstrumentoListSerializer(serializers.ModelSerializer):
    tipo_label = serializers.CharField(source="get_tipo_display", read_only=True)
    estado_label = serializers.CharField(source="get_estado_display", read_only=True)
    archivo_url = serializers.SerializerMethodField()

    class Meta:
        model = InstrumentoArchivistico
        fields = (
            "id",
            "tipo",
            "tipo_label",
            "vigencia",
            "version",
            "estado",
            "estado_label",
            "titulo",
            "codigo_rusd",
            "nombre_archivo",
            "archivo_url",
            "size",
            "fecha_convalidacion",
            "acta_comite",
            "fecha_aprobacion_comite",
            "fecha_inscripcion_rusd",
            "fecha_publicacion",
            "version_anterior",
            "vigente_desde",
            "vigente_hasta",
            "notas",
            "updated_at",
        )

    def get_archivo_url(self, obj) -> str | None:
        return archivo_url(obj.b2_key, obj.nombre_archivo)


class InstrumentoWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = InstrumentoArchivistico
        fields = (
            "tipo",
            "vigencia",
            "version",
            "estado",
            "titulo",
            "acta_comite",
            "fecha_aprobacion_comite",
            "fecha_convalidacion",
            "codigo_rusd",
            "fecha_inscripcion_rusd",
            "fecha_publicacion",
            "notas",
        )


class UnidadAdministrativaSerializer(serializers.ModelSerializer):
    secretaria_nombre = serializers.CharField(source="secretaria.nombre", read_only=True, default="")

    class Meta:
        model = UnidadAdministrativa
        fields = (
            "id",
            "codigo",
            "nombre",
            "secretaria",
            "secretaria_nombre",
            "parent",
            "tipo_nivel",
            "is_active",
            "created_at",
        )
        read_only_fields = ("created_at",)


class SerieListSerializer(serializers.ModelSerializer):
    parent_codigo = serializers.CharField(source="parent.codigo", read_only=True, default="")
    unidad_nombre = serializers.CharField(source="unidad.nombre", read_only=True, default="")
    disposicion_label = serializers.CharField(source="get_disposicion_final_display", read_only=True)

    class Meta:
        model = SerieDocumental
        fields = (
            "id",
            "codigo",
            "nombre",
            "es_subserie",
            "parent",
            "parent_codigo",
            "unidad",
            "unidad_nombre",
            "tipos_documentales",
            "retencion_gestion_anios",
            "retencion_central_anios",
            "disposicion_final",
            "disposicion_label",
            "procedimiento",
            "tecnica_reproduccion",
            "revisar_disposicion",
            "instrumento",
            "is_active",
        )


class SerieWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = SerieDocumental
        fields = (
            "codigo",
            "nombre",
            "es_subserie",
            "parent",
            "unidad",
            "tipos_documentales",
            "retencion_gestion_anios",
            "retencion_central_anios",
            "disposicion_final",
            "procedimiento",
            "tecnica_reproduccion",
            "instrumento",
            "is_active",
        )


class DocumentoExpedienteSerializer(serializers.ModelSerializer):
    archivo_url = serializers.SerializerMethodField()
    uploaded_by_nombre = serializers.CharField(source="uploaded_by.full_name", read_only=True, default="")

    class Meta:
        model = DocumentoExpediente
        fields = (
            "id",
            "nombre",
            "tipo_documental",
            "archivo_url",
            "content_type",
            "size",
            "sha256",
            "version",
            "folio_inicio",
            "folio_fin",
            "fecha_documento",
            "orden",
            "storage_origen",
            "origen_tipo",
            "origen_id",
            "soporte_fisico",
            "uploaded_by_nombre",
            "created_at",
        )

    def get_archivo_url(self, obj) -> str | None:
        return archivo_url(obj.b2_key, obj.nombre, obj.storage_origen)


class ExpedienteListSerializer(serializers.ModelSerializer):
    serie_codigo = serializers.CharField(source="serie.codigo", read_only=True)
    serie_nombre = serializers.CharField(source="serie.nombre", read_only=True)
    secretaria_nombre = serializers.CharField(source="secretaria.nombre", read_only=True, default="")
    etapa_label = serializers.CharField(source="get_etapa_display", read_only=True)
    estado_label = serializers.CharField(source="get_estado_display", read_only=True)
    documentos_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Expediente
        fields = (
            "id",
            "codigo",
            "titulo",
            "serie",
            "serie_codigo",
            "serie_nombre",
            "secretaria",
            "secretaria_nombre",
            "etapa",
            "etapa_label",
            "estado",
            "estado_label",
            "soporte",
            "fecha_extrema_inicial",
            "fecha_extrema_final",
            "folios",
            "documentos_count",
            "fecha_apertura",
            "fecha_cierre",
            "fecha_elegibilidad_transferencia",
            "fecha_elegibilidad_disposicion",
            "pendiente_clasificacion",
            "updated_at",
        )


class IndiceElectronicoSerializer(serializers.ModelSerializer):
    class Meta:
        model = IndiceElectronico
        fields = (
            "id",
            "version",
            "es_definitivo",
            "items",
            "hash_indice",
            "generado_at",
            "firmado",
            "firma_referencia",
            "nombre_firmado",
            "fecha_firma",
        )


class ExpedienteDetailSerializer(ExpedienteListSerializer):
    documentos = DocumentoExpedienteSerializer(many=True, read_only=True)
    notas = serializers.CharField()

    class Meta(ExpedienteListSerializer.Meta):
        fields = ExpedienteListSerializer.Meta.fields + (
            "unidad",
            "responsable",
            "notas",
            "ubicacion",
            "caja",
            "carpeta",
            "metadatos",
            "retencion_gestion_anios",
            "retencion_central_anios",
            "disposicion_final_snapshot",
            "trd_instrumento",
            "documentos",
            "comunicaciones",
            "created_at",
        )

    comunicaciones = serializers.SerializerMethodField()

    def get_comunicaciones(self, obj):
        return [
            {
                "id": c.id,
                "numero_radicado": c.numero_radicado,
                "sentido": c.sentido,
                "asunto": c.asunto,
                "estado": c.estado,
                "pqrs_id": getattr(getattr(c, "pqrs", None), "id", None),
            }
            for c in obj.comunicaciones.all()
        ]


class ExpedienteWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Expediente
        fields = (
            "codigo",
            "titulo",
            "serie",
            "unidad",
            "secretaria",
            "responsable",
            "soporte",
            "fecha_extrema_inicial",
            "fecha_extrema_final",
            "folios",
            "notas",
            "ubicacion",
            "caja",
            "carpeta",
            "metadatos",
        )

    def validate_serie(self, value):
        entity = self.context.get("entity")
        if entity and value.entity_id != entity.id:
            raise serializers.ValidationError("Serie de otra entidad.")
        return value

    def validate_secretaria(self, value):
        if value is None:
            return value
        entity = self.context.get("entity")
        if entity and value.entity_id != entity.id:
            raise serializers.ValidationError("Secretaría de otra entidad.")
        return value


class FuidRegistroSerializer(serializers.ModelSerializer):
    expediente_codigo = serializers.CharField(source="expediente.codigo", read_only=True, default="")

    class Meta:
        model = FuidRegistro
        fields = (
            "id",
            "expediente",
            "expediente_codigo",
            "codigo",
            "serie_nombre",
            "subserie_nombre",
            "unidad_documental",
            "fecha_inicial",
            "fecha_final",
            "soporte_fisico",
            "soporte_electronico",
            "caja",
            "carpeta",
            "tomo",
            "folios",
            "ubicacion",
            "notas",
            "created_at",
        )


class TransferenciaListSerializer(serializers.ModelSerializer):
    tipo_label = serializers.CharField(source="get_tipo_display", read_only=True)
    estado_label = serializers.CharField(source="get_estado_display", read_only=True)
    expedientes_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Transferencia
        fields = (
            "id",
            "tipo",
            "tipo_label",
            "estado",
            "estado_label",
            "acta",
            "nombre_acta",
            "entregado_por",
            "recibido_por",
            "expedientes_count",
            "ejecutada_at",
            "notas",
            "created_at",
        )


class TransferenciaWriteSerializer(serializers.ModelSerializer):
    expediente_ids = serializers.ListField(
        child=serializers.IntegerField(),
        write_only=True,
        required=False,
        default=list,
    )

    class Meta:
        model = Transferencia
        fields = ("tipo", "acta", "notas", "entregado_por", "recibido_por", "expediente_ids")


class DisposicionSerializer(serializers.ModelSerializer):
    disposicion_label = serializers.CharField(source="get_disposicion_final_display", read_only=True)
    expediente_ids = serializers.ListField(
        child=serializers.IntegerField(),
        write_only=True,
        required=False,
        default=list,
    )

    class Meta:
        model = Disposicion
        fields = (
            "id",
            "disposicion_final",
            "disposicion_label",
            "acta",
            "notas",
            "estado",
            "codigo_rusd",
            "fecha_publicacion_inicio",
            "fecha_publicacion_fin",
            "observaciones_ciudadanas",
            "conceptos_tecnicos",
            "suspendida_motivo",
            "fecha_aprobacion_comite",
            "acta_comite",
            "evidencias",
            "expediente_ids",
            "created_at",
        )
        read_only_fields = (
            "estado",
            "fecha_publicacion_inicio",
            "fecha_publicacion_fin",
            "observaciones_ciudadanas",
            "conceptos_tecnicos",
            "suspendida_motivo",
            "fecha_aprobacion_comite",
            "acta_comite",
            "evidencias",
        )


class PlanTransferenciaSerializer(serializers.ModelSerializer):
    expediente_ids = serializers.ListField(
        child=serializers.IntegerField(), write_only=True, required=False, default=list
    )
    expedientes_count = serializers.SerializerMethodField()

    class Meta:
        model = PlanTransferenciaAnual
        fields = ("id", "anio", "notas", "expedientes_count", "expediente_ids", "created_at")

    def get_expedientes_count(self, obj) -> int:
        return obj.expedientes.count()
