import unittest

from reportes import generar_reporte_pdf


class PruebasReporte(unittest.TestCase):
    def test_genera_pdf_con_evidencia_y_acentos(self):
        contenido = generar_reporte_pdf(
            [
                {
                    "estado": "correcto",
                    "documento": "Revisión.docx",
                    "criterio": "Compara la identificación",
                    "detalle": "La identificación coincide.",
                    "evidencia_referencia": "Número: 12345",
                    "evidencia_evaluada": "Número: 12345",
                }
            ],
            "Referencia.pdf",
        )

        self.assertTrue(contenido.startswith(b"%PDF-"))


if __name__ == "__main__":
    unittest.main()
