"""Tareas Celery — alertas de vencimiento de correspondencia."""
from __future__ import annotations

from datetime import timedelta

from celery import shared_task
from django.utils import timezone


@shared_task
def alertar_vencimientos_correspondencia(dias_aviso: int = 3) -> int:
    """Crea/actualiza alertas para radicados abiertos vencidos o próximos a vencer."""
    from apps.ai.models import AIAlert
    from apps.entities.models import Entity

    from .models import ESTADOS_ABIERTOS, Correspondencia

    ahora = timezone.now()
    limite = ahora + timedelta(days=dias_aviso)
    total = 0
    for entity in Entity.objects.filter(enable_ventanilla_unica=True):
        qs = Correspondencia.objects.filter(
            entity=entity,
            estado__in=list(ESTADOS_ABIERTOS),
            fecha_vencimiento__isnull=False,
            fecha_vencimiento__lte=limite,
        ).order_by("fecha_vencimiento")[:50]
        for c in qs:
            vencida = c.fecha_vencimiento < ahora
            AIAlert.objects.update_or_create(
                entity_id=entity.id,
                alert_type=AIAlert.AlertType.CORRESPONDENCIA_VENCIMIENTO,
                object_type="correspondencia",
                object_id=c.id,
                defaults={
                    "severity": AIAlert.Severity.CRITICAL if vencida else AIAlert.Severity.HIGH,
                    "title": f"{'Vencido' if vencida else 'Por vencer'}: {c.numero_radicado}",
                    "message": (
                        f"{c.asunto[:120]} — vence {timezone.localtime(c.fecha_vencimiento):%d/%m/%Y}"
                    ),
                    "score": 100.0 if vencida else 75.0,
                    "metadata": {"numero_radicado": c.numero_radicado, "estado": c.estado},
                    "is_dismissed": False,
                },
            )
            total += 1
    return total
