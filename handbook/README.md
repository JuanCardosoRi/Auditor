# Manual de Auditoría Documental Local

## Objetivo

Comparar uno o varios documentos con un archivo de referencia usando criterios escritos por el usuario en lenguaje natural. La aplicación procesa los archivos en memoria, actualiza una tabla con cada resultado y permite descargar un reporte PDF.

## Arquitectura local y privacidad

- Streamlit escucha únicamente en `127.0.0.1:8501`.
- Las solicitudes del modelo se dirigen exclusivamente a Ollama en `http://127.0.0.1:11434`; no se usa un proveedor de IA remoto.
- La telemetría de Streamlit está desactivada en `.streamlit/config.toml`.
- Los documentos no se guardan automáticamente en archivos ni bases de datos. El reporte se genera en memoria y solo se conserva en la sesión hasta descargarlo.
- Las dependencias y el modelo local pueden requerir una descarga durante la instalación inicial. Ese proceso de instalación no forma parte del análisis de documentos.

## Formatos admitidos

PDF, DOCX, XLSX, CSV, TXT, Markdown, PNG, JPG y JPEG. Los PDF con texto digital se leen localmente; las páginas escaneadas y las imágenes se procesan con Tesseract OCR. Los formatos antiguos DOC y XLS, así como PPT, no están admitidos.

Límites: 50 MB por archivo, 100 páginas por PDF, 40 000 caracteres por documento y 70 000 caracteres combinados por comparación. Los archivos de texto y CSV deben estar codificados en UTF-8. Estos límites evitan enviar texto truncado al modelo sin avisar.

## Instalación en Windows

1. Instala Python 3.11 o posterior.
2. Instala Ollama para Windows y deja el servicio local iniciado.
3. Descarga un modelo en el equipo, por ejemplo:

   ```powershell
   ollama pull qwen2.5:7b
   ollama list
   ```

4. Para extraer texto de imágenes y PDF escaneados, instala Tesseract OCR y los datos de idioma español e inglés. Agrega `tesseract.exe` al `PATH` o configura `TESSERACT_CMD` con su ruta.
5. Ejecuta `iniciar_local.bat`. El iniciador crea `.venv`, instala las dependencias faltantes y abre la interfaz en `http://127.0.0.1:8501`.

La primera instalación de Python o descarga del modelo puede requerir Internet. Tras instalar dependencias y el modelo, la auditoría opera localmente; no es necesario subir documentos al sitio web ni a la nube.

## Uso

1. Añade dos o más documentos.
2. Elige el documento de referencia.
3. Selecciona los documentos que quieres comparar con la referencia.
4. Escribe uno o varios criterios de búsqueda/comparación, uno por línea.
5. Selecciona un modelo Ollama instalado y pulsa **Iniciar auditoría**.
6. Observa cómo la tabla se actualiza al terminar cada comparación. La tabla incluye estado, documento, criterio, detalle y evidencia de ambos archivos.
7. Descarga el reporte PDF al completar el análisis.

Estados:

- **Correcto:** la evidencia disponible respalda que el criterio se cumple.
- **Incorrecto:** hay una diferencia verificable frente al criterio.
- **No verificable:** los documentos no contienen evidencia suficiente.
- **Error:** no se pudo leer el archivo o completar esa comparación.

El modelo debe citar evidencia textual y puede equivocarse. Revisa los fragmentos de respaldo antes de tomar decisiones empresariales.

## Estructura del proyecto

- `app_streamlit.py`: interfaz local, selección de documentos y resultados en vivo.
- `documentos.py`: extracción de texto local y OCR.
- `ollama_local.py`: conexión restringida al servicio Ollama de loopback y validación de resultados.
- `reportes.py`: generación del PDF descargable en memoria.
- `iniciar_local.bat`: preparación y arranque local para Windows.
- `requirements.txt`: dependencias Python.
- `changes/`: entradas numeradas de cambios.
- `errors/`: entradas numeradas de incidencias y diagnóstico.
- `handbook/`: manual y procedimientos.

## Convención de documentación y mantenimiento

El código Python se mantiene sin comentarios ni docstrings. Registra cada cambio nuevo en `changes/` con el siguiente número disponible, cada incidencia en `errors/` y las instrucciones duraderas en `handbook/`. No registres credenciales ni contenido de documentos en esos archivos.

Para validar cambios:

```powershell
python -m unittest discover -s tests -v
python -m py_compile app_streamlit.py documentos.py ollama_local.py reportes.py
```
