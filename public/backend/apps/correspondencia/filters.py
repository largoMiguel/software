"""Filtros Correspondencia."""
from __future__ import annotations

from datetime import timedelta

import django_filters
from django.db.models import Q
from django.utils import timezone

from .models import ESTADOS_ABIERTOS, ESTADOS_CERRADOS, Correspondencia, EstadoCorrespondencia


class CorrespondenciaFilterSet(django_filters.FilterSet):
    sentido = django_filters.CharFilter(field_name="sentido")
    estado = django_filters.CharFilter(field_name="estado")
    secretaria = django_filters.NumberFilter(field_name="secretaria_id")
    tipologia = django_filters.CharFilter(field_name="tipologia")
    naturaleza = django_filters.CharFilter(field_name="naturaleza")
    forma_documental = django_filters.CharFilter(field_name="forma_documental")
    canal = django_filters.CharFilter(field_name="canal")
    requiere_respuesta = django_filters.CharFilter(field_name="requiere_respuesta")
    expediente = django_filters.NumberFilter(field_name="expediente_id")
    sin_expediente = django_filters.BooleanFilter(method="filter_sin_expediente")
    pendientes = django_filters.BooleanFilter(method="filter_pendientes")
    origen = django_filters.CharFilter(method="filter_origen")
    pqrs_estado = django_filters.CharFilter(field_name="pqrs__estado")
    pqrs_abiertas = django_filters.BooleanFilter(method="filter_pqrs_abiertas")
    funcionario = django_filters.NumberFilter(method="filter_funcionario")
    incluir_anuladas = django_filters.BooleanFilter(method="filter_noop")
    search = django_filters.CharFilter(method="filter_search")
    fecha_desde = django_filters.IsoDateTimeFilter(field_name="fecha_radicacion", lookup_expr="gte")
    fecha_hasta = django_filters.IsoDateTimeFilter(field_name="fecha_radicacion", lookup_expr="lte")
    vencidos = django_filters.BooleanFilter(method="filter_vencidos")
    sla = django_filters.CharFilter(method="filter_sla")

    class Meta:
        model = Correspondencia
        fields = ["sentido", "estado", "secretaria", "tipologia"]

    @property
    def qs(self):
        qs = super().qs
        params = self.data
        if params.get("estado") != EstadoCorrespondencia.ANULADA and str(
            params.get("incluir_anuladas", "")
        ).lower() not in {"1", "true"}:
            qs = qs.exclude(estado=EstadoCorrespondencia.ANULADA)
        return qs

    def filter_origen(self, qs, name, value):
        """origen=pqrs → solo solicitudes ciudadanas; origen=ventanilla → sin PQRS."""
        value = (value or "").strip().lower()
        if value == "pqrs":
            return qs.filter(pqrs__isnull=False)
        if value == "ventanilla":
            return qs.filter(pqrs__isnull=True)
        return qs

    def filter_pqrs_abiertas(self, qs, name, value):
        if not value:
            return qs
        return qs.filter(
            pqrs__estado__in=["recibida", "asignada", "en_proceso", "rechazada_asignacion"]
        )

    def filter_funcionario(self, qs, name, value):
        if not value:
            return qs
        return qs.filter(
            Q(assigned_to_id=value) | Q(distribuciones__funcionario_id=value)
            | Q(pqrs__assigned_users__id=value)
        ).distinct()

    def filter_noop(self, qs, name, value):
        return qs

    def filter_search(self, qs, name, value):
        value = (value or "").strip()
        if not value:
            return qs
        return qs.filter(
            Q(numero_radicado__icontains=value)
            | Q(asunto__icontains=value)
            | Q(remitente_nombre__icontains=value)
            | Q(destinatario_nombre__icontains=value)
            | Q(remitente_documento__icontains=value)
            | Q(pqrs__numero_radicado__icontains=value)
            | Q(pqrs__radicado_historico__icontains=value)
        )

    def filter_sin_expediente(self, qs, name, value):
        if value is None:
            return qs
        return qs.filter(expediente__isnull=bool(value)).exclude(
            estado=EstadoCorrespondencia.ANULADA
        )

    def filter_pendientes(self, qs, name, value):
        if not value:
            return qs
        return qs.filter(
            estado__in=[
                EstadoCorrespondencia.PENDIENTE_CLASIFICACION,
                EstadoCorrespondencia.PENDIENTE_DISTRIBUCION,
            ]
        )

    def filter_vencidos(self, qs, name, value):
        if value is None:
            return qs
        now = timezone.now()
        abiertos = Q(estado__in=list(ESTADOS_ABIERTOS))
        if value:
            return qs.filter(abiertos, fecha_vencimiento__lt=now)
        return qs.exclude(abiertos, fecha_vencimiento__lt=now)

    def filter_sla(self, qs, name, value):
        value = (value or "").strip()
        if not value:
            return qs
        now = timezone.now()
        abiertos = Q(estado__in=list(ESTADOS_ABIERTOS))
        if value == "vencida":
            return qs.filter(abiertos, fecha_vencimiento__lt=now)
        if value == "por_vencer":
            return qs.filter(
                abiertos,
                fecha_vencimiento__gte=now,
                fecha_vencimiento__lte=now + timedelta(days=2),
            )
        if value == "en_plazo":
            return qs.filter(abiertos, fecha_vencimiento__gt=now + timedelta(days=2))
        if value == "sin_termino":
            return qs.filter(abiertos, fecha_vencimiento__isnull=True)
        if value == "cerrado":
            return qs.filter(estado__in=list(ESTADOS_CERRADOS))
        return qs
