# Manual de Auditoría Documental Local

## Objetivo

Comparar uno o varios documentos con un archivo de referencia usando criterios escritos por el usuario en lenguaje natural. La aplicación procesa los archivos en memoria, actualiza una tabla con cada resultado y permite descargar un reporte PDF. Las cuentas locales controlan el acceso a prompts y al historial.

## Arquitectura local y privacidad

- Streamlit escucha únicamente en `127.0.0.1:8501`.
- Las solicitudes del modelo se dirigen exclusivamente a Ollama en `http://127.0.0.1:11434`; no se usa un proveedor de IA remoto.
- La telemetría de Streamlit está desactivada en `.streamlit/config.toml`.
- Los documentos no se guardan automáticamente en archivos ni bases de datos. El reporte se genera en memoria y solo se conserva en la sesión hasta descargarlo.
- Las cuentas, prompts, resultados de auditoría y configuración técnica se guardan en la carpeta local de datos del usuario. El historial almacena criterios, estados y citas de evidencia, pero no los documentos originales ni su texto completo.
- Las contraseñas se guardan como hashes PBKDF2-SHA256 con sales aleatorias; no se guardan contraseñas en texto claro.
- La base SQLite está protegida por los permisos de archivos de Windows, pero no está cifrada. Protege la cuenta de Windows y el disco con controles del sistema operativo. No registres citas que contengan información sensible.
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

1. Carga un documento en el recuadro A y otro en el recuadro B.
2. Marca A o B como documento original/de referencia. Selecciona **Sin marcar** para retirar la elección.
3. Escribe uno o varios criterios de búsqueda/comparación, uno por línea, o elige un prompt guardado.
4. Selecciona un modelo Ollama instalado y pulsa **Iniciar auditoría**.
5. Observa cómo la tabla se actualiza al terminar cada criterio. Incluye estado, documento, criterio, detalle y evidencia de ambos archivos.
6. Descarga el reporte PDF al completar el análisis.

Estados:

- **Correcto:** la evidencia disponible respalda que el criterio se cumple.
- **Incorrecto:** hay una diferencia verificable frente al criterio.
- **No verificable:** los documentos no contienen evidencia suficiente.
- **Error:** no se pudo leer el archivo o completar esa comparación.

El modelo debe citar evidencia textual y puede equivocarse. Revisa los fragmentos de respaldo antes de tomar decisiones empresariales.

## Cuentas, idioma y permisos

1. En el primer inicio, crea la primera cuenta. Esta cuenta recibe el rol **Jefe / administrador**.
2. En registros posteriores, el rol normal es **Usuario normal**. Desde **Solicitar otro rol** se puede pedir jefe o técnico; la solicitud no otorga permisos hasta que un jefe la apruebe.
3. El jefe aprueba o rechaza solicitudes, asigna roles y desactiva cuentas.
4. Las contraseñas requieren un mínimo de 12 caracteres. Cada usuario puede cambiar la suya desde **Mi cuenta**.
5. Marca **Recordarme durante 30 días** en el ingreso o registro para restaurar la sesión tras actualizar o volver a abrir la pestaña. La cookie guarda un token aleatorio; la base SQLite guarda solo su hash. Cerrar sesión revoca el token.
6. El selector de idioma en la barra lateral alterna la interfaz entre español e inglés.

| Acción | Jefe / administrador | Usuario normal | Técnico |
| --- | --- | --- | --- |
| Comparar documentos | Sí | Sí | No |
| Ver y administrar prompts propios | Sí | Sí | No |
| Publicar, editar y eliminar prompts compartidos | Sí | No | No |
| Ver y eliminar historial propio | Sí | Sí | No |
| Ver y eliminar el historial de todos | Sí | No | No |
| Administrar roles y activar/desactivar usuarios | Sí | No | No |
| Cambiar modelo Ollama, ruta OCR e idioma OCR | No | No | Sí |
| Ver diagnósticos de Ollama y Tesseract | Sí | No | Sí |

La aplicación vuelve a comprobar el rol con SQLite en las operaciones protegidas; cambiar la navegación no concede permisos. Debe quedar siempre al menos un jefe activo. El técnico no puede abrir la página de comparación, prompts ni resultados.

El servicio se enlaza a `127.0.0.1`; la cookie de sesión no es `HttpOnly`, ya que Streamlit la administra en el navegador. No expongas el servidor local a la red ni ejecutes contenido de documentos como código.

Para restablecer la aplicación a cero, cierra el proceso y elimina intencionalmente la base SQLite de la carpeta de datos del usuario. Esa acción elimina las cuentas, los prompts, los ajustes y todo el historial local; respalda el archivo si esos datos deben conservarse.

## Estructura del proyecto

- `app_streamlit.py`: inicio de sesión, navegación por rol, interfaz local, selección de documentos y resultados en vivo.
- `almacen_local.py`: cuentas, roles y datos SQLite con autorización en cada operación.
- `documentos.py`: extracción de texto local y OCR.
- `ollama_local.py`: conexión restringida al servicio Ollama de loopback y validación de resultados.
- `reportes.py`: generación del PDF descargable en memoria.
- `iniciar_local.py` y `iniciar_local.bat`: preparación de ruta de datos y arranque local.
- `pyproject.toml`: metadatos de instalación, dependencias y comando `auditor-documental-local`.
- `requirements.txt`: dependencias Python.
- Base SQLite: datos locales en la carpeta de usuario; las bases de versiones anteriores se migran al primer arranque.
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
