import secrets
import tempfile
import unittest
from pathlib import Path

import almacen_local as almacen


class PruebasAlmacenLocal(unittest.TestCase):
    def setUp(self):
        self.directorio_temporal = tempfile.TemporaryDirectory()
        self.ruta_original = almacen.RUTA_BASE_DATOS
        almacen.RUTA_BASE_DATOS = Path(self.directorio_temporal.name) / "auditoria.sqlite3"
        almacen.inicializar_base_datos()
        self.jefe = almacen.registrar_usuario("jefe_uno", "Clave local segura 123")
        self.usuario = almacen.registrar_usuario("usuario_uno", "Clave local segura 456")
        self.tecnico = almacen.registrar_usuario("tecnico_uno", "Clave local segura 789")
        almacen.actualizar_usuario(self.jefe["id"], self.tecnico["id"], "tecnico", True)

    def tearDown(self):
        almacen.RUTA_BASE_DATOS = self.ruta_original
        self.directorio_temporal.cleanup()

    def test_primer_registro_es_jefe_y_registros_siguientes_son_usuarios(self):
        self.assertEqual(self.jefe["rol"], "jefe")
        self.assertEqual(self.usuario["rol"], "usuario")
        with self.assertRaises(almacen.ErrorAcceso):
            almacen.registrar_usuario("corto", "clave corta")

    def test_solicitud_de_rol_requiere_aprobacion_del_jefe(self):
        solicitado = almacen.registrar_usuario(
            "solicita_tecnico",
            "Clave local segura 321",
            "tecnico",
        )
        self.assertEqual(solicitado["rol"], "usuario")
        self.assertEqual(solicitado["solicitud_rol_estado"], "pendiente")
        with self.assertRaisesRegex(almacen.ErrorAcceso, "Solo el jefe"):
            almacen.resolver_solicitud_rol(
                self.usuario["id"],
                solicitado["id"],
                True,
            )

        aprobado = almacen.resolver_solicitud_rol(
            self.jefe["id"],
            solicitado["id"],
            True,
        )
        self.assertEqual(aprobado["rol"], "tecnico")
        self.assertEqual(aprobado["solicitud_rol_estado"], "aprobada")

    def test_sesion_persistente_se_autentica_revoca_y_se_invalida_al_cambiar_clave(self):
        token = secrets.token_urlsafe(32)
        almacen.crear_sesion_persistente(self.usuario["id"], token)
        self.assertEqual(
            almacen.autenticar_sesion_persistente(token)["id"],
            self.usuario["id"],
        )
        self.assertIsNone(almacen.autenticar_sesion_persistente(token + "alterado"))

        almacen.revocar_sesion_persistente(token)
        self.assertIsNone(almacen.autenticar_sesion_persistente(token))

        token = secrets.token_urlsafe(32)
        almacen.crear_sesion_persistente(self.usuario["id"], token)
        almacen.cambiar_contrasena(
            self.usuario["id"],
            "Clave local segura 456",
            "Otra clave segura 123",
        )
        self.assertIsNone(almacen.autenticar_sesion_persistente(token))

    def test_sesion_persistente_expirada_no_autentica(self):
        token = secrets.token_urlsafe(32)
        almacen.crear_sesion_persistente(self.usuario["id"], token)
        with almacen._conexion() as conexion:
            conexion.execute(
                "UPDATE sesiones SET expira_en = ?",
                ("2000-01-01T00:00:00+00:00",),
            )
        self.assertIsNone(almacen.autenticar_sesion_persistente(token))

    def test_validacion_de_texto_rechaza_contenido_de_script(self):
        for texto in (
            "<script>alert(1)</script>",
            '<img src=x onerror="alert(1)">',
            "javascript:alert(1)",
        ):
            with self.subTest(texto=texto), self.assertRaises(almacen.ErrorAcceso):
                almacen.validar_texto_plano(texto, "Criterio", 2000)

    def test_autenticacion_devuelve_cuenta_sin_hash_ni_sal(self):
        autenticado = almacen.autenticar_usuario("JEFE_UNO", "Clave local segura 123")
        self.assertEqual(autenticado["id"], self.jefe["id"])
        self.assertNotIn("hash_clave", autenticado)
        self.assertNotIn("sal", autenticado)
        with self.assertRaisesRegex(almacen.ErrorAcceso, "incorrectos"):
            almacen.autenticar_usuario("jefe_uno", "contraseña incorrecta")

    def test_solo_jefe_puede_cambiar_roles_y_cuentas(self):
        with self.assertRaises(almacen.ErrorAcceso):
            almacen.actualizar_usuario(self.usuario["id"], self.tecnico["id"], "tecnico", True)
        with self.assertRaisesRegex(almacen.ErrorAcceso, "No puedes quitarte"):
            almacen.actualizar_usuario(self.jefe["id"], self.jefe["id"], "usuario", True)
        with self.assertRaisesRegex(almacen.ErrorAcceso, "No puedes quitarte"):
            almacen.actualizar_usuario(self.jefe["id"], self.jefe["id"], "jefe", False)

        almacen.actualizar_usuario(self.jefe["id"], self.usuario["id"], "jefe", True)
        self.assertEqual(almacen.obtener_usuario(self.usuario["id"])["rol"], "jefe")

    def test_el_jefe_controla_prompts_compartidos_y_cada_usuario_los_propios(self):
        prompt_compartido = almacen.guardar_prompt(
            self.jefe["id"],
            "Verificar nombre",
            "Compara los nombres completos.",
            compartir=True,
        )
        prompt_privado = almacen.guardar_prompt(
            self.jefe["id"],
            "Notas privadas",
            "Compara las notas privadas.",
        )
        prompt_usuario = almacen.guardar_prompt(
            self.usuario["id"],
            "Comparar fechas",
            "Compara las fechas.",
        )

        ids_usuario = {item["id"] for item in almacen.listar_prompts(self.usuario["id"])}
        ids_jefe = {item["id"] for item in almacen.listar_prompts(self.jefe["id"])}
        self.assertIn(prompt_compartido, ids_usuario)
        self.assertNotIn(prompt_privado, ids_usuario)
        self.assertNotIn(prompt_usuario, ids_jefe)
        self.assertNotIn(prompt_privado, ids_usuario)

        with self.assertRaises(almacen.ErrorAcceso):
            almacen.guardar_prompt(
                self.usuario["id"],
                "Compartir no permitido",
                "Contenido",
                compartir=True,
            )
        with self.assertRaises(almacen.ErrorAcceso):
            almacen.eliminar_prompt(self.usuario["id"], prompt_compartido)
        with self.assertRaises(almacen.ErrorAcceso):
            almacen.listar_prompts(self.tecnico["id"])

        almacen.guardar_prompt(
            self.jefe["id"],
            "Verificar nombre actualizado",
            "Compara nombres y apellidos.",
            prompt_id=prompt_compartido,
            compartir=True,
        )
        self.assertEqual(
            next(
                item["contenido"]
                for item in almacen.listar_prompts(self.usuario["id"])
                if item["id"] == prompt_compartido
            ),
            "Compara nombres y apellidos.",
        )

    def test_historial_es_propietario_y_jefe_solo_y_tecnico_no_accede(self):
        resultados = [
            {
                "documento": "revision.pdf",
                "criterio": "Compara la identificación.",
                "estado": "correcto",
                "detalle": "Coincide.",
                "evidencia_referencia": "ID: 123",
                "evidencia_evaluada": "ID: 123",
                "texto_completo_del_documento": "No se guarda este campo",
            }
        ]
        id_usuario = almacen.guardar_auditoria(self.usuario["id"], "referencia.pdf", resultados)
        almacen.guardar_auditoria(self.jefe["id"], "referencia_jefe.pdf", resultados)

        historial_usuario = almacen.listar_auditorias(self.usuario["id"])
        historial_jefe = almacen.listar_auditorias(self.jefe["id"])
        self.assertEqual([item["id"] for item in historial_usuario], [id_usuario])
        self.assertEqual(len(historial_jefe), 2)
        self.assertNotIn(
            "texto_completo_del_documento",
            historial_usuario[0]["resultados"][0],
        )

        with self.assertRaises(almacen.ErrorAcceso):
            almacen.listar_auditorias(self.tecnico["id"])
        with self.assertRaises(almacen.ErrorAcceso):
            almacen.guardar_auditoria(self.tecnico["id"], "referencia.pdf", resultados)
        auditoria_jefe = next(
            item for item in historial_jefe if item["id"] != id_usuario
        )
        with self.assertRaises(almacen.ErrorAcceso):
            almacen.eliminar_auditoria(self.usuario["id"], auditoria_jefe["id"])

        almacen.eliminar_auditoria(self.jefe["id"], id_usuario)
        self.assertEqual(almacen.listar_auditorias(self.usuario["id"]), [])

    def test_tecnico_es_el_unico_que_modifica_ajustes(self):
        with self.assertRaises(almacen.ErrorAcceso):
            almacen.guardar_ajustes(self.usuario["id"], {"modelo_ollama": "local-model"})
        with self.assertRaises(almacen.ErrorAcceso):
            almacen.guardar_ajustes(self.jefe["id"], {"modelo_ollama": "local-model"})
        with self.assertRaises(almacen.ErrorAcceso):
            almacen.guardar_ajustes(self.tecnico["id"], {"clave_desconocida": "valor"})

        almacen.guardar_ajustes(
            self.tecnico["id"],
            {"modelo_ollama": "local-model", "idioma_ocr": "spa"},
        )
        self.assertEqual(almacen.obtener_ajuste("modelo_ollama"), "local-model")
        self.assertEqual(almacen.obtener_ajuste("idioma_ocr"), "spa")

    def test_cambiar_contrasena_requiere_la_actual(self):
        with self.assertRaisesRegex(almacen.ErrorAcceso, "actual no es correcta"):
            almacen.cambiar_contrasena(self.usuario["id"], "incorrecta", "Otra clave segura 123")
        almacen.cambiar_contrasena(
            self.usuario["id"],
            "Clave local segura 456",
            "Otra clave segura 123",
        )
        with self.assertRaises(almacen.ErrorAcceso):
            almacen.autenticar_usuario("usuario_uno", "Clave local segura 456")
        self.assertEqual(
            almacen.autenticar_usuario("usuario_uno", "Otra clave segura 123")["id"],
            self.usuario["id"],
        )

    def test_cuenta_desactivada_no_puede_iniciar_sesion(self):
        almacen.actualizar_usuario(self.jefe["id"], self.usuario["id"], "usuario", False)
        with self.assertRaisesRegex(almacen.ErrorAcceso, "desactivada"):
            almacen.autenticar_usuario("usuario_uno", "Clave local segura 456")


if __name__ == "__main__":
    unittest.main()
