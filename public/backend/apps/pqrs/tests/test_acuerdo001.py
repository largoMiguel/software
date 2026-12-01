"""Pruebas — integración PQRS ↔ Correspondencia y protección de datos (Acuerdo 001/2024)."""
from __future__ import annotations

import shutil
import tempfile

from django.contrib.auth.models import Group
from django.core.files.base import ContentFile
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User, UserEntityMembership
from apps.correspondencia.models import Correspondencia, EstadoCorrespondencia
from apps.entities.models import Entity, Secretaria
from apps.pqrs.models import PQRS, EstadoPQRS, PQRSArchivo, PQRSRespuesta
from apps.pqrs.services.radicacion import radicar_pqrs_central

MEDIA = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=MEDIA, USE_B2_STORAGE=False)
class PqrsBase(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        self.entity = Entity.objects.create(
            name="E", code="E1", slug="e1", enable_pqrs=True, enable_correspondencia=True
        )
        self.sec = Secretaria.objects.create(entity=self.entity, nombre="Hacienda")
        g = Group.objects.create(name="admin")
        self.admin = User.objects.create_user(email="a@x.com", password="x", entity=self.entity, is_active=True)
        self.admin.groups.add(g)
        UserEntityMembership.objects.create(user=self.admin, entity=self.entity, role="admin", is_active=True)
        self.api = APIClient()
        self.api.force_authenticate(self.admin)

    def nueva_pqrs(self, tipo="peticion", dias=15):
        corr = radicar_pqrs_central(
            self.entity, user=self.admin, tipo=tipo, canal_llegada="web", asunto="Asunto",
            descripcion="Desc", dias=dias, nombre="Ciudadano", email="c@x.com",
        )
        return PQRS.objects.create(
            entity=self.entity, created_by=self.admin, numero_radicado=corr.numero_radicado,
            correspondencia=corr, tipo_solicitud=tipo, asunto="Asunto", descripcion="Desc",
            estado=EstadoPQRS.ASIGNADA, dias_respuesta=dias, nombre_ciudadano="Ciudadano",
            email_ciudadano="c@x.com",
        )


class RadicacionCentralTests(PqrsBase):
    def test_pqrs_usa_radicado_oficial_de_entrada(self):
        anio = timezone.localtime().year
        p = self.nueva_pqrs()
        self.assertEqual(p.numero_radicado, f"E-{anio}-000001")
        self.assertEqual(p.correspondencia.sentido, "entrada")
        self.assertEqual(p.correspondencia.naturaleza, "peticion_interes_particular")
        self.assertEqual(Correspondencia.objects.filter(entity=self.entity).count(), 1)

    def test_consecutivo_compartido_con_correspondencia(self):
        p1 = self.nueva_pqrs()
        p2 = self.nueva_pqrs(tipo="queja")
        self.assertTrue(p1.numero_radicado.endswith("000001"))
        self.assertTrue(p2.numero_radicado.endswith("000002"))

    def test_consulta_30_dias_y_solicitudes_10(self):
        c = self.nueva_pqrs(tipo="consulta", dias=30)
        self.assertEqual(c.correspondencia.dias_habiles_respuesta, 30)
        s = self.nueva_pqrs(tipo="solicitud_informacion", dias=10)
        self.assertEqual(s.correspondencia.dias_habiles_respuesta, 10)

    def test_ia_queda_pendiente_de_validacion_humana(self):
        corr = radicar_pqrs_central(
            self.entity, user=self.admin, tipo="queja", canal_llegada="email", asunto="a",
            descripcion="d", dias=15, nombre="N", ia=True,
        )
        self.assertFalse(corr.clasificacion_validada)

    def test_historico_se_conserva_y_unicidad_por_entidad(self):
        otra = Entity.objects.create(name="O", code="O", slug="o", enable_pqrs=True)
        PQRS.objects.create(entity=self.entity, numero_radicado="PQRS-1-20200101-001",
                            radicado_historico="PQRS-1-20200101-001", asunto="h", descripcion="h")
        PQRS.objects.create(entity=otra, numero_radicado="PQRS-1-20200101-001",
                            radicado_historico="PQRS-1-20200101-001", asunto="h", descripcion="h")
        self.assertEqual(PQRS.objects.filter(radicado_historico="PQRS-1-20200101-001").count(), 2)

    def test_consulta_ciudadana_por_oficial_o_historico(self):
        p = self.nueva_pqrs()
        PQRS.objects.filter(pk=p.pk).update(radicado_historico="PQRS-1-20200101-009")
        from django.urls import reverse

        c = APIClient()
        url = reverse("public-pqrs-status", kwargs={"slug": self.entity.slug})
        for numero in (p.numero_radicado, "PQRS-1-20200101-009"):
            r = c.get(url, {"radicado": numero})
            self.assertTrue(r.json()["found"], numero)


class ProteccionPqrsTests(PqrsBase):
    def _responder(self, p):
        p.respuesta = "Respuesta inicial"
        p.archivo_respuesta = "pqrs/respuestas/resp.pdf"
        p.estado = EstadoPQRS.RESPONDIDA
        p.fecha_respuesta = timezone.now()
        p.save()

    def test_reabrir_preserva_respuesta_y_exige_justificacion(self):
        p = self.nueva_pqrs()
        self._responder(p)
        r = self.api.post(f"/api/v1/pqrs/{p.id}/reabrir/", {}, format="json")
        self.assertEqual(r.status_code, 400)
        r = self.api.post(
            f"/api/v1/pqrs/{p.id}/reabrir/", {"justificacion": "Ciudadano aportó nueva información"}, format="json"
        )
        self.assertEqual(r.status_code, 200, r.content)
        p.refresh_from_db()
        self.assertNotEqual(p.estado, EstadoPQRS.RESPONDIDA)
        hist = PQRSRespuesta.objects.get(pqrs=p)
        self.assertEqual(hist.texto, "Respuesta inicial")
        self.assertEqual(hist.archivo_respuesta, "pqrs/respuestas/resp.pdf")
        self.assertTrue(hist.reemplazada_por_reapertura)
        self.assertTrue(p.auditoria.filter(accion="reapertura").exists())
        self.assertTrue(p.correspondencia.eventos.filter(tipo="actuacion").exists())

    def test_retirar_archivo_no_borra(self):
        p = self.nueva_pqrs()
        arch = PQRSArchivo(pqrs=p, nombre_original="a.pdf", size=3)
        arch.archivo.save("a.pdf", ContentFile(b"abc"), save=True)
        ruta = arch.archivo.name
        r = self.api.delete(f"/api/v1/pqrs/{p.id}/archivos/{arch.id}/")
        self.assertEqual(r.status_code, 400)  # exige motivo
        r = self.api.delete(f"/api/v1/pqrs/{p.id}/archivos/{arch.id}/", {"motivo": "Documento ilegible"}, format="json")
        self.assertEqual(r.status_code, 204, r.content)
        arch.refresh_from_db()
        self.assertTrue(arch.retirado)
        self.assertTrue(arch.archivo.storage.exists(ruta))
        self.assertTrue(p.auditoria.filter(accion="adjunto_retirado").exists())

    def test_pqrs_no_se_elimina(self):
        p = self.nueva_pqrs()
        r = self.api.delete(f"/api/v1/pqrs/{p.id}/")
        self.assertEqual(r.status_code, 400)
        self.assertTrue(PQRS.objects.filter(pk=p.pk).exists())

    def test_anulacion_del_radicado_no_borra_pqrs(self):
        p = self.nueva_pqrs()
        self.assertEqual(p.correspondencia.estado, EstadoCorrespondencia.PENDIENTE_DISTRIBUCION)
