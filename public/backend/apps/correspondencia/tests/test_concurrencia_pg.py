"""Radicación concurrente: sin duplicados ni saltos (solo PostgreSQL)."""
from __future__ import annotations

import threading

from django.db import connection, connections
from django.test import TransactionTestCase

from apps.correspondencia import services as svc
from apps.correspondencia.models import Correspondencia
from apps.entities.models import Entity


class RadicacionConcurrenteTests(TransactionTestCase):
    def test_hilos_simultaneos_obtienen_consecutivos_unicos(self):
        if connection.vendor != "postgresql":
            self.skipTest("Requiere PostgreSQL (select_for_update)")
        entity = Entity.objects.create(name="C", code="C", slug="c", enable_ventanilla_unica=True)
        errores: list[Exception] = []

        def radicar():
            try:
                svc.radicar_comunicacion(
                    entity=entity,
                    user=None,
                    data={
                        "sentido": "entrada", "canal": "presencial", "asunto": "x",
                        "remitente_nombre": "r", "destinatario_nombre": "d",
                        "naturaleza": "queja", "requiere_respuesta": "si",
                    },
                )
            except Exception as exc:  # noqa: BLE001
                errores.append(exc)
            finally:
                connections.close_all()

        hilos = [threading.Thread(target=radicar) for _ in range(12)]
        for h in hilos:
            h.start()
        for h in hilos:
            h.join()
        self.assertEqual(errores, [])
        nums = sorted(Correspondencia.objects.filter(entity=entity).values_list("consecutivo", flat=True))
        self.assertEqual(nums, list(range(1, 13)))
