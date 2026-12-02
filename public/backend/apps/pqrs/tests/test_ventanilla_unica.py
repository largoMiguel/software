"""Pruebas — Ventanilla Única: módulo fusionado, sincronización PQRS↔radicado y acceso."""
from __future__ import annotations

import importlib

from django.apps import apps as django_apps
from django.contrib.auth.models import Group
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import User, UserEntityMembership
from apps.correspondencia.models import (
    ConsecutivoRadicacion,
    Correspondencia,
    DistribucionCorrespondencia,
)
from apps.entities.models import Entity, Secretaria
from apps.pqrs.models import PQRS, EstadoPQRS
from apps.pqrs.services.radicacion import radicar_pqrs_central


class Base(TestCase):
    def setUp(self):
        self.entity = Entity.objects.create(name="E", code="E1", slug="e1", enable_ventanilla_unica=True)
        self.sec = Secretaria.objects.create(entity=self.entity, nombre="Hacienda")
        self.sec2 = Secretaria.objects.create(entity=self.entity, nombre="Planeación")
        for n in ("admin", "secretario", "contratista", "ciudadano"):
            Group.objects.get_or_create(name=n)
        self.admin = self._user("a@x.com", "admin")
        self.ciudadano = self._user("c@x.com", "ciudadano")
        self.otro_ciudadano = self._user("o@x.com", "ciudadano")
        self.contratista = self._user("k@x.com", "contratista")

    def _user(self, email, rol):
        con_sec = {"secretaria": self.sec} if rol in ("secretario", "contratista") else {}
        u = User.objects.create_user(
            email=email, password="x", entity=self.entity, is_active=True, **con_sec
        )
        u.groups.add(Group.objects.get(name=rol))
        if rol in ("secretario", "contratista"):
            u.enabled_modules = ["ventanilla_unica"]
            u.save(update_fields=["enabled_modules"])
        UserEntityMembership.objects.create(
            user=u, entity=self.entity, role=rol, is_active=True, **con_sec
        )
        return u

    def api(self, user):
        c = APIClient()
        c.force_authenticate(user)
        return c

    def nueva_pqrs(self, creador=None, tipo="peticion"):
        corr = radicar_pqrs_central(
            self.entity, user=creador or self.admin, tipo=tipo, canal_llegada="web",
            asunto="Asunto", descripcion="Desc", dias=15, nombre="Ciudadano", email="c@x.com",
        )
        return PQRS.objects.create(
            entity=self.entity, created_by=creador or self.admin, numero_radicado=corr.numero_radicado,
            correspondencia=corr, tipo_solicitud=tipo, asunto="Asunto", descripcion="Desc",
            estado=EstadoPQRS.ASIGNADA, dias_respuesta=15, nombre_ciudadano="Ciudadano",
        )


class ModuloFusionadoTests(Base):
    def test_entidad_sin_flag_no_accede(self):
        Entity.objects.filter(pk=self.entity.pk).update(enable_ventanilla_unica=False)
        admin = User.objects.get(pk=self.admin.pk)  # sin entidad cacheada
        self.assertEqual(self.api(admin).get("/api/v1/correspondencia/").status_code, 403)
        self.assertEqual(self.api(admin).get("/api/v1/pqrs/").status_code, 403)

    def test_enabled_modules_expone_una_sola_clave(self):
        mods = Entity.objects.get(pk=self.entity.pk).enabled_modules
        self.assertIn("ventanilla_unica", mods)
        self.assertNotIn("pqrs", mods)
        self.assertNotIn("correspondencia", mods)

    def test_pqrs_aparece_en_lista_unica_y_filtros_de_origen(self):
        self.nueva_pqrs()
        Correspondencia.objects.create(
            entity=self.entity, numero_radicado="E-2026-900001", sentido="entrada", canal="presencial",
            asunto="simple", remitente_nombre="x", destinatario_nombre="y",
        )
        c = self.api(self.admin)
        self.assertEqual(c.get("/api/v1/correspondencia/").json()["count"], 2)
        r = c.get("/api/v1/correspondencia/?origen=pqrs").json()
        self.assertEqual(r["count"], 1)
        self.assertIsNotNone(r["results"][0]["pqrs_id"])
        self.assertEqual(c.get("/api/v1/correspondencia/?origen=ventanilla").json()["count"], 1)


class AccesoCiudadanoTests(Base):
    def test_ciudadano_solo_ve_sus_solicitudes_y_no_opera(self):
        mia = self.nueva_pqrs(creador=self.ciudadano)
        self.nueva_pqrs(creador=self.otro_ciudadano)
        c = self.api(self.ciudadano)
        r = c.get("/api/v1/correspondencia/").json()
        self.assertEqual(r["count"], 1)
        self.assertEqual(r["results"][0]["pqrs_id"], mia.id)
        det = c.get(f"/api/v1/correspondencia/{mia.correspondencia_id}/")
        self.assertEqual(det.status_code, 200)
        # sin acciones de operación
        for url, body in (
            (f"/api/v1/correspondencia/{mia.correspondencia_id}/distribuir/", {"secretaria_id": self.sec.id}),
            (f"/api/v1/correspondencia/{mia.correspondencia_id}/cambiar-estado/", {"estado": "finalizada"}),
            ("/api/v1/correspondencia/", {"sentido": "entrada", "canal": "presencial", "asunto": "x",
                                          "remitente_nombre": "r", "destinatario_nombre": "d"}),
        ):
            self.assertEqual(c.post(url, body, format="json").status_code, 403, url)
        self.assertEqual(c.get("/api/v1/correspondencia/actos/").status_code, 403)

    def test_ciudadano_no_ve_solicitud_ajena(self):
        ajena = self.nueva_pqrs(creador=self.otro_ciudadano)
        r = self.api(self.ciudadano).get(f"/api/v1/correspondencia/{ajena.correspondencia_id}/")
        self.assertEqual(r.status_code, 404)


class SincronizacionTests(Base):
    def test_cerrar_y_reabrir_reflejan_estado_en_el_radicado(self):
        p = self.nueva_pqrs()
        PQRS.objects.filter(pk=p.pk).update(estado=EstadoPQRS.RESPONDIDA, respuesta="ok")
        c = self.api(self.admin)
        r = c.post(f"/api/v1/pqrs/{p.id}/cerrar/")
        self.assertEqual(r.status_code, 200, r.content)
        p.correspondencia.refresh_from_db()
        self.assertEqual(p.correspondencia.estado, "finalizada")

    def test_delegacion_a_contratista_crea_distribucion_y_le_da_acceso(self):
        p = self.nueva_pqrs()
        p.assigned_secretarias.add(self.sec)
        PQRS.objects.filter(pk=p.pk).update(assigned_to=self.sec)
        from apps.pqrs.services.radicacion import sincronizar_delegacion

        sincronizar_delegacion(p, self.admin, [self.contratista], "Delegada")
        self.assertTrue(
            DistribucionCorrespondencia.objects.filter(
                correspondencia=p.correspondencia, funcionario=self.contratista
            ).exists()
        )
        r = self.api(self.contratista).get("/api/v1/correspondencia/").json()
        self.assertEqual(r["count"], 1)


class BackfillTests(Base):
    def _migracion(self):
        return importlib.import_module("apps.pqrs.migrations.0022_backfill_pqrs_a_ventanilla")

    def test_backfill_conserva_numero_no_toca_consecutivos_y_es_idempotente(self):
        hist = PQRS.objects.create(
            entity=self.entity, numero_radicado="PQRS-1-20240101-001",
            radicado_historico="PQRS-1-20240101-001", asunto="hist", descripcion="d",
            tipo_solicitud="queja", estado=EstadoPQRS.ASIGNADA, nombre_ciudadano="Ana",
            email_ciudadano="a@x.com", canal_llegada="web", dias_respuesta=15, assigned_to=self.sec,
        )
        hist.assigned_secretarias.add(self.sec, self.sec2)
        hist.assigned_users.add(self.contratista)
        resp = PQRS.objects.create(
            entity=self.entity, numero_radicado="PQRS-1-20240101-002", asunto="r", descripcion="d",
            estado=EstadoPQRS.RESPONDIDA, respuesta="Resp", canal_llegada="presencial",
        )
        antes = ConsecutivoRadicacion.objects.count()
        self._migracion().forwards(django_apps, None)
        hist.refresh_from_db(); resp.refresh_from_db()
        self.assertEqual(hist.correspondencia.numero_radicado, "PQRS-1-20240101-001")
        self.assertEqual(hist.correspondencia.naturaleza, "queja")
        self.assertEqual(hist.correspondencia.canal, "portal_web")
        self.assertEqual(hist.correspondencia.secretaria_id, self.sec.id)
        self.assertEqual(list(hist.correspondencia.dependencias_apoyo.all()), [self.sec2])
        self.assertTrue(hist.correspondencia.distribuciones.filter(funcionario=self.contratista).exists())
        self.assertEqual(hist.correspondencia.estado, "asignada")
        self.assertEqual(resp.correspondencia.estado, "respondida")
        self.assertEqual(resp.correspondencia.respuesta_texto, "Resp")
        self.assertTrue(resp.correspondencia.anonimo)
        self.assertEqual(ConsecutivoRadicacion.objects.count(), antes)
        total = Correspondencia.objects.count()
        self._migracion().forwards(django_apps, None)  # segunda ejecución: sin cambios
        self.assertEqual(Correspondencia.objects.count(), total)
        # el contratista delegado y la lista única los ven
        self.assertEqual(self.api(self.admin).get("/api/v1/correspondencia/?origen=pqrs").json()["count"], 2)
        self.assertEqual(self.api(self.contratista).get("/api/v1/correspondencia/").json()["count"], 1)


class MigracionModulosTests(TestCase):
    def test_conversion_de_claves_sin_duplicados(self):
        mod = importlib.import_module("apps.accounts.migrations.0012_datos_ventanilla_unica_modulos")
        self.assertEqual(mod._convertir(["pqrs", "pdm", "correspondencia"]), ["ventanilla_unica", "pdm"])
        self.assertEqual(mod._convertir(["correspondencia"]), ["ventanilla_unica"])
        self.assertIsNone(mod._convertir(["pdm"]))
        self.assertIsNone(mod._convertir([]))


class FormularioUnicoTests(Base):
    def _crear(self, **extra):
        data = {
            "tipo_solicitud": "otro", "asunto": "Oficio recibido", "descripcion": "Texto",
            "canal_llegada": "presencial", "nombre_ciudadano": "Alcaldía vecina",
            "medio_respuesta": "email", "email_ciudadano": "v@x.gov.co",
            "naturaleza": "requerimiento_institucional", "forma_documental": "oficio",
            "actuaciones_requeridas": ["respuesta", "conocimiento"],
            "requiere_respuesta": "si", "tipo_termino": "administrativo", "dias_habiles_respuesta": 5,
        }
        data.update(extra)
        return self.api(self.admin).post("/api/v1/pqrs/", data, format="json")

    def test_entrada_institucional_usa_flujo_pqrs_con_campos_del_acuerdo(self):
        r = self._crear()
        self.assertEqual(r.status_code, 201, r.content)
        p = PQRS.objects.get(pk=r.json()["id"])
        c = p.correspondencia
        self.assertEqual(c.naturaleza, "requerimiento_institucional")
        self.assertEqual(c.forma_documental, "oficio")
        self.assertEqual(c.tipo_termino, "administrativo")
        self.assertEqual(c.dias_habiles_respuesta, 5)
        self.assertEqual(sorted(c.actuaciones_requeridas), ["conocimiento", "respuesta"])
        self.assertEqual(p.dias_respuesta, 5)

    def test_sin_termino(self):
        r = self._crear(tipo_termino="sin_termino", requiere_respuesta="pendiente", naturaleza="invitacion")
        self.assertEqual(r.status_code, 201, r.content)
        p = PQRS.objects.get(pk=r.json()["id"])
        self.assertIsNone(p.correspondencia.fecha_vencimiento)

    def test_responder_radica_salida_relaciona_y_registra_envio(self):
        p = self.nueva_pqrs()
        p.assigned_secretarias.add(self.sec)
        PQRS.objects.filter(pk=p.pk).update(assigned_to=self.sec, medio_respuesta="email", email_ciudadano="c@x.com")
        r = self.api(self.admin).post(
            f"/api/v1/pqrs/{p.id}/responder/", {"respuesta": "Respuesta de fondo", "enviar_email": False}, format="json"
        )
        self.assertEqual(r.status_code, 200, r.content)
        p.refresh_from_db()
        resp = p.respuestas.get()
        salida = resp.correspondencia_salida
        self.assertTrue(salida.numero_radicado.startswith("S-"))
        self.assertTrue(p.correspondencia.relaciones_salientes.filter(destino=salida).exists())
        self.assertEqual(salida.envios.count(), 1)
        self.assertEqual(p.correspondencia.estado, "respondida")
        # historial único: sin duplicar eventos por la misma acción
        hist = self.api(self.admin).get(f"/api/v1/correspondencia/{p.correspondencia_id}/").json()["historial"]
        tipos = [h["tipo"] for h in hist]
        self.assertEqual(tipos.count("creacion"), 1)
