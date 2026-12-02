"""Correspondencia oficial — entrada/salida, SLA días hábiles, anexos B2."""
from __future__ import annotations

from django.conf import settings
from django.db import models
from django.utils import timezone


class SentidoCorrespondencia(models.TextChoices):
    ENTRADA = "entrada", "Entrada"
    SALIDA = "salida", "Salida"
    INTERNA = "interna", "Interna"


class CanalCorrespondencia(models.TextChoices):
    PRESENCIAL = "presencial", "Presencial"
    FISICO = "fisico", "Correspondencia física"
    CORREO = "correo", "Correo electrónico"
    PORTAL_WEB = "portal_web", "Portal web"
    FORMULARIO = "formulario", "Formulario electrónico"
    SEDE_ELECTRONICA = "sede_electronica", "Sede electrónica"
    VERBAL = "verbal", "Verbal"
    DIGITAL = "digital", "Digital"
    OTRO = "otro", "Otro canal institucional"


class FormaDocumental(models.TextChoices):
    OFICIO = "oficio", "Oficio"
    MEMORANDO = "memorando", "Memorando"
    CIRCULAR = "circular", "Circular"
    CARTA = "carta", "Carta"
    FORMULARIO = "formulario", "Formulario"
    CORREO_ELECTRONICO = "correo_electronico", "Correo electrónico"
    OTRO = "otro", "Otro"


class NaturalezaCorrespondencia(models.TextChoices):
    PETICION_GENERAL = "peticion_interes_general", "Petición de interés general"
    PETICION_PARTICULAR = "peticion_interes_particular", "Petición de interés particular"
    SOLICITUD_INFORMACION = "solicitud_informacion", "Solicitud de información"
    SOLICITUD_DOCUMENTOS = "solicitud_documentos", "Solicitud de documentos"
    CONSULTA = "consulta", "Consulta"
    QUEJA = "queja", "Queja"
    RECLAMO = "reclamo", "Reclamo"
    SUGERENCIA = "sugerencia", "Sugerencia"
    DENUNCIA = "denuncia", "Denuncia"
    FELICITACION = "felicitacion", "Felicitación"
    REQ_INSTITUCIONAL = "requerimiento_institucional", "Requerimiento institucional"
    REQ_JUDICIAL = "requerimiento_judicial", "Requerimiento judicial"
    NOTIFICACION = "notificacion", "Notificación"
    INVITACION = "invitacion", "Invitación"
    INFORMATIVA = "comunicacion_informativa", "Comunicación informativa"
    REMISION_DOCUMENTOS = "remision_documentos", "Remisión de documentos"
    OTRA = "otra_comunicacion_oficial", "Otra comunicación oficial"


class ActuacionRequerida(models.TextChoices):
    CONOCIMIENTO = "conocimiento", "Para conocimiento"
    RESPUESTA = "respuesta", "Para respuesta"
    CUMPLIMIENTO = "cumplimiento", "Para cumplimiento"
    ACTUACION_ADMIN = "actuacion_administrativa", "Para actuación administrativa"
    TRASLADO_COMPETENCIA = "traslado_competencia", "Para traslado por competencia"
    INCORPORACION = "incorporacion_documental", "Para incorporación documental"


class NecesidadRespuesta(models.TextChoices):
    SI = "si", "Sí"
    NO = "no", "No"
    PENDIENTE = "pendiente", "Pendiente de determinar"


class TipoTermino(models.TextChoices):
    LEGAL = "legal", "Término legal"
    ESPECIAL = "especial", "Término especial"
    ADMINISTRATIVO = "administrativo", "Término administrativo"
    SIN_TERMINO = "sin_termino", "Sin término de respuesta"


class TipologiaCorrespondencia(models.TextChoices):
    OFICIO = "oficio", "Oficio"
    MEMORANDO = "memorando", "Memorando"
    CIRCULAR = "circular", "Circular"
    DERECHO_PETICION = "derecho_peticion", "Derecho de petición"
    REMISION = "remision", "Remisión"
    OTRO = "otro", "Otro"


class EstadoCorrespondencia(models.TextChoices):
    RADICADA = "radicada", "Radicada"
    PENDIENTE_CLASIFICACION = "pendiente_clasificacion", "Pendiente de clasificación"
    PENDIENTE_DISTRIBUCION = "pendiente_distribucion", "Pendiente de distribución"
    DISTRIBUIDA = "distribuida", "Distribuida"
    ASIGNADA = "asignada", "Asignada"
    EN_TRAMITE = "en_tramite", "En trámite"
    PENDIENTE_INFORMACION = "pendiente_informacion", "Pendiente de información"
    EN_ELABORACION_RESPUESTA = "en_elaboracion_respuesta", "En elaboración de respuesta"
    EN_REVISION = "en_revision", "En revisión"
    PENDIENTE_FIRMA = "pendiente_firma", "Pendiente de firma"
    RESPONDIDA = "respondida", "Respondida"
    GESTIONADA_SIN_RESPUESTA = "gestionada_sin_respuesta", "Gestionada sin respuesta"
    FINALIZADA = "finalizada", "Finalizada"
    ANULADA = "anulada", "Anulada"
    # Valores históricos (se conservan; "cerrada" equivale a finalizada)
    CERRADA = "cerrada", "Cerrada (histórico)"
    ARCHIVADA = "archivada", "Archivada (histórico)"


ESTADOS_CERRADOS = {
    "respondida",
    "gestionada_sin_respuesta",
    "finalizada",
    "cerrada",
    "archivada",
    "anulada",
}
ESTADOS_ABIERTOS = {
    "radicada",
    "pendiente_clasificacion",
    "pendiente_distribucion",
    "distribuida",
    "asignada",
    "en_tramite",
    "pendiente_informacion",
    "en_elaboracion_respuesta",
    "en_revision",
    "pendiente_firma",
}


class TipoAnexo(models.TextChoices):
    SOLICITUD = "solicitud", "Solicitud"
    RESPUESTA = "respuesta", "Respuesta"
    BORRADOR = "borrador", "Borrador de respuesta"
    OTRO = "otro", "Otro"


class TipoEventoCorrespondencia(models.TextChoices):
    CREACION = "creacion", "Creación"
    CAMBIO_ESTADO = "cambio_estado", "Cambio de estado"
    ASIGNACION = "asignacion", "Asignación"
    ANEXO = "anexo", "Anexo"
    RESPUESTA = "respuesta", "Respuesta"
    CLASIFICACION = "clasificacion", "Clasificación"
    DISTRIBUCION = "distribucion", "Distribución"
    RECEPCION = "recepcion", "Recepción"
    TRASLADO = "traslado", "Traslado / reasignación"
    TERMINO = "termino", "Modificación de término"
    RECTIFICACION = "rectificacion", "Rectificación de metadatos"
    ANULACION = "anulacion", "Anulación"
    ENVIO = "envio", "Envío"
    RELACION = "relacion", "Relación entre comunicaciones"
    EXPEDIENTE = "expediente", "Vinculación a expediente"
    ACTUACION = "actuacion", "Actuación"
    OTRO = "otro", "Otro"


DIAS_HABILES_CHOICES = ((5, "5"), (10, "10"), (15, "15"), (30, "30"))
DEFAULT_DIAS_HABILES = 15


class Correspondencia(models.Model):
    entity = models.ForeignKey(
        "entities.Entity",
        on_delete=models.CASCADE,
        related_name="correspondencias",
        db_column="entity_id",
    )
    numero_radicado = models.CharField(max_length=64)
    sentido = models.CharField(max_length=20, choices=SentidoCorrespondencia.choices)
    tipologia = models.CharField(
        max_length=40,
        choices=TipologiaCorrespondencia.choices,
        default=TipologiaCorrespondencia.OFICIO,
    )
    fecha_radicacion = models.DateTimeField(default=timezone.now)

    remitente_nombre = models.CharField(max_length=250)
    remitente_documento = models.CharField(max_length=50, blank=True, default="")
    remitente_dependencia = models.CharField(max_length=250, blank=True, default="")

    destinatario_nombre = models.CharField(max_length=250)
    destinatario_documento = models.CharField(max_length=50, blank=True, default="")
    destinatario_dependencia = models.CharField(max_length=250, blank=True, default="")

    canal = models.CharField(max_length=20, choices=CanalCorrespondencia.choices)
    contacto_email = models.EmailField(blank=True, default="")
    contacto_direccion = models.CharField(max_length=400, blank=True, default="")

    asunto = models.CharField(max_length=500)
    descripcion = models.TextField(blank=True, default="")
    numero_folios = models.PositiveIntegerField(default=1)

    secretaria = models.ForeignKey(
        "entities.Secretaria",
        on_delete=models.PROTECT,
        related_name="correspondencias",
        db_column="secretaria_id",
        null=True,
        blank=True,
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="correspondencias_asignadas",
        db_column="assigned_to_id",
    )

    estado = models.CharField(
        max_length=30,
        choices=EstadoCorrespondencia.choices,
        default=EstadoCorrespondencia.RADICADA,
    )
    dias_habiles_respuesta = models.PositiveSmallIntegerField(null=True, blank=True)
    fecha_vencimiento = models.DateTimeField(null=True, blank=True)

    # --- Acuerdo 001/2024 AGN ---
    anio = models.PositiveSmallIntegerField(null=True, blank=True)
    consecutivo = models.PositiveIntegerField(null=True, blank=True)
    forma_documental = models.CharField(
        max_length=30, choices=FormaDocumental.choices, blank=True, default=""
    )
    naturaleza = models.CharField(
        max_length=40, choices=NaturalezaCorrespondencia.choices, blank=True, default=""
    )
    actuaciones_requeridas = models.JSONField(default=list, blank=True)
    requiere_respuesta = models.CharField(
        max_length=10, choices=NecesidadRespuesta.choices, default=NecesidadRespuesta.PENDIENTE
    )
    justificacion_sin_respuesta = models.TextField(blank=True, default="")
    tipo_termino = models.CharField(
        max_length=20, choices=TipoTermino.choices, default=TipoTermino.LEGAL
    )
    fecha_recepcion = models.DateTimeField(null=True, blank=True)
    anonimo = models.BooleanField(default=False)
    contingencia = models.BooleanField(default=False)
    contingencia_nota = models.TextField(blank=True, default="")
    idempotency_key = models.CharField(max_length=160, null=True, blank=True)
    clasificacion_validada = models.BooleanField(default=True)
    sugerencia_ia = models.JSONField(default=dict, blank=True)
    firmado = models.BooleanField(default=False)
    firma_referencia = models.CharField(max_length=300, blank=True, default="")
    dependencias_apoyo = models.ManyToManyField(
        "entities.Secretaria", blank=True, related_name="correspondencias_apoyo"
    )
    unidad_emisora = models.ForeignKey(
        "gestion_documental.UnidadAdministrativa",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="comunicaciones_emitidas",
    )
    unidad_receptora = models.ForeignKey(
        "gestion_documental.UnidadAdministrativa",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="comunicaciones_recibidas",
    )
    expediente = models.ForeignKey(
        "gestion_documental.Expediente",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="comunicaciones",
    )

    respuesta_texto = models.TextField(blank=True, default="")
    fecha_respuesta = models.DateTimeField(null=True, blank=True)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="correspondencias_creadas",
        db_column="created_by_id",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "correspondencia"
        verbose_name = "Correspondencia"
        verbose_name_plural = "Correspondencias"
        ordering = ["-fecha_radicacion", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["entity", "numero_radicado"],
                name="uniq_correspondencia_entity_radicado",
            ),
            models.UniqueConstraint(
                fields=["entity", "idempotency_key"],
                condition=models.Q(idempotency_key__isnull=False),
                name="uniq_correspondencia_entity_idem",
            ),
        ]
        indexes = [
            models.Index(fields=["entity", "fecha_radicacion"], name="corr_ent_fecha_idx"),
            models.Index(fields=["entity", "estado"], name="corr_ent_estado_idx"),
            models.Index(fields=["entity", "sentido"], name="corr_ent_sentido_idx"),
            models.Index(fields=["entity", "secretaria"], name="corr_ent_sec_idx"),
            models.Index(fields=["entity", "assigned_to"], name="corr_ent_assigned_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.numero_radicado} ({self.sentido})"

    def sla_status(self) -> str:
        """en_plazo | por_vencer | vencida | cerrado."""
        if self.estado in ESTADOS_CERRADOS:
            return "cerrado"
        if not self.fecha_vencimiento:
            return "sin_termino"
        now = timezone.now()
        if self.fecha_vencimiento < now:
            return "vencida"
        delta = self.fecha_vencimiento - now
        if delta.days <= 2:
            return "por_vencer"
        return "en_plazo"


class CorrespondenciaAnexo(models.Model):
    correspondencia = models.ForeignKey(
        Correspondencia,
        on_delete=models.PROTECT,
        related_name="anexos",
        db_column="correspondencia_id",
    )
    tipo = models.CharField(max_length=20, choices=TipoAnexo.choices, default=TipoAnexo.SOLICITUD)
    nombre = models.CharField(max_length=255)
    b2_key = models.CharField(max_length=500)
    content_type = models.CharField(max_length=120, blank=True, default="")
    size = models.PositiveIntegerField(default=0)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="correspondencia_anexos",
        db_column="uploaded_by_id",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "correspondencia_anexos"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.nombre


class CorrespondenciaEvento(models.Model):
    correspondencia = models.ForeignKey(
        Correspondencia,
        on_delete=models.PROTECT,
        related_name="eventos",
        db_column="correspondencia_id",
    )
    tipo = models.CharField(max_length=30, choices=TipoEventoCorrespondencia.choices)
    detalle = models.JSONField(default=dict, blank=True)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="correspondencia_eventos",
        db_column="actor_id",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "correspondencia_eventos"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.tipo} @ {self.created_at}"


# ---------------------------------------------------------------------------
# Radicación central, distribución, relaciones, envíos, anulación y actos
# ---------------------------------------------------------------------------


class ConsecutivoRadicacion(models.Model):
    """Consecutivo anual por entidad y serie (E, S, I-<cod>, DEC, RES…)."""

    entity = models.ForeignKey(
        "entities.Entity", on_delete=models.CASCADE, related_name="consecutivos_radicacion"
    )
    serie = models.CharField(max_length=60)
    anio = models.PositiveSmallIntegerField()
    ultimo = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = "correspondencia_consecutivos"
        constraints = [
            models.UniqueConstraint(
                fields=["entity", "serie", "anio"], name="uniq_consecutivo_entity_serie_anio"
            )
        ]

    def __str__(self) -> str:
        return f"{self.serie}-{self.anio}: {self.ultimo}"


class TipoDistribucion(models.TextChoices):
    DISTRIBUCION = "distribucion", "Distribución"
    APOYO = "apoyo", "Dependencia de apoyo"
    ASIGNACION = "asignacion", "Asignación a funcionario"
    DELEGACION = "delegacion", "Delegación"
    TRASLADO = "traslado", "Traslado"
    REASIGNACION = "reasignacion", "Reasignación"
    DEVOLUCION = "devolucion", "Devolución por no entrega"


class DistribucionCorrespondencia(models.Model):
    correspondencia = models.ForeignKey(
        Correspondencia, on_delete=models.PROTECT, related_name="distribuciones"
    )
    tipo = models.CharField(
        max_length=20, choices=TipoDistribucion.choices, default=TipoDistribucion.DISTRIBUCION
    )
    secretaria = models.ForeignKey(
        "entities.Secretaria",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="distribuciones_correspondencia",
    )
    es_principal = models.BooleanField(default=False)
    funcionario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="distribuciones_recibidas",
    )
    delegado_de = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="distribuciones_delegadas",
    )
    justificacion = models.TextField(blank=True, default="")
    distribuido_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="distribuciones_realizadas",
    )
    fecha_distribucion = models.DateTimeField(default=timezone.now)
    recibido_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="distribuciones_constatadas",
    )
    fecha_recepcion = models.DateTimeField(null=True, blank=True)
    activa = models.BooleanField(default=True)

    class Meta:
        db_table = "correspondencia_distribuciones"
        ordering = ["-fecha_distribucion", "-id"]


class TipoRelacion(models.TextChoices):
    RESPUESTA_PARCIAL = "respuesta_parcial", "Respuesta parcial"
    RESPUESTA_DEFINITIVA = "respuesta_definitiva", "Respuesta definitiva"
    RESPUESTA_COMPLEMENTARIA = "respuesta_complementaria", "Respuesta complementaria"
    REENVIO = "reenvio", "Reenvío"
    RELACIONADA = "relacionada", "Relacionada"


class RelacionCorrespondencia(models.Model):
    origen = models.ForeignKey(
        Correspondencia, on_delete=models.PROTECT, related_name="relaciones_salientes"
    )
    destino = models.ForeignKey(
        Correspondencia, on_delete=models.PROTECT, related_name="relaciones_entrantes"
    )
    tipo = models.CharField(max_length=30, choices=TipoRelacion.choices)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "correspondencia_relaciones"
        constraints = [
            models.UniqueConstraint(
                fields=["origen", "destino", "tipo"], name="uniq_relacion_origen_destino_tipo"
            )
        ]


class EstadoEnvio(models.TextChoices):
    PENDIENTE = "pendiente", "Pendiente de envío"
    ENVIADO = "enviado", "Enviado"
    ENTREGADO = "entregado", "Entregado"
    NO_ENTREGADO = "no_entregado", "No entregado"


class MedioEnvio(models.TextChoices):
    CORREO_ELECTRONICO = "correo_electronico", "Correo electrónico"
    CORREO_FISICO = "correo_fisico", "Correo físico / mensajería"
    ENTREGA_PERSONAL = "entrega_personal", "Entrega personal"
    PORTAL = "portal", "Portal / sede electrónica"
    OTRO = "otro", "Otro"


class EnvioCorrespondencia(models.Model):
    correspondencia = models.ForeignKey(
        Correspondencia, on_delete=models.PROTECT, related_name="envios"
    )
    destinatario_nombre = models.CharField(max_length=250)
    destinatario_contacto = models.CharField(max_length=400, blank=True, default="")
    medio = models.CharField(
        max_length=30, choices=MedioEnvio.choices, default=MedioEnvio.CORREO_ELECTRONICO
    )
    estado = models.CharField(
        max_length=20, choices=EstadoEnvio.choices, default=EstadoEnvio.PENDIENTE
    )
    fecha_envio = models.DateTimeField(null=True, blank=True)
    fecha_entrega = models.DateTimeField(null=True, blank=True)
    evidencia_b2_key = models.CharField(max_length=500, blank=True, default="")
    evidencia_nombre = models.CharField(max_length=255, blank=True, default="")
    observaciones = models.TextField(blank=True, default="")
    reenvio_de = models.ForeignKey(
        "self", on_delete=models.PROTECT, null=True, blank=True, related_name="reenvios"
    )
    registrado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "correspondencia_envios"
        ordering = ["-created_at", "-id"]


class AnulacionRadicado(models.Model):
    correspondencia = models.OneToOneField(
        Correspondencia, on_delete=models.PROTECT, related_name="anulacion"
    )
    numero_radicado = models.CharField(max_length=40)
    motivo = models.CharField(max_length=200)
    justificacion = models.TextField()
    solicitante = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+"
    )
    responsable = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    fecha = models.DateTimeField(default=timezone.now)
    acta_b2_key = models.CharField(max_length=500, blank=True, default="")
    acta_nombre = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        db_table = "correspondencia_anulaciones"


class TipoActo(models.TextChoices):
    DECRETO = "decreto", "Decreto"
    RESOLUCION = "resolucion", "Resolución"
    OTRO = "otro", "Otro acto administrativo"


class RegistroActoAdministrativo(models.Model):
    entity = models.ForeignKey(
        "entities.Entity", on_delete=models.CASCADE, related_name="actos_administrativos"
    )
    tipo = models.CharField(max_length=20, choices=TipoActo.choices)
    tipo_otro = models.CharField(max_length=60, blank=True, default="")
    anio = models.PositiveSmallIntegerField()
    consecutivo = models.PositiveIntegerField()
    numero = models.CharField(max_length=60)
    fecha = models.DateField()
    oficina_responsable = models.ForeignKey(
        "entities.Secretaria",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="actos_administrativos",
    )
    descripcion = models.TextField()
    documento_b2_key = models.CharField(max_length=500, blank=True, default="")
    documento_nombre = models.CharField(max_length=255, blank=True, default="")
    expediente = models.ForeignKey(
        "gestion_documental.Expediente",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="actos_administrativos",
    )
    correspondencia = models.ForeignKey(
        Correspondencia,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="actos_administrativos",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "correspondencia_actos"
        ordering = ["-anio", "-consecutivo"]
        constraints = [
            models.UniqueConstraint(fields=["entity", "numero"], name="uniq_acto_entity_numero")
        ]


class NotificacionActo(models.Model):
    acto = models.ForeignKey(
        RegistroActoAdministrativo, on_delete=models.PROTECT, related_name="notificaciones"
    )
    fecha = models.DateTimeField(default=timezone.now)
    medio = models.CharField(max_length=60, blank=True, default="")
    destinatario = models.CharField(max_length=250, blank=True, default="")
    observaciones = models.TextField(blank=True, default="")
    evidencia_b2_key = models.CharField(max_length=500, blank=True, default="")
    evidencia_nombre = models.CharField(max_length=255, blank=True, default="")
    correspondencia = models.ForeignKey(
        Correspondencia, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    registrado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        db_table = "correspondencia_actos_notificaciones"
        ordering = ["-fecha"]
