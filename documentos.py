import csv
import io
import os
from pathlib import Path
from zipfile import BadZipFile

import pymupdf
import pytesseract
from docx import Document
from docx.opc.exceptions import OpcError, PackageNotFoundError
from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException
from PIL import Image


EXTENSIONES_ADMITIDAS = ("pdf", "docx", "xlsx", "csv", "txt", "md", "png", "jpg", "jpeg")
TAMANO_MAXIMO_ARCHIVO = 50 * 1024 * 1024
MAXIMO_PAGINAS_PDF = 100
RUTA_TESSERACT = os.getenv("TESSERACT_CMD")
if RUTA_TESSERACT:
    pytesseract.pytesseract.tesseract_cmd = RUTA_TESSERACT


class ErrorDocumento(ValueError):
    pass


def extraer_texto(nombre, contenido, idioma_ocr="spa+eng", ruta_tesseract=""):
    extension = Path(nombre).suffix.lower().lstrip(".")
    if extension not in EXTENSIONES_ADMITIDAS:
        raise ErrorDocumento(f"Formato no admitido: {extension or 'sin extensión'}.")
    if not contenido:
        raise ErrorDocumento(f"El archivo '{nombre}' está vacío.")
    if len(contenido) > TAMANO_MAXIMO_ARCHIVO:
        raise ErrorDocumento(f"'{nombre}' supera el límite local de 50 MB.")

    extractores = {
        "pdf": _extraer_pdf,
        "docx": _extraer_docx,
        "xlsx": _extraer_xlsx,
        "csv": _extraer_csv,
        "txt": _extraer_texto_plano,
        "md": _extraer_texto_plano,
        "png": _extraer_imagen,
        "jpg": _extraer_imagen,
        "jpeg": _extraer_imagen,
    }
    pytesseract.pytesseract.tesseract_cmd = ruta_tesseract or RUTA_TESSERACT or "tesseract"
    try:
        texto = extractores[extension](contenido, idioma_ocr).strip()
    except ErrorDocumento:
        raise
    except (
        BadZipFile,
        csv.Error,
        Image.DecompressionBombError,
        InvalidFileException,
        OpcError,
        PackageNotFoundError,
        UnicodeError,
        OSError,
        RuntimeError,
        ValueError,
    ) as error:
        raise ErrorDocumento(f"No se pudo procesar '{nombre}': {error}") from error
    if not texto:
        raise ErrorDocumento(f"No se encontró texto legible en '{nombre}'.")
    return texto


def _extraer_pdf(contenido, idioma_ocr):
    partes = []
    with pymupdf.open(stream=contenido, filetype="pdf") as documento:
        if documento.page_count > MAXIMO_PAGINAS_PDF:
            raise ErrorDocumento(
                f"El PDF tiene {documento.page_count} páginas; el límite local es {MAXIMO_PAGINAS_PDF}."
            )
        for numero, pagina in enumerate(documento, start=1):
            texto = pagina.get_text("text").strip()
            if not texto:
                pixmap = pagina.get_pixmap(matrix=pymupdf.Matrix(2, 2), alpha=False)
                imagen = Image.open(io.BytesIO(pixmap.tobytes("png"))).convert("RGB")
                texto = pytesseract.image_to_string(imagen, lang=idioma_ocr).strip()
            if texto:
                partes.append(f"Página {numero}:\n{texto}")
    return "\n\n".join(partes)


def _extraer_docx(contenido, idioma_ocr):
    documento = Document(io.BytesIO(contenido))
    partes = [parrafo.text.strip() for parrafo in documento.paragraphs if parrafo.text.strip()]
    for tabla in documento.tables:
        for fila in tabla.rows:
            celdas = [celda.text.strip() for celda in fila.cells]
            if any(celdas):
                partes.append(" | ".join(celdas))
    return "\n".join(partes)


def _extraer_xlsx(contenido, idioma_ocr):
    libro = load_workbook(io.BytesIO(contenido), read_only=True, data_only=False)
    partes = []
    try:
        for hoja in libro.worksheets:
            partes.append(f"Hoja: {hoja.title}")
            for fila in hoja.iter_rows(values_only=True):
                valores = [str(valor).strip() for valor in fila if valor is not None]
                if valores:
                    partes.append(" | ".join(valores))
    finally:
        libro.close()
    return "\n".join(partes)


def _extraer_csv(contenido, idioma_ocr):
    texto = contenido.decode("utf-8-sig")
    muestra = texto[:4096]
    try:
        dialecto = csv.Sniffer().sniff(muestra, delimiters=",;\t|")
    except csv.Error:
        dialecto = csv.excel
    filas = csv.reader(io.StringIO(texto), dialecto)
    return "\n".join(" | ".join(celda.strip() for celda in fila) for fila in filas)


def _extraer_texto_plano(contenido, idioma_ocr):
    return contenido.decode("utf-8-sig")


def _extraer_imagen(contenido, idioma_ocr):
    with Image.open(io.BytesIO(contenido)) as imagen:
        return pytesseract.image_to_string(imagen.convert("RGB"), lang=idioma_ocr)
