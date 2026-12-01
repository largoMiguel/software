"""Pruebas — radicación central, distribución, salida, anulación y actos (Acuerdo 001/2024)."""
from __future__ import annotations

import shutil
import tempfile

from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient

from apps.accounts.models import User, UserEntityMembership
from apps.correspondencia import services as svc
from apps.correspondencia.models import (
    ConsecutivoRadicacion,
    Correspondencia,
    EstadoCorrespondencia,
    EstadoEnvio,
    TipoAnexo,
)
from apps.entities.models import Entity, Secretaria
from apps.gestion_documental.models import (
    DocumentoExpediente,
    Expediente,
    SerieDocumental,
    UnidadAdministrativa,
)
from apps.pqrs.models import sumar_dias_habiles

MEDIA = tempfile.mkdtemp()


def _data(**kw):
    base = {
        "sentido": "entrada",
        "canal": "presencial",
        "asunto": "Solicitud de prueba",
        "remitente_nombre": "Ciudadano Uno",
        "destinatario_nombre": "Alcaldía",
        "naturaleza": "peticion_interes_particular",
        "requiere_respuesta": "si",
    }
    base.update(kw)
    return base


@override_settings(MEDIA_ROOT=MEDIA, USE_B2_STORAGE=False)
class BaseCase(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        self.entity = Entity.objects.create(
            name="Entidad", code="E1", slug="entidad-1",
            enable_correspondencia=True, enable_gestion_documental=True, enable_pqrs=True,
        )
        self.otra = Entity.objects.create(
            name="Otra", code="E2", slug="otra", enable_correspondencia=True,
        )
        self.sec = Secretaria.objects.create(entity=self.entity, nombre="Hacienda")
        self.sec2 = Secretaria.objects.create(entity=self.entity, nombre="Planeación")
        g = Group.objects.create(name="admin")
        self.admin = User.objects.create_user(
            email="a@x.com", password="x", entity=self.entity, is_active=True
        )
        self.admin.groups.add(g)
        UserEntityMembership.objects.create(
            user=self.admin, entity=self.entity, role="admin", is_active=True
        )
        self.func = User.objects.create_user(
            email="f@x.com", password="x", entity=self.entity, is_active=True
        )
        self.client_api = APIClient()
        self.client_api.force_authenticate(self.admin)

    def radicar(self, **kw):
        return svc.radicar_comunicacion(entity=self.entity, user=self.admin, data=_data(**kw))


class ConsecutivosTests(BaseCase):
    def test_formato_y_orden_estricto_por_serie(self):
        anio = timezone.localtime().year
        a = self.radicar()
        b = self.radicar()
        s = self.radicar(
            sentido="salida", firmado=True, destinatario_nombre="X", remitente_nombre="Y",
            requiere_respuesta="no", justificacion_sin_respuesta="Salida oficial de prueba",
        )
        self.assertEqual(a.numero_radicado, f"E-{anio}-000001")
        self.assertEqual(b.numero_radicado, f"E-{anio}-000002")
        self.assertEqual(s.numero_radicado, f"S-{anio}-000001")

    def test_consecutivos_independientes_por_entidad(self):
        self.radicar()
        o = svc.radicar_comunicacion(entity=self.otra, user=self.admin, data=_data())
        self.assertTrue(o.numero_radicado.endswith("000001"))

    def test_interna_usa_codigo_dependencia(self):
        u1 = UnidadAdministrativa.objects.create(entity=self.entity, codigo="hac-01", nombre="Hacienda")
        u2 = UnidadAdministrativa.objects.create(
            entity=self.entity, codigo="PLA", nombre="Planeación", secretaria=self.sec2
        )
        c = self.radicar(
            sentido="interna", unidad_emisora=u1, unidad_receptora=u2,
            requiere_respuesta="no", justificacion_sin_respuesta="Memorando informativo interno",
            naturaleza="comunicacion_informativa",
        )
        self.assertRegex(c.numero_radicado, r"^I-\d{4}-HAC01-000001$")
        self.assertEqual(c.secretaria_id, self.sec2.id)

    def test_interna_sin_emisora_falla(self):
        with self.assertRaises(ValidationError):
            self.radicar(sentido="interna")

    def test_salida_sin_firma_falla(self):
        with self.assertRaises(ValidationError):
            self.radicar(sentido="salida", firmado=False)

    def test_inicializa_sin_colision_con_existentes(self):
        anio = timezone.localtime().year
        Correspondencia.objects.create(
            entity=self.entity, numero_radicado=f"E-{anio}-000007", anio=anio, consecutivo=7,
            sentido="entrada", canal="presencial", asunto="x", remitente_nombre="x",
            destinatario_nombre="x", fecha_vencimiento=None,
        )
        ConsecutivoRadicacion.objects.filter(entity=self.entity).delete()
        self.assertEqual(self.radicar().numero_radicado, f"E-{anio}-000008")

    def test_idempotencia_de_integraciones(self):
        a = svc.radicar_comunicacion(entity=self.entity, user=None, data=_data(), idempotency_key="msg-1")
        b = svc.radicar_comunicacion(entity=self.entity, user=None, data=_data(), idempotency_key="msg-1")
        self.assertEqual(a.id, b.id)
        self.assertEqual(Correspondencia.objects.filter(entity=self.entity).count(), 1)

    def test_anonima_y_verbal(self):
        c = self.radicar(anonimo=True, remitente_nombre="", canal="verbal")
        self.assertTrue(c.anonimo)
        self.assertEqual(c.remitente_nombre, "Anónimo")

    def test_contingencia_conserva_fecha_original(self):
        antigua = timezone.now() - timezone.timedelta(days=3)
        with self.assertRaises(ValidationError):
            self.radicar(fecha_recepcion=antigua)
        c = self.radicar(fecha_recepcion=antigua, contingencia=True, contingencia_nota="Caída del sistema")
        self.assertEqual(c.fecha_recepcion, antigua)
        self.assertGreater(c.fecha_radicacion, antigua)


class TerminosTests(BaseCase):
    def test_terminos_legales(self):
        for nat, dias in (
            ("peticion_interes_general", 15), ("solicitud_informacion", 10),
            ("solicitud_documentos", 10), ("consulta", 30),
        ):
            c = self.radicar(naturaleza=nat)
            self.assertEqual(c.dias_habiles_respuesta, dias)
            self.assertEqual(c.fecha_vencimiento, sumar_dias_habiles(c.fecha_recepcion, dias))

    def test_sin_termino_y_especial(self):
        c = self.radicar(tipo_termino="sin_termino", naturaleza="invitacion", requiere_respuesta="pendiente")
        self.assertIsNone(c.fecha_vencimiento)
        e = self.radicar(tipo_termino="especial", dias_habiles_respuesta=5)
        self.assertEqual(e.dias_habiles_respuesta, 5)
        with self.assertRaises(ValidationError):
            self.radicar(tipo_termino="especial")

    def test_no_reinicia_por_reasignacion_y_exige_justificacion_al_modificar(self):
        c = self.radicar(secretaria=self.sec)
        venc = c.fecha_vencimiento
        svc.distribuir(c, principal=self.sec2, actor=self.admin, justificacion="Traslado por competencia")
        c.refresh_from_db()
        self.assertEqual(c.fecha_vencimiento, venc)
        with self.assertRaises(ValidationError):
            svc.cambiar_termino(c, tipo_termino="especial", dias=40, justificacion="", actor=self.admin)
        svc.cambiar_termino(c, tipo_termino="especial", dias=40, justificacion="Ampliación art. 14", actor=self.admin)
        c.refresh_from_db()
        self.assertEqual(c.dias_habiles_respuesta, 40)
        self.assertTrue(c.eventos.filter(tipo="termino").exists())

    def test_no_respuesta_no_puede_evadir_obligacion_legal(self):
        with self.assertRaises(ValidationError):
            self.radicar(requiere_respuesta="no", justificacion_sin_respuesta="No quiero responder esto")
        with self.assertRaises(ValidationError):
            self.radicar(
                naturaleza="invitacion", requiere_respuesta="no", justificacion_sin_respuesta="corta"
            )


class DistribucionTests(BaseCase):
    def test_distribucion_sin_nuevo_radicado(self):
        c = self.radicar()
        self.assertEqual(c.estado, EstadoCorrespondencia.PENDIENTE_DISTRIBUCION)
        numero = c.numero_radicado
        svc.distribuir(c, principal=self.sec, apoyo=[self.sec2], funcionario=self.func, actor=self.admin)
        c.refresh_from_db()
        self.assertEqual(c.numero_radicado, numero)
        self.assertEqual(c.estado, EstadoCorrespondencia.ASIGNADA)
        self.assertEqual(Correspondencia.objects.count(), 1)
        self.assertTrue(c.distribuciones.filter(es_principal=True, secretaria=self.sec).exists())
        self.assertEqual(list(c.dependencias_apoyo.all()), [self.sec2])

    def test_traslado_requiere_justificacion_y_se_conserva_historial(self):
        c = self.radicar(secretaria=self.sec)
        with self.assertRaises(ValidationError):
            svc.distribuir(c, principal=self.sec2, actor=self.admin)
        svc.distribuir(c, principal=self.sec2, actor=self.admin, justificacion="Competencia de Planeación")
        self.assertEqual(c.distribuciones.count(), 2)
        self.assertEqual(c.distribuciones.filter(activa=True, es_principal=True).count(), 1)

    def test_constancia_de_recepcion(self):
        c = self.radicar(secretaria=self.sec, assigned_to=self.func)
        svc.recibir(c, self.func)
        d = c.distribuciones.get(funcionario=self.func)
        self.assertEqual(d.recibido_por_id, self.func.id)
        self.assertIsNotNone(d.fecha_recepcion)

    def test_clasificar_mueve_a_pendiente_distribucion(self):
        c = self.radicar(naturaleza="")
        self.assertEqual(c.estado, EstadoCorrespondencia.PENDIENTE_CLASIFICACION)
        svc.clasificar(
            c, {"naturaleza": "consulta", "requiere_respuesta": "si", "forma_documental": "oficio"}, self.admin
        )
        c.refresh_from_db()
        self.assertEqual(c.estado, EstadoCorrespondencia.PENDIENTE_DISTRIBUCION)
        self.assertEqual(c.dias_habiles_respuesta, 30)


class SalidaAnulacionTests(BaseCase):
    def test_respuesta_con_salida_relacion_y_envio(self):
        ent = self.radicar(secretaria=self.sec, contacto_email="c@x.com")
        sal = svc.radicar_salida(
            ent, entity=self.entity, user=self.admin, data={"canal": "correo", "firmado": True, "contacto_email": "c@x.com"}
        )
        ent.refresh_from_db()
        self.assertTrue(sal.numero_radicado.startswith("S-"))
        self.assertEqual(ent.estado, EstadoCorrespondencia.RESPONDIDA)
        self.assertTrue(ent.relaciones_salientes.filter(destino=sal).exists())
        envio = sal.envios.get()
        self.assertEqual(envio.estado, EstadoEnvio.PENDIENTE)
        svc.registrar_envio(envio, medio="correo_electronico", actor=self.admin)
        envio.refresh_from_db()
        self.assertEqual(envio.estado, EstadoEnvio.ENVIADO)
        self.assertIsNotNone(envio.fecha_envio)

    def test_no_entregado_devuelve_y_reenvio_no_genera_radicado(self):
        ent = self.radicar(secretaria=self.sec)
        sal = svc.radicar_salida(ent, entity=self.entity, user=self.admin, data={"canal": "correo", "firmado": True, "contacto_email": "c@x.com"})
        envio = sal.envios.get()
        svc.registrar_envio(envio, medio="correo_electronico", actor=self.admin)
        svc.registrar_entrega(envio, entregado=False, actor=self.admin, observaciones="Rebote")
        sal.refresh_from_db()
        self.assertEqual(sal.estado, EstadoCorrespondencia.PENDIENTE_INFORMACION)
        self.assertTrue(sal.distribuciones.filter(tipo="devolucion").exists())
        total = Correspondencia.objects.count()
        nuevo = svc.reenviar(envio, self.admin, destinatario_contacto="otro@x.com")
        self.assertEqual(Correspondencia.objects.count(), total)
        self.assertEqual(nuevo.reenvio_de_id, envio.id)

    def test_relacion_muchos_a_muchos(self):
        e1, e2 = self.radicar(secretaria=self.sec), self.radicar(secretaria=self.sec)
        s1 = svc.radicar_salida(e1, entity=self.entity, user=self.admin, data={"canal": "correo", "firmado": True, "contacto_email": "c@x.com"}, entradas_adicionales=[e2])
        self.assertEqual(s1.relaciones_entrantes.count(), 2)
        s2 = svc.radicar_salida(None, entity=self.entity, user=self.admin, data={"canal": "correo", "firmado": True, "destinatario_nombre": "Z", "secretaria": self.sec, "contacto_email": "z@x.com", "asunto": "Complemento"}, )
        svc.relacionar(e1, s2, "respuesta_complementaria", self.admin)
        self.assertEqual(e1.relaciones_salientes.count(), 2)

    def test_anulacion_conserva_numero_y_no_se_reutiliza(self):
        a = self.radicar()
        acta = SimpleUploadedFile("acta.pdf", b"%PDF-1.4 acta", content_type="application/pdf")
        with self.assertRaises(ValidationError):
            svc.anular(a, motivo="Error", justificacion="corta", actor=self.admin, acta_file=acta)
        with self.assertRaises(ValidationError):
            svc.anular(a, motivo="Error", justificacion="Radicado duplicado por error", actor=self.admin, acta_file=None)
        svc.anular(a, motivo="Duplicado", justificacion="Radicado duplicado por error", actor=self.admin, acta_file=acta)
        a.refresh_from_db()
        self.assertEqual(a.estado, EstadoCorrespondencia.ANULADA)
        self.assertEqual(a.anulacion.numero_radicado, a.numero_radicado)
        siguiente = self.radicar()
        self.assertTrue(siguiente.numero_radicado.endswith("000002"))
        with self.assertRaises(ValidationError):
            svc.cambiar_estado(a, EstadoCorrespondencia.EN_TRAMITE, self.admin)
        with self.assertRaises(ValidationError):
            svc.distribuir(a, principal=self.sec, actor=self.admin)

    def test_rectificacion_conserva_valores_y_prohibe_numero_sentido(self):
        c = self.radicar()
        with self.assertRaises(ValidationError):
            svc.rectificar(c, {"sentido": "salida"}, "intento", self.admin)
        with self.assertRaises(ValidationError):
            svc.rectificar(c, {"asunto": "Nuevo"}, "", self.admin)
        svc.rectificar(c, {"asunto": "Asunto corregido"}, "Error de digitación", self.admin)
        ev = c.eventos.filter(tipo="rectificacion").first()
        self.assertEqual(ev.detalle["cambios"]["asunto"]["antes"], "Solicitud de prueba")
        self.assertEqual(ev.detalle["cambios"]["asunto"]["despues"], "Asunto corregido")

    def test_anexos_oficiales_no_se_eliminan_borradores_si(self):
        c = self.radicar()
        f = SimpleUploadedFile("a.pdf", b"%PDF-1.4 a", content_type="application/pdf")
        oficial = svc.upload_anexo(c, uploaded_file=f, tipo=TipoAnexo.SOLICITUD, uploaded_by=self.admin)
        with self.assertRaises(ValidationError):
            svc.delete_anexo(oficial, self.admin)
        f2 = SimpleUploadedFile("b.pdf", b"%PDF-1.4 b", content_type="application/pdf")
        borrador = svc.upload_anexo(c, uploaded_file=f2, tipo=TipoAnexo.BORRADOR, uploaded_by=self.admin)
        svc.delete_anexo(borrador, self.admin)
        self.assertEqual(c.anexos.count(), 1)


class ApiProteccionTests(BaseCase):
    def test_no_hay_delete_ni_cambio_de_sentido(self):
        c = self.radicar(secretaria=self.sec)
        r = self.client_api.delete(f"/api/v1/correspondencia/{c.id}/")
        self.assertEqual(r.status_code, 405)
        r = self.client_api.patch(
            f"/api/v1/correspondencia/{c.id}/",
            {"sentido": "salida", "justificacion": "intento de cambio"}, format="json",
        )
        self.assertEqual(r.status_code, 400)
        c.refresh_from_db()
        self.assertEqual(c.sentido, "entrada")
        r = self.client_api.patch(
            f"/api/v1/correspondencia/{c.id}/",
            {"asunto": "Corregido", "justificacion": "Error tipográfico"}, format="json",
        )
        self.assertEqual(r.status_code, 200)

    def test_crear_y_listar_por_api_y_aislamiento(self):
        r = self.client_api.post(
            "/api/v1/correspondencia/",
            {"sentido": "entrada", "canal": "presencial", "asunto": "API", "remitente_nombre": "Z",
             "destinatario_nombre": "Alcaldía", "naturaleza": "queja", "requiere_respuesta": "si",
             "secretaria_id": self.sec.id},
            format="json",
        )
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.json()["estado"], "distribuida")
        lista = self.client_api.get("/api/v1/correspondencia/").json()
        self.assertEqual(lista["count"], 1)
        otro = User.objects.create_user(email="o@x.com", password="x", entity=self.otra, is_active=True)
        otro.groups.add(Group.objects.get(name="admin"))
        c2 = APIClient()
        c2.force_authenticate(otro)
        self.assertEqual(c2.get("/api/v1/correspondencia/").json()["count"], 0)


class ActosTests(BaseCase):
    def test_consecutivo_anual_por_tipo(self):
        anio = timezone.localdate().year
        a1 = svc.crear_acto(entity=self.entity, user=self.admin, data={"tipo": "decreto", "descripcion": "D1"})
        a2 = svc.crear_acto(entity=self.entity, user=self.admin, data={"tipo": "decreto", "descripcion": "D2"})
        r1 = svc.crear_acto(entity=self.entity, user=self.admin, data={"tipo": "resolucion", "descripcion": "R1"})
        self.assertEqual(a1.numero, f"DEC-{anio}-0001")
        self.assertEqual(a2.numero, f"DEC-{anio}-0002")
        self.assertEqual(r1.numero, f"RES-{anio}-0001")
        rad = self.radicar()
        self.assertNotEqual(a1.numero, rad.numero_radicado)

    def test_notificacion_y_vinculo_expediente(self):
        acto = svc.crear_acto(entity=self.entity, user=self.admin, data={"tipo": "resolucion", "descripcion": "x"})
        n = svc.notificar_acto(acto, actor=self.admin, data={"medio": "correo", "destinatario": "Ciudadano"})
        self.assertEqual(acto.notificaciones.count(), 1)
        self.assertEqual(n.medio, "correo")


class ExpedienteIntegracionTests(BaseCase):
    def _expediente(self):
        serie = SerieDocumental.objects.create(
            entity=self.entity, codigo="10", nombre="Peticiones",
            retencion_gestion_anios=2, retencion_central_anios=5, disposicion_final="CT",
        )
        unidad = UnidadAdministrativa.objects.create(entity=self.entity, codigo="U1", nombre="Hacienda")
        return Expediente.objects.create(
            entity=self.entity, codigo="EXP-1", titulo="Trámite", serie=serie, unidad=unidad
        )

    def test_vinculacion_incorpora_por_referencia_sin_duplicar_archivo(self):
        c = self.radicar(secretaria=self.sec)
        f = SimpleUploadedFile("sol.pdf", b"%PDF-1.4 contenido", content_type="application/pdf")
        anexo = svc.upload_anexo(c, uploaded_file=f, tipo=TipoAnexo.SOLICITUD, uploaded_by=self.admin)
        exp = self._expediente()
        svc.vincular_expediente(c, exp, self.admin)
        doc = DocumentoExpediente.objects.get(expediente=exp)
        self.assertEqual(doc.b2_key, anexo.b2_key)  # misma clave: no se duplica
        self.assertEqual(doc.storage_origen, "correspondencia")
        self.assertEqual(len(doc.sha256), 64)
        # anexos posteriores se incorporan solos y la vinculación es idempotente
        f2 = SimpleUploadedFile("otro.pdf", b"%PDF-1.4 dos", content_type="application/pdf")
        svc.upload_anexo(c, uploaded_file=f2, tipo=TipoAnexo.SOLICITUD, uploaded_by=self.admin)
        svc.vincular_expediente(c, exp, self.admin)
        self.assertEqual(DocumentoExpediente.objects.filter(expediente=exp).count(), 2)
        self.assertEqual(c.expediente_id, exp.id)

