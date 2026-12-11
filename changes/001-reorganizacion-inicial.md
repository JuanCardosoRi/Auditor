# 001 - Reorganización inicial

Fecha: 2026-12-11

- Se renombraron los módulos con números o nombres genéricos según la responsabilidad que cumplen y se actualizaron sus imports.
- Se centralizó la lectura de secretos, la conexión MySQL y la configuración opcional de Tesseract y Poppler en `configuracion.py`.
- Se retiraron credenciales y rutas locales incrustadas en código; los valores se configuran mediante variables de entorno o secretos de Streamlit.
- Se creó documentación separada para el manual, los cambios y los errores.
- Se trasladó a la documentación la información útil que antes estaba en comentarios y docstrings del código.
- Se corrigió el nombre de `packages.txt.txt` para que el Dev Container encuentre e instale sus paquetes de sistema.
- Se añadió PyPDF2 a las dependencias de Python, ya que el extractor PDF lo importa.
