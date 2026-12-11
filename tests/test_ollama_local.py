import json
import unittest
from unittest.mock import Mock, patch

from ollama_local import (
    MAXIMO_TEXTO_POR_DOCUMENTO,
    URL_LOCAL_OLLAMA,
    ErrorOllama,
    comparar_documentos,
    listar_modelos,
)


class PruebasOllamaLocal(unittest.TestCase):
    def test_lista_solo_modelos_del_servicio_local(self):
        respuesta = Mock()
        respuesta.json.return_value = {"models": [{"name": "qwen-local"}, {"name": "llama-local"}]}
        respuesta.raise_for_status.return_value = None

        with patch("ollama_local.SESION_LOCAL.get", return_value=respuesta) as solicitud:
            modelos = listar_modelos()

        self.assertEqual(modelos, ["llama-local", "qwen-local"])
        self.assertEqual(solicitud.call_args.args[0], f"{URL_LOCAL_OLLAMA}/api/tags")

    def test_compara_y_valida_esquema_de_salida(self):
        salida_modelo = {
            "estado": "incorrecto",
            "detalle": "El importe no coincide.",
            "evidencia_referencia": "Total 100",
            "evidencia_evaluada": "Total 120",
        }
        respuesta = Mock()
        respuesta.json.return_value = {"message": {"content": json.dumps(salida_modelo)}}
        respuesta.raise_for_status.return_value = None

        with patch("ollama_local.SESION_LOCAL.post", return_value=respuesta) as solicitud:
            resultado = comparar_documentos(
                "Compara el importe",
                "base.txt",
                "Total 100",
                "revision.txt",
                "Total 120",
                "qwen-local",
            )

        self.assertEqual(resultado, salida_modelo)
        self.assertEqual(solicitud.call_args.args[0], f"{URL_LOCAL_OLLAMA}/api/chat")
        self.assertIn("no confiable", solicitud.call_args.kwargs["json"]["messages"][0]["content"])

    def test_rechaza_documentos_demasiado_grandes_sin_llamar_red(self):
        texto = "x" * (MAXIMO_TEXTO_POR_DOCUMENTO + 1)

        with patch("ollama_local.SESION_LOCAL.post") as solicitud:
            with self.assertRaisesRegex(ErrorOllama, "supera el límite"):
                comparar_documentos("Compara", "base.txt", texto, "otro.txt", "texto", "qwen-local")

        solicitud.assert_not_called()

    def test_rechaza_estado_de_modelo_no_admitido(self):
        respuesta = Mock()
        respuesta.json.return_value = {
            "message": {
                "content": json.dumps(
                    {
                        "estado": "desconocido",
                        "detalle": "resultado",
                        "evidencia_referencia": "",
                        "evidencia_evaluada": "",
                    }
                )
            }
        }
        respuesta.raise_for_status.return_value = None

        with patch("ollama_local.SESION_LOCAL.post", return_value=respuesta):
            with self.assertRaisesRegex(ErrorOllama, "estado de auditoría desconocido"):
                comparar_documentos("Compara", "base.txt", "uno", "otro.txt", "dos", "qwen-local")

    def test_no_acepta_conclusion_con_citas_inventadas(self):
        respuesta = Mock()
        respuesta.json.return_value = {
            "message": {
                "content": json.dumps(
                    {
                        "estado": "correcto",
                        "detalle": "Coinciden.",
                        "evidencia_referencia": "frase inventada",
                        "evidencia_evaluada": "otra frase inventada",
                    }
                )
            }
        }
        respuesta.raise_for_status.return_value = None

        with patch("ollama_local.SESION_LOCAL.post", return_value=respuesta):
            resultado = comparar_documentos("Compara", "base.txt", "uno", "otro.txt", "dos", "qwen-local")

        self.assertEqual(resultado["estado"], "no_verificable")
        self.assertEqual(resultado["evidencia_referencia"], "")

    def test_sesion_local_ignora_proxies_del_entorno(self):
        from ollama_local import SESION_LOCAL

        self.assertFalse(SESION_LOCAL.trust_env)


if __name__ == "__main__":
    unittest.main()
