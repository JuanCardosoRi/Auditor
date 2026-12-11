# 002 - Auditoría documental local

Fecha: 2026-12-11

- Se reemplazó el flujo de correo, Drive, MySQL y Twilio por una aplicación local de comparación documental.
- Se añadieron extracción local de PDF, DOCX, XLSX, CSV, TXT, Markdown e imágenes PNG/JPG con OCR.
- Se incorporó Ollama en `127.0.0.1` para comparar documentos con uno o varios criterios en lenguaje natural.
- Se añadió una tabla de resultados actualizada durante el análisis con estados, detalles y citas de evidencia.
- Se añadió la descarga de un reporte PDF al terminar la auditoría.
- Se limitó Streamlit a `127.0.0.1` y se desactivó la telemetría.
- Se añadió `iniciar_local.bat` para preparar y ejecutar la app en Windows.
- Se retiraron los módulos y configuraciones de correo, Google Drive, MySQL, Twilio, Dev Container y Poppler que ya no pertenecían al flujo solicitado.
- El análisis se ejecuta en memoria; los documentos no se guardan automáticamente en el disco.
