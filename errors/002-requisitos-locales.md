# 002 - Requisitos y diagnóstico local

Fecha: 2026-12-11

## Ollama no responde

La app se comunica únicamente con `http://127.0.0.1:11434`. Instala e inicia Ollama en este equipo. Si Ollama está instalado pero no hay modelo disponible, instala uno local y comprueba su nombre con `ollama list`.

La primera descarga de Ollama, el modelo y las dependencias Python puede requerir conexión a Internet. Una vez instalados, los documentos y prompts se procesan con el modelo del equipo y la app no los envía a la nube.

## El modelo no aparece

Comprueba que Ollama esté activo y que el modelo seleccionado aparezca en `ollama list`. La aplicación solo acepta modelos instalados localmente.

## No se puede leer un archivo

- Comprueba que el formato esté entre PDF, DOCX, XLSX, CSV, TXT, MD, PNG, JPG o JPEG.
- Cada archivo puede tener hasta 50 MB; los PDF admiten hasta 100 páginas.
- Los documentos de texto deben usar UTF-8. Reexporta a UTF-8 los CSV o textos con otra codificación.
- Un PDF escaneado o una imagen requiere Tesseract OCR instalado localmente, con los datos de idioma español e inglés disponibles.
- La variable local opcional `TESSERACT_CMD` permite indicar la ruta al ejecutable de Tesseract.

## El contexto supera el límite

Para evitar truncar evidencia sin avisar, la app limita cada texto a 40 000 caracteres y cada comparación combinada a 70 000. Divide el documento o selecciona una versión más breve para comparar.

## Registrar incidencias

Añade nuevos casos como `003-<tema>.md`, con fecha, síntoma, causa y solución confirmada. No incluyas documentos, fragmentos privados, credenciales ni datos personales.
