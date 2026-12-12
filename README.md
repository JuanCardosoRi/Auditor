# Auditoría documental local

Aplicación de escritorio local para comparar documentos con criterios en lenguaje natural. Usa Ollama en el mismo equipo, presenta los hallazgos conforme se procesan y permite descargar un reporte PDF.

> **Privacidad:** los archivos se leen en memoria y no se envían a correo, Google Drive ni a servicios de IA en la nube. El historial local guarda nombres, criterios y citas de evidencia, pero no los archivos ni el texto completo. La base SQLite no está cifrada; protege la cuenta y el disco de Windows/macOS/Linux si contiene datos sensibles.

## Descargar e instalar

### Windows

1. Descarga el repositorio desde **Code → Download ZIP** en GitHub y extrae la carpeta, o clónalo:

   ```powershell
   git clone https://github.com/pipe4150/Auditor.git
   cd Auditor
   ```

2. Instala Python 3.11 o posterior y Ollama para Windows.
3. En una terminal dentro de la carpeta, prepara el entorno e instala la aplicación:

   ```powershell
   py -3 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install --upgrade pip
   python -m pip install .
   ```

   También puedes abrir `iniciar_local.bat`; este crea el entorno, instala las dependencias y abre el dashboard.

### macOS y Linux

1. Descarga el ZIP desde GitHub o clona el repositorio.
2. Instala Python 3.11 o posterior y Ollama para tu sistema.
3. En una terminal dentro de la carpeta:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   python -m pip install --upgrade pip
   python -m pip install .
   ```

## Configuración de IA y OCR

Inicia Ollama y descarga un modelo local. Por ejemplo:

```shell
ollama pull qwen2.5:7b
ollama list
```

Inicia la aplicación desde la carpeta del proyecto con:

```shell
auditor-documental-local
```

O ejecuta `python -m iniciar_local`. Abre `http://127.0.0.1:8501`. Streamlit está configurado para escuchar solo en el equipo local; la telemetría está desactivada.

Para leer imágenes y PDF escaneados, instala Tesseract OCR y los datos de idioma español e inglés. En el menú lateral, el técnico puede seleccionar el modelo Ollama, definir la ruta de Tesseract y elegir idiomas OCR.

La instalación de Python, Ollama, sus modelos y Tesseract se hace una vez y puede requerir conexión a Internet. Después, el análisis de documentos se ejecuta localmente.

## Primer inicio y cuentas

- En el primer inicio, la primera cuenta registrada se convierte en **Jefe / administrador**.
- Los registros posteriores comienzan como **Usuario normal**. El formulario permite solicitar el rol jefe o técnico; esas solicitudes quedan pendientes y no conceden privilegios hasta que un jefe las aprueba.
- Las contraseñas requieren al menos 12 caracteres. Marca **Recordarme durante 30 días** para mantener la sesión después de actualizar o cerrar y abrir la pestaña; la cookie contiene un token aleatorio, no la contraseña.
- El selector de idioma de la barra lateral alterna español e inglés.

## Herramientas y permisos

| Herramienta | Jefe / administrador | Usuario normal | Técnico |
| --- | --- | --- | --- |
| Comparar dos documentos | Sí | Sí | No |
| Usar y administrar prompts personales | Sí | Sí | No |
| Publicar y administrar prompts compartidos | Sí | No | No |
| Ver/eliminar su historial | Sí | Sí | No |
| Ver/eliminar el historial de todos | Sí | No | No |
| Administrar cuentas, solicitudes de rol y permisos | Sí | No | No |
| Configurar Ollama y OCR | No | No | Sí |
| Ver diagnóstico de Ollama y Tesseract | Sí | No | Sí |

El técnico no tiene acceso a documentos, prompts ni resultados. La base de datos se guarda en la carpeta local de datos del usuario y se ignora en Git. Al actualizar, el iniciador migra la base existente del proyecto en el primer arranque. No compartas esa base: contiene cuentas, prompts y evidencia del historial.

## Comparar archivos

1. Carga un documento en el recuadro A y otro en el recuadro B.
2. Selecciona A o B como documento original/de referencia, o deja la opción sin seleccionar para quitar la marca.
3. Escribe uno o varios criterios, uno por línea, o elige un prompt guardado.
4. Inicia la revisión. La tabla muestra estado, detalle y evidencia de cada comparación conforme termina.
5. Descarga el reporte PDF o consulta la auditoría después desde el historial.

Formatos: PDF, DOCX, XLSX, CSV, TXT, Markdown, PNG, JPG y JPEG. Máximo 50 MB por archivo y 100 páginas por PDF. El OCR de escaneos e imágenes requiere Tesseract instalado. DOC, XLS, PPT, macros de Office y scripts no se admiten.

## Instalación como aplicación o biblioteca

El repositorio incluye `pyproject.toml`, por lo que se puede instalar con `python -m pip install .` y ejecutar el comando `auditor-documental-local` desde cualquier terminal o editor que use ese entorno de Python. La API de extracción y comparación también está disponible para scripts propios:

```python
from pathlib import Path

from documentos import extraer_texto
from ollama_local import comparar_documentos

contenido_pdf = Path("referencia.pdf").read_bytes()
texto = extraer_texto("referencia.pdf", contenido_pdf)
```

La distribución pública en PyPI de la biblioteca Python es un paso separado y todavía no se ha publicado. Ollama/modelos y Tesseract son instalaciones locales independientes; no se incluyen en el paquete Python.

## Desarrollo

```shell
python -m pip install -e .
python -m unittest discover -s tests -v
python -m py_compile app_streamlit.py almacen_local.py documentos.py ollama_local.py reportes.py
```

La guía extendida está en [`handbook/README.md`](handbook/README.md). El historial de cambios e incidencias se mantiene en `changes/` y `errors/`.
