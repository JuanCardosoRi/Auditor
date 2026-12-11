import csv
import io
import unittest
from unittest.mock import patch

import pymupdf
from docx import Document
from openpyxl import Workbook
from PIL import Image

import documentos
from documentos import ErrorDocumento, extraer_texto


class PruebasExtraccionDocumental(unittest.TestCase):
    def test_extrae_texto_y_markdown(self):
        resultado = extraer_texto("nota.md", "# Hallazgo\nImporte: 120".encode("utf-8"))
        self.assertIn("Importe: 120", resultado)

    def test_extrae_celdas_csv(self):
        contenido = "campo;valor\nestado;aprobado\n".encode("utf-8")
        resultado = extraer_texto("datos.csv", contenido)
        self.assertIn("estado | aprobado", resultado)

    def test_extrae_texto_de_pdf(self):
        documento = pymupdf.open()
        pagina = documento.new_page()
        pagina.insert_text((72, 72), "Factura de prueba 456")
        contenido = documento.tobytes()
        documento.close()

        resultado = extraer_texto("factura.pdf", contenido)
        self.assertIn("Factura de prueba 456", resultado)

    def test_extrae_parrafos_y_tablas_docx(self):
        documento = Document()
        documento.add_paragraph("Contrato de prueba")
        tabla = documento.add_table(rows=1, cols=2)
        tabla.rows[0].cells[0].text = "Total"
        tabla.rows[0].cells[1].text = "300"
        salida = io.BytesIO()
        documento.save(salida)

        resultado = extraer_texto("contrato.docx", salida.getvalue())
        self.assertIn("Contrato de prueba", resultado)
        self.assertIn("Total | 300", resultado)

    def test_extrae_celdas_xlsx(self):
        libro = Workbook()
        hoja = libro.active
        hoja.title = "Resumen"
        hoja.append(["Cuenta", "Saldo"])
        hoja.append(["A-10", 300])
        salida = io.BytesIO()
        libro.save(salida)

        resultado = extraer_texto("resumen.xlsx", salida.getvalue())
        self.assertIn("Hoja: Resumen", resultado)
        self.assertIn("A-10 | 300", resultado)

    def test_ocr_de_imagen_usa_motor_local(self):
        imagen = Image.new("RGB", (10, 10), color="white")
        salida = io.BytesIO()
        imagen.save(salida, format="PNG")

        with patch("documentos.pytesseract.image_to_string", return_value="Texto OCR local"):
            resultado = extraer_texto("captura.png", salida.getvalue())

        self.assertEqual(resultado, "Texto OCR local")

    def test_rechaza_extension_no_admitida(self):
        with self.assertRaisesRegex(ErrorDocumento, "Formato no admitido"):
            extraer_texto("presentacion.pptx", b"contenido")

    def test_informa_cuando_el_texto_no_es_utf8(self):
        with self.assertRaisesRegex(ErrorDocumento, "No se pudo procesar"):
            extraer_texto("nota.txt", b"\xff")

    def test_rechaza_archivos_mayores_al_limite(self):
        with patch.object(documentos, "TAMANO_MAXIMO_ARCHIVO", 3):
            with self.assertRaisesRegex(ErrorDocumento, "50 MB"):
                extraer_texto("nota.txt", b"texto")


if __name__ == "__main__":
    unittest.main()
