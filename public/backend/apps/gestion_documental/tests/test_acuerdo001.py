"""Pruebas — índice electrónico, cierre, retención, TRD y transferencias (Acuerdo 001/2024)."""
from __future__ import annotations

import shutil
import tempfile
from datetime import date

from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient

from apps.accounts.models import User, UserEntityMembership
from apps.correspondencia import services as corr_svc
from apps.entities.models import Entity, Secretaria
from apps.gestion_documental import services as gd
from apps.gestion_documental.models import (
    DocumentoExpediente,
    EstadoExpediente,
    EstadoInstrumento,
    EtapaExpediente,
    Expediente,
    InstrumentoArchivistico,
    SerieDocumental,
    TipoInstrumento,
    Transferencia,
    UnidadAdministrativa,
)

MEDIA = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=MEDIA, USE_B2_STORAGE=False)
class GDBase(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        self.entity = Entity.objects.create(
            name="E", code="E1", slug="e1", enable_gestion_documental=True, enable_ventanilla_unica=True
        )
        self.sec = Secretaria.objects.create(entity=self.entity, nombre="Hacienda")
        g = Group.objects.create(name="admin")
        self.admin = User.objects.create_user(email="a@x.com", password="x", entity=self.entity, is_active=True)
        self.admin.groups.add(g)
        UserEntityMembership.objects.create(user=self.admin, entity=self.entity, role="admin", is_active=True)
        self.unidad = UnidadAdministrativa.objects.create(entity=self.entity, codigo="U1", nombre="Hacienda")
        self.trd = InstrumentoArchivistico.objects.create(
            entity=self.entity, tipo=TipoInstrumento.TRD, vigencia=2026,
            estado=EstadoInstrumento.VIGENTE, vigente_desde=date(2020, 1, 1),
        )
        self.serie = SerieDocumental.objects.create(
            entity=self.entity, codigo="10", nombre="Peticiones", unidad=self.unidad, instrumento=self.trd,
            retencion_gestion_anios=2, retencion_central_anios=5, disposicion_final="CT",
        )
        self.exp = Expediente.objects.create(
            entity=self.entity, codigo="EXP-1", titulo="Trámite", serie=self.serie, unidad=self.unidad,
            fecha_apertura=date(2026, 1, 2),
        )
        self.api = APIClient()
        self.api.force_authenticate(self.admin)

    def subir(self, nombre="doc.pdf", contenido=b"%PDF-1.4 uno"):
        f = SimpleUploadedFile(nombre, contenido, content_type="application/pdf")
        return gd.upload_documento_expediente(self.exp, f, self.admin, tipo_documental="Oficio")

    def firmar_y_cerrar(self):
        self.subir()
        gd.cerrar_expediente(self.exp, self.admin)
        self.exp.refresh_from_db()
        self.assertEqual(self.exp.estado, EstadoExpediente.PENDIENTE_CIERRE)
        f = SimpleUploadedFile("indice_firmado.pdf", b"%PDF-1.4 firmado", content_type="application/pdf")
        gd.incorporar_indice_firmado(self.exp, f, "Firma electrónica institucional", self.admin)
        self.exp.refresh_from_db()


class IndiceYCierreTests(GDBase):
    def test_indice_se_actualiza_con_orden_y_hash(self):
        d1 = self.subir("a.pdf", b"%PDF-1.4 a")
        h1 = self.exp.indices.get(es_definitivo=False).hash_indice
        d2 = self.subir("b.pdf", b"%PDF-1.4 b")
        ind = self.exp.indices.get(es_definitivo=False)
        self.assertNotEqual(h1, ind.hash_indice)
        self.assertEqual([i["orden"] for i in ind.items], [1, 2])
        self.assertEqual(len(d1.sha256), 64)
        self.assertEqual(len(d2.sha256), 64)
        for campo in ("tipo_documental", "formato", "tamano", "sha256", "referencia", "fecha_documento"):
            self.assertIn(campo, ind.items[0])

    def test_verificar_integridad_detecta_alteracion(self):
        doc = self.subir()
        self.assertTrue(gd.verificar_integridad(self.exp)["integro"])
        from apps.common.storages import gestion_documental_file_storage

        st = gestion_documental_file_storage()
        st.delete(doc.b2_key)
        st.save(doc.b2_key, SimpleUploadedFile("x.pdf", b"ADULTERADO"))
        self.assertFalse(gd.verificar_integridad(self.exp)["integro"])

    def test_cierre_sin_firma_queda_pendiente_y_con_firma_cierra(self):
        self.firmar_y_cerrar()
        self.assertEqual(self.exp.estado, EstadoExpediente.CERRADO)
        self.assertEqual(self.exp.fecha_cierre, timezone.localdate())
        self.assertEqual(self.exp.trd_instrumento_id, self.trd.id)
        self.assertEqual(self.exp.retencion_gestion_anios, 2)
        self.assertEqual(self.exp.fecha_elegibilidad_transferencia.year, self.exp.fecha_cierre.year + 2)
        self.assertEqual(self.exp.fecha_elegibilidad_disposicion.year, self.exp.fecha_cierre.year + 7)
        self.assertTrue(self.exp.indices.filter(es_definitivo=True, firmado=True).exists())

    def test_expediente_cerrado_es_inmutable_para_todos(self):
        self.firmar_y_cerrar()
        with self.assertRaises(ValidationError):
            self.subir("nuevo.pdf", b"%PDF-1.4 n")
        r = self.api.post(
            f"/api/v1/gestion-documental/expedientes/{self.exp.id}/documentos/",
            {"archivo": SimpleUploadedFile("z.pdf", b"%PDF-1.4 z", content_type="application/pdf")},
            format="multipart",
        )
        self.assertEqual(r.status_code, 400)
        r = self.api.patch(
            f"/api/v1/gestion-documental/expedientes/{self.exp.id}/", {"titulo": "cambio"}, format="json"
        )
        self.assertEqual(r.status_code, 400)

    def test_no_se_elimina_expediente(self):
        r = self.api.delete(f"/api/v1/gestion-documental/expedientes/{self.exp.id}/")
        self.assertEqual(r.status_code, 405)

    def test_cierre_exige_documentos_y_tramites_finalizados(self):
        self.assertTrue(gd.validar_cierre(self.exp))  # sin documentos
        self.subir()
        c = corr_svc.radicar_comunicacion(
            entity=self.entity, user=self.admin,
            data={"sentido": "entrada", "canal": "presencial", "asunto": "x", "remitente_nombre": "r",
                  "destinatario_nombre": "d", "naturaleza": "queja", "requiere_respuesta": "si",
                  "secretaria": self.sec},
        )
        corr_svc.vincular_expediente(c, self.exp, self.admin)
        errores = gd.validar_cierre(self.exp)
        self.assertTrue(any("sin finalizar" in e for e in errores))
        with self.assertRaises(ValidationError):
            gd.cerrar_expediente(self.exp, self.admin)

    def test_no_se_cierra_con_clasificacion_pendiente(self):
        self.subir()
        self.exp.pendiente_clasificacion = True
        self.exp.save()
        self.assertTrue(any("clasificación" in e for e in gd.validar_cierre(self.exp)))


class RetencionTests(GDBase):
    def test_anios_calendario_no_365(self):
        t, d = gd.calcular_elegibilidad(date(2024, 2, 29), 1, 2)
        self.assertEqual(t, date(2025, 2, 28))
        self.assertEqual(d, date(2027, 2, 28))
        t, _ = gd.calcular_elegibilidad(date(2020, 3, 1), 4, 0)  # 4 años = 1461 días, no 1460
        self.assertEqual(t, date(2024, 3, 1))

    def test_candidatos_solo_cerrados_y_con_retencion_cumplida(self):
        qs = Expediente.objects.filter(entity=self.entity)
        self.assertEqual(gd.candidatos_retencion(qs), [])  # abierto
        self.exp.estado = EstadoExpediente.CERRADO
        self.exp.fecha_cierre = date(2020, 1, 15)
        self.exp.save()
        r = gd.candidatos_retencion(qs)
        self.assertEqual(len(r), 1)
        self.assertEqual(r[0]["accion_sugerida"], "transferencia_primaria")
        self.assertEqual(r[0]["fecha_elegibilidad_transferencia"], "2022-01-15")
        self.assertEqual(r[0]["fecha_elegibilidad_disposicion"], "2027-01-15")
        self.exp.etapa = EtapaExpediente.CENTRAL
        self.exp.save()
        self.assertEqual(gd.candidatos_retencion(qs), [])  # central aún no cumple
        self.exp.fecha_cierre = date(2010, 1, 1)
        self.exp.save()
        self.assertEqual(gd.candidatos_retencion(qs)[0]["accion_sugerida"], "transferencia_secundaria")
        self.serie.disposicion_final = "E"
        self.serie.save()
        self.assertEqual(gd.candidatos_retencion(qs)[0]["accion_sugerida"], "disposicion_final")

    def test_vencer_retencion_no_elimina_nada(self):
        self.exp.estado = EstadoExpediente.CERRADO
        self.exp.fecha_cierre = date(2000, 1, 1)
        self.exp.save()
        gd.candidatos_retencion(Expediente.objects.all())
        self.assertTrue(Expediente.objects.filter(pk=self.exp.pk).exists())


class TransferenciaTests(GDBase):
    def _transferencia(self):
        t = Transferencia.objects.create(entity=self.entity, tipo="primaria", created_by=self.admin)
        t.expedientes.add(self.exp)
        return t

    def test_rechaza_expediente_abierto_y_sin_acta(self):
        t = self._transferencia()
        errores = gd.validar_transferencia(t)
        self.assertTrue(any("abiertos" in e for e in errores))
        self.assertTrue(any("acta" in e.lower() for e in errores))
        with self.assertRaises(ValidationError):
            gd.ejecutar_transferencia(t, self.admin)

    def test_transferencia_completa_cambia_etapa(self):
        self.firmar_y_cerrar()
        Expediente.objects.filter(pk=self.exp.pk).update(
            fecha_elegibilidad_transferencia=date(2020, 1, 1)
        )
        t = self._transferencia()
        t.b2_key_acta, t.entregado_por, t.recibido_por = "actas/x.pdf", "Archivo gestión", "Archivo central"
        t.save()
        gd.ejecutar_transferencia(t, self.admin)
        self.exp.refresh_from_db()
        self.assertEqual(self.exp.etapa, EtapaExpediente.CENTRAL)
        self.assertEqual(self.exp.fecha_transferencia_central, timezone.localdate())
        with self.assertRaises(ValidationError):  # ya en central: no se incorporan documentos
            gd.ensure_expediente_modificable(self.exp)

    def test_retencion_no_cumplida_bloquea(self):
        self.firmar_y_cerrar()
        t = self._transferencia()
        t.b2_key_acta, t.entregado_por, t.recibido_por = "k", "a", "b"
        t.save()
        self.assertTrue(any("retención no cumplida" in e for e in gd.validar_transferencia(t)))


class TRDVersionTests(GDBase):
    def test_nueva_version_clona_y_preserva_original(self):
        sub = SerieDocumental.objects.create(
            entity=self.entity, codigo="10.1", nombre="Sub", es_subserie=True, parent=self.serie,
            instrumento=self.trd, unidad=self.unidad, retencion_gestion_anios=1,
        )
        nueva = gd.nueva_version_instrumento(self.trd, self.admin)
        self.assertEqual(nueva.estado, EstadoInstrumento.BORRADOR)
        self.assertEqual(nueva.version_anterior_id, self.trd.id)
        self.assertEqual(nueva.series.count(), 2)
        self.assertEqual(self.trd.series.count(), 2)
        hija = nueva.series.get(codigo="10.1")
        self.assertEqual(hija.parent.instrumento_id, nueva.id)
        self.serie.refresh_from_db()
        self.assertEqual(self.serie.instrumento_id, self.trd.id)
        self.assertEqual(sub.retencion_gestion_anios, 1)

    def test_flujos_por_tipo(self):
        pgd = InstrumentoArchivistico.objects.create(entity=self.entity, tipo="pgd", vigencia=2026)
        with self.assertRaises(ValidationError):
            gd.validar_cambio_estado_instrumento(pgd, EstadoInstrumento.INSCRITO_RUSD)
        trd = InstrumentoArchivistico.objects.create(entity=self.entity, tipo="trd", vigencia=2027)
        with self.assertRaises(ValidationError):
            gd.validar_cambio_estado_instrumento(trd, EstadoInstrumento.VIGENTE)  # salta etapas
        trd.acta_comite = "Acta 1"
        gd.validar_cambio_estado_instrumento(trd, EstadoInstrumento.APROBADO_COMITE)

    def test_vigente_reemplaza_pero_conserva(self):
        nueva = gd.nueva_version_instrumento(self.trd, self.admin)
        nueva.estado = EstadoInstrumento.VIGENTE
        nueva.save()
        gd.activar_instrumento_vigente(nueva)
        self.trd.refresh_from_db()
        self.assertEqual(self.trd.estado, EstadoInstrumento.REEMPLAZADO)
        self.assertIsNotNone(self.trd.vigente_hasta)
        self.assertEqual(gd.trd_vigente(self.entity).id, nueva.id)

    def test_import_series_bloqueado_en_version_aprobada(self):
        with self.assertRaises(ValidationError):
            gd.importar_series_excel(self.entity, SimpleUploadedFile("x.xlsx", b""), self.admin, instrumento_id=self.trd.id)


class DisposicionTests(GDBase):
    def test_publicacion_requiere_rusd_e_inventario_y_solo_eliminacion(self):
        from apps.gestion_documental.models import Disposicion

        d = Disposicion.objects.create(entity=self.entity, disposicion_final="E")
        with self.assertRaises(ValidationError):
            gd.publicar_disposicion(d, date(2026, 6, 1), self.admin)
        d.codigo_rusd, d.b2_key_inventario = "RUSD-1", "inv.xlsx"
        d.save()
        gd.publicar_disposicion(d, timezone.localdate(), self.admin)
        self.assertEqual(d.estado, "publicada")
        self.assertGreater((d.fecha_publicacion_fin - d.fecha_publicacion_inicio).days, 80)  # 60 hábiles
        with self.assertRaises(ValidationError):  # no ha terminado la publicación
            gd.aprobar_disposicion_comite(d, acta="A1", fecha=date(2026, 6, 2), actor=self.admin)
        ct = Disposicion.objects.create(entity=self.entity, disposicion_final="CT")
        with self.assertRaises(ValidationError):
            gd.publicar_disposicion(ct, timezone.localdate(), self.admin)

    def test_no_hay_api_de_borrado_de_disposicion(self):
        r = self.api.delete("/api/v1/gestion-documental/disposiciones/1/")
        self.assertIn(r.status_code, (404, 405))
