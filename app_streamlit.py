import os
from datetime import datetime

import pandas as pd
import pytesseract
import streamlit as st

import almacen_local as almacen
from documentos import EXTENSIONES_ADMITIDAS, ErrorDocumento, extraer_texto
from ollama_local import ErrorOllama, comparar_documentos, listar_modelos
from reportes import generar_reporte_pdf


ROLES_ORDENADOS = ("jefe", "usuario", "tecnico")

st.set_page_config(
    page_title="Auditoría documental local",
    page_icon="A",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    [data-testid="stAppViewContainer"] { background: #f3f6fa; }
    [data-testid="stHeader"] { background: rgba(243, 246, 250, 0.9); }
    .main .block-container { max-width: 1500px; padding: 2rem 3rem 3rem; }
    [data-testid="stMetric"] {
        background: #ffffff;
        border: 1px solid #e1e8f0;
        padding: 1rem 1.2rem;
        border-radius: 12px;
        box-shadow: 0 2px 8px rgba(24, 50, 79, 0.04);
    }
    [data-testid="stFileUploader"] section {
        background: #ffffff;
        border: 1px dashed #9aabc0;
        border-radius: 12px;
    }
    [data-testid="stAppDeployButton"] { display: none; }
    h1, h2, h3 { color: #18324f; }
    </style>
    """,
    unsafe_allow_html=True,
)

almacen.inicializar_base_datos()


def traducir(espanol, ingles):
    return ingles if st.session_state.get("idioma_interfaz") == "English" else espanol


def cargar_modelos_locales():
    try:
        return listar_modelos(), None
    except ErrorOllama as error:
        return [], str(error)


def tabla_resultados(resultados):
    columnas = {
        traducir("Estado", "Status"): "estado",
        traducir("Documento", "Document"): "documento",
        traducir("Criterio", "Prompt"): "criterio",
        traducir("Detalle", "Details"): "detalle",
        traducir("Evidencia referencia", "Reference evidence"): "evidencia_referencia",
        traducir("Evidencia evaluada", "Compared evidence"): "evidencia_evaluada",
    }
    filas = [
        {
            traducir("Estado", "Status"): resultado["estado"].replace("_", " ").upper(),
            traducir("Documento", "Document"): resultado.get("documento", ""),
            traducir("Criterio", "Prompt"): resultado.get("criterio", ""),
            traducir("Detalle", "Details"): resultado.get("detalle", ""),
            traducir("Evidencia referencia", "Reference evidence"): resultado.get(
                "evidencia_referencia", ""
            ),
            traducir("Evidencia evaluada", "Compared evidence"): resultado.get(
                "evidencia_evaluada", ""
            ),
        }
        for resultado in resultados
    ]
    datos = pd.DataFrame(filas)
    if datos.empty:
        return datos

    def estilo_estado(estado):
        estilos = {
            "CORRECTO": "color: #176b45; background-color: #e5f5ec; font-weight: 700;",
            "INCORRECTO": "color: #a33136; background-color: #fcebed; font-weight: 700;",
            "NO VERIFICABLE": "color: #805c0a; background-color: #fff5d8; font-weight: 700;",
            "ERROR": "color: #7a3434; background-color: #fcebed; font-weight: 700;",
        }
        return estilos.get(estado, "")

    estilo = datos.style.map(estilo_estado, subset=[traducir("Estado", "Status")])
    return estilo.set_properties(subset=list(columnas)[1:], **{"white-space": "pre-wrap"})


def nombre_rol(rol):
    nombres = {
        "jefe": traducir("Jefe / administrador", "Manager / administrator"),
        "usuario": traducir("Usuario normal", "Regular user"),
        "tecnico": traducir("Técnico", "Technician"),
    }
    return nombres[rol]


def establecer_sesion(usuario):
    st.session_state["usuario_id"] = usuario["id"]
    st.session_state["usuario_nombre"] = usuario["nombre_usuario"]
    st.session_state["idioma_interfaz"] = st.session_state.get("idioma_interfaz", "Español")
    st.session_state.pop("resultados_auditoria", None)
    st.session_state.pop("reporte_auditoria_pdf", None)


def pantalla_acceso():
    st.title("Auditoría documental")
    st.caption(traducir("Acceso seguro a la herramienta local", "Secure access to the local workspace"))
    if almacen.contar_usuarios() == 0:
        st.info(
            traducir(
                "Crea la primera cuenta. Esta cuenta recibirá el rol de jefe y administrará los accesos.",
                "Create the first account. It will be the manager account and control access.",
            )
        )
        with st.form("crear_primer_jefe"):
            nombre = st.text_input(traducir("Nombre de usuario", "Username"))
            clave = st.text_input(
                traducir("Contraseña (mínimo 12 caracteres)", "Password (12 characters minimum)"),
                type="password",
            )
            confirmacion = st.text_input(traducir("Confirmar contraseña", "Confirm password"), type="password")
            enviar = st.form_submit_button(traducir("Crear cuenta de jefe", "Create manager account"), type="primary")
        if enviar:
            if clave != confirmacion:
                st.error(traducir("Las contraseñas no coinciden.", "Passwords do not match."))
            else:
                try:
                    usuario = almacen.registrar_usuario(nombre, clave)
                    establecer_sesion(usuario)
                    st.rerun()
                except almacen.ErrorAcceso as error:
                    st.error(str(error))
        return

    pestañas = st.tabs(
        [traducir("Iniciar sesión", "Sign in"), traducir("Registrar usuario", "Register user")]
    )
    with pestañas[0]:
        with st.form("inicio_sesion"):
            nombre = st.text_input(traducir("Nombre de usuario", "Username"))
            clave = st.text_input(traducir("Contraseña", "Password"), type="password")
            enviar = st.form_submit_button(traducir("Iniciar sesión", "Sign in"), type="primary")
        if enviar:
            try:
                establecer_sesion(almacen.autenticar_usuario(nombre, clave))
                st.rerun()
            except almacen.ErrorAcceso as error:
                st.error(str(error))
    with pestañas[1]:
        st.caption(
            traducir(
                "Los registros nuevos empiezan como usuario normal. El jefe puede asignar otros roles.",
                "New accounts start as regular users. The manager may assign other roles.",
            )
        )
        with st.form("registrar_usuario"):
            nombre = st.text_input(traducir("Nombre de usuario", "Username"), key="registro_nombre")
            clave = st.text_input(
                traducir("Contraseña (mínimo 12 caracteres)", "Password (12 characters minimum)"),
                type="password",
                key="registro_clave",
            )
            confirmacion = st.text_input(
                traducir("Confirmar contraseña", "Confirm password"),
                type="password",
                key="registro_confirmacion",
            )
            enviar = st.form_submit_button(traducir("Crear cuenta", "Create account"))
        if enviar:
            if clave != confirmacion:
                st.error(traducir("Las contraseñas no coinciden.", "Passwords do not match."))
            else:
                try:
                    usuario = almacen.registrar_usuario(nombre, clave)
                    establecer_sesion(usuario)
                    st.rerun()
                except almacen.ErrorAcceso as error:
                    st.error(str(error))


def pagina_auditoria(usuario, ajustes):
    st.title(traducir("Auditoría documental", "Document review"))
    st.markdown(
        traducir(
            "Compara documentos con criterios guardados o escribe prompts para esta revisión.",
            "Compare documents using saved criteria or write prompts for this review.",
        )
    )
    st.success(
        traducir(
            "Tus documentos se procesan en este equipo. El historial conserva criterios y evidencias, no los archivos.",
            "Documents are processed on this device. History stores prompts and evidence, not source files.",
        )
    )

    prompts = almacen.listar_prompts(usuario["id"])
    opciones_prompt = [None] + prompts
    prompt_elegido = st.selectbox(
        traducir("Prompt guardado (opcional)", "Saved prompt (optional)"),
        opciones_prompt,
        format_func=lambda prompt: traducir("Escribir criterios nuevos", "Write new criteria")
        if prompt is None
        else         f"{prompt['nombre']}{' · ' + traducir('compartido', 'shared') if prompt['compartido'] else ''}",
        key="prompt_seleccionado_auditoria",
    )
    texto_inicial = prompt_elegido["contenido"] if prompt_elegido else ""

    archivos = st.file_uploader(
        traducir("Selecciona documentos para comparar", "Select documents to compare"),
        type=list(EXTENSIONES_ADMITIDAS),
        accept_multiple_files=True,
        help=traducir(
            "PDF, DOCX, XLSX, CSV, TXT, Markdown, PNG o JPG; máximo 50 MB por archivo.",
            "PDF, DOCX, XLSX, CSV, TXT, Markdown, PNG or JPG; max 50 MB per file.",
        ),
    )

    if archivos and len(archivos) >= 2:
        indices = list(range(len(archivos)))
        indice_referencia = st.selectbox(
            traducir("Documento de referencia", "Reference document"),
            indices,
            format_func=lambda indice: archivos[indice].name,
        )
        indices_evaluados = st.multiselect(
            traducir("Documentos que se compararán", "Documents to compare"),
            [indice for indice in indices if indice != indice_referencia],
            default=[indice for indice in indices if indice != indice_referencia],
            format_func=lambda indice: archivos[indice].name,
        )
    else:
        indice_referencia = None
        indices_evaluados = []
        if archivos:
            st.info(traducir("Selecciona al menos dos documentos.", "Select at least two documents."))

    criterios_texto = st.text_area(
        traducir("Prompts o criterios: uno por línea", "Prompts or criteria: one per line"),
        value=texto_inicial,
        placeholder=traducir(
            "Verifica que los nombres coincidan.\nCompara las fechas y los importes.",
            "Check that the names match.\nCompare the dates and amounts.",
        ),
        height=150,
    )
    criterios = [
        criterio
        for criterio in (
            linea.strip().lstrip("-* ").strip() for linea in criterios_texto.splitlines()
        )
        if criterio
    ]
    modelos, error_modelo = cargar_modelos_locales()
    if error_modelo:
        st.error(error_modelo)

    modelo_guardado = ajustes.get("modelo_ollama", "")
    modelo = None
    if modelos:
        predeterminado = modelo_guardado if modelo_guardado in modelos else modelos[0]
        modelo = st.selectbox(
            traducir("Modelo local", "Local model"),
            modelos,
            index=modelos.index(predeterminado),
            key="modelo_auditoria",
        )
    else:
        st.info(
            traducir(
                "El técnico debe iniciar Ollama y seleccionar un modelo instalado.",
                "A technician must start Ollama and select an installed model.",
            )
        )

    puede_ejecutar = bool(
        len(archivos or []) >= 2
        and indices_evaluados
        and criterios
        and modelo
    )
    ejecucion_actual = st.button(
        traducir("Iniciar auditoría", "Start review"),
        type="primary",
        disabled=not puede_ejecutar,
    )

    if ejecucion_actual:
        st.session_state["resultados_auditoria"] = []
        st.session_state.pop("reporte_auditoria_pdf", None)
        idioma_ocr = ajustes.get("idioma_ocr", "spa+eng")
        ruta_tesseract = ajustes.get("ruta_tesseract") or os.getenv("TESSERACT_CMD", "")
        textos = {}
        with st.status(
            traducir("Leyendo documentos localmente...", "Reading documents locally..."),
            expanded=True,
        ) as estado_lectura:
            for indice, archivo in enumerate(archivos):
                try:
                    textos[indice] = extraer_texto(
                        archivo.name,
                        archivo.getvalue(),
                        idioma_ocr=idioma_ocr,
                        ruta_tesseract=ruta_tesseract,
                    )
                    st.write(f"{traducir('Leído', 'Read')}: {archivo.name}")
                except ErrorDocumento as error:
                    st.error(f"{archivo.name}: {error}")
            estado_lectura.update(
                label=traducir("Lectura finalizada", "Reading complete"),
                state="complete",
            )

        if indice_referencia not in textos:
            st.error(
                traducir(
                    "No se pudo leer el documento de referencia; la comparación no se inició.",
                    "The reference document could not be read; comparison was not started.",
                )
            )
        else:
            resultados = []
            referencia = archivos[indice_referencia]
            total = len(indices_evaluados) * len(criterios)
            progreso = st.progress(0)
            mensaje_progreso = st.empty()
            tabla_viva = st.empty()
            procesados = 0

            for indice in indices_evaluados:
                documento = archivos[indice]
                if indice not in textos:
                    resultados.append(
                        {
                            "estado": "error",
                            "documento": documento.name,
                            "criterio": traducir("Lectura del documento", "Document extraction"),
                            "detalle": traducir(
                                "No se pudo extraer texto de este archivo.",
                                "Text could not be extracted from this file.",
                            ),
                            "evidencia_referencia": "",
                            "evidencia_evaluada": "",
                        }
                    )
                    procesados += len(criterios)
                    st.session_state["resultados_auditoria"] = resultados.copy()
                    tabla_viva.dataframe(
                        tabla_resultados(resultados),
                        width="stretch",
                        hide_index=True,
                    )
                    progreso.progress(min(procesados / total, 1.0))
                    continue

                for numero_criterio, criterio in enumerate(criterios, start=1):
                    mensaje_progreso.info(
                        traducir(
                            f"Evaluando {documento.name} · criterio {numero_criterio} de {len(criterios)}",
                            f"Reviewing {documento.name} · prompt {numero_criterio} of {len(criterios)}",
                        )
                    )
                    try:
                        veredicto = comparar_documentos(
                            criterio,
                            referencia.name,
                            textos[indice_referencia],
                            documento.name,
                            textos[indice],
                            modelo,
                        )
                        resultado = {
                            "estado": veredicto["estado"],
                            "documento": documento.name,
                            "criterio": criterio,
                            "detalle": veredicto["detalle"],
                            "evidencia_referencia": veredicto["evidencia_referencia"],
                            "evidencia_evaluada": veredicto["evidencia_evaluada"],
                        }
                    except ErrorOllama as error:
                        resultado = {
                            "estado": "error",
                            "documento": documento.name,
                            "criterio": criterio,
                            "detalle": str(error),
                            "evidencia_referencia": "",
                            "evidencia_evaluada": "",
                        }

                    resultados.append(resultado)
                    procesados += 1
                    st.session_state["resultados_auditoria"] = resultados.copy()
                    tabla_viva.dataframe(
                        tabla_resultados(resultados),
                        width="stretch",
                        hide_index=True,
                    )
                    progreso.progress(procesados / total)

            mensaje_progreso.success(traducir("Auditoría finalizada.", "Review complete."))
            try:
                auditoria_id = almacen.guardar_auditoria(
                    usuario["id"],
                    referencia.name,
                    resultados,
                )
                st.session_state["auditoria_actual_id"] = auditoria_id
                st.session_state["reporte_auditoria_pdf"] = generar_reporte_pdf(
                    resultados,
                    referencia.name,
                )
            except (almacen.ErrorAcceso, OSError, ValueError) as error:
                st.error(f"{traducir('No se pudo guardar el historial local', 'Could not save local history')}: {error}")

    resultados_actuales = st.session_state.get("resultados_auditoria", [])
    if resultados_actuales:
        st.subheader(traducir("Resultados de la auditoría", "Review results"))
        correcto = sum(item["estado"] == "correcto" for item in resultados_actuales)
        incorrecto = sum(item["estado"] == "incorrecto" for item in resultados_actuales)
        no_verificable = sum(item["estado"] == "no_verificable" for item in resultados_actuales)
        error = sum(item["estado"] == "error" for item in resultados_actuales)
        metricas = st.columns(4)
        metricas[0].metric(traducir("Correctos", "Correct"), correcto)
        metricas[1].metric(traducir("Diferencias", "Mismatches"), incorrecto)
        metricas[2].metric(traducir("Sin verificar", "Unverified"), no_verificable)
        metricas[3].metric(traducir("Errores", "Errors"), error)
        st.dataframe(tabla_resultados(resultados_actuales), width="stretch", hide_index=True)

        if st.session_state.get("reporte_auditoria_pdf"):
            st.download_button(
                traducir("Descargar reporte PDF", "Download PDF report"),
                data=st.session_state["reporte_auditoria_pdf"],
                file_name=f"auditoria-{datetime.now().strftime('%Y%m%d-%H%M%S')}.pdf",
                mime="application/pdf",
                type="primary",
            )


def pagina_prompts(usuario):
    st.title(traducir("Prompts guardados", "Saved prompts"))
    st.caption(
        traducir(
            "Los prompts se guardan en la base local. Los compartidos están disponibles para todos los usuarios.",
            "Prompts are stored locally. Shared prompts are available to all users.",
        )
    )
    prompts = almacen.listar_prompts(usuario["id"])
    if prompts:
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        traducir("Nombre", "Name"): prompt["nombre"],
                        traducir("Prompt", "Prompt"): prompt["contenido"],
                        traducir("Alcance", "Scope"): (
                            traducir("Compartido", "Shared")
                            if prompt["compartido"]
                            else traducir("Personal", "Personal")
                        ),
                        traducir("Propietario", "Owner"): prompt["propietario"],
                    }
                    for prompt in prompts
                ]
            ),
            width="stretch",
            hide_index=True,
        )
    else:
        st.info(traducir("Todavía no hay prompts guardados.", "No saved prompts yet."))

    editables = [
        prompt
        for prompt in prompts
        if prompt["propietario_id"] == usuario["id"]
        or (usuario["rol"] == "jefe" and prompt["compartido"])
    ]
    prompt_editar = st.selectbox(
        traducir("Editar un prompt existente", "Edit an existing prompt"),
        [None] + editables,
        format_func=lambda prompt: traducir("Crear uno nuevo", "Create a new one")
        if prompt is None
        else prompt["nombre"],
    )
    with st.form("formulario_prompt"):
        nombre = st.text_input(
            traducir("Nombre", "Name"),
            value=prompt_editar["nombre"] if prompt_editar else "",
        )
        contenido = st.text_area(
            traducir("Instrucciones para comparar", "Comparison instructions"),
            value=prompt_editar["contenido"] if prompt_editar else "",
            height=130,
        )
        compartir = False
        if usuario["rol"] == "jefe":
            compartir = st.checkbox(
                traducir("Compartir este prompt con todos", "Share this prompt with everyone"),
                value=bool(prompt_editar and prompt_editar["compartido"]),
            )
        guardar = st.form_submit_button(
            traducir("Guardar prompt", "Save prompt"),
            type="primary",
        )
    if guardar:
        try:
            almacen.guardar_prompt(
                usuario["id"],
                nombre,
                contenido,
                prompt_id=prompt_editar["id"] if prompt_editar else None,
                compartir=compartir,
            )
            st.success(traducir("Prompt guardado.", "Prompt saved."))
            st.rerun()
        except almacen.ErrorAcceso as error:
            st.error(str(error))
    if prompt_editar:
        if st.button(traducir("Eliminar prompt seleccionado", "Delete selected prompt")):
            try:
                almacen.eliminar_prompt(usuario["id"], prompt_editar["id"])
                st.success(traducir("Prompt eliminado.", "Prompt deleted."))
                st.rerun()
            except almacen.ErrorAcceso as error:
                st.error(str(error))


def pagina_historial(usuario):
    st.title(traducir("Historial de comparaciones", "Comparison history"))
    auditorias = almacen.listar_auditorias(usuario["id"])
    if not auditorias:
        st.info(traducir("No hay comparaciones en el historial.", "There are no saved comparisons."))
        return
    opciones = [auditoria["id"] for auditoria in auditorias]
    seleccion = st.selectbox(
        traducir("Selecciona una auditoría", "Select a review"),
        opciones,
        format_func=lambda auditoria_id: next(
            (
                f"#{auditoria_id} · {auditoria['creado_en']} · {auditoria['referencia']} · "
                f"{auditoria['nombre_usuario']}"
                for auditoria in auditorias
                if auditoria["id"] == auditoria_id
            ),
            str(auditoria_id),
        ),
    )
    auditoria = next(item for item in auditorias if item["id"] == seleccion)
    st.caption(
        traducir("Referencia", "Reference")
        + f": {auditoria['referencia']} · "
        + traducir("Usuario", "User")
        + f": {auditoria['nombre_usuario']}"
    )
    st.dataframe(tabla_resultados(auditoria["resultados"]), width="stretch", hide_index=True)
    st.download_button(
        traducir("Descargar esta auditoría en PDF", "Download this review as PDF"),
        data=generar_reporte_pdf(auditoria["resultados"], auditoria["referencia"]),
        file_name=f"auditoria-{auditoria['id']}.pdf",
        mime="application/pdf",
        key=f"descargar_historial_{auditoria['id']}",
    )
    if st.button(traducir("Eliminar esta auditoría", "Delete this review")):
        try:
            almacen.eliminar_auditoria(usuario["id"], auditoria["id"])
            st.success(traducir("Auditoría eliminada del historial.", "Review removed from history."))
            st.rerun()
        except almacen.ErrorAcceso as error:
            st.error(str(error))


def pagina_usuarios(usuario):
    st.title(traducir("Administración de usuarios", "User administration"))
    st.caption(
        traducir(
            "Los registros nuevos siempre empiezan con el rol de usuario normal.",
            "New accounts are always created as regular users.",
        )
    )
    usuarios = almacen.listar_usuarios(usuario["id"])
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "ID": item["id"],
                    traducir("Usuario", "Username"): item["nombre_usuario"],
                    traducir("Rol", "Role"): nombre_rol(item["rol"]),
                    traducir("Activo", "Active"): bool(item["activo"]),
                    traducir("Creado", "Created"): item["creado_en"],
                }
                for item in usuarios
            ]
        ),
        width="stretch",
        hide_index=True,
    )
    objetivo = st.selectbox(
        traducir("Cuenta", "Account"),
        usuarios,
        format_func=lambda item: f"{item['nombre_usuario']} · {nombre_rol(item['rol'])}",
    )
    with st.form("cambiar_permisos"):
        rol = st.selectbox(
            traducir("Rol", "Role"),
            ROLES_ORDENADOS,
            index=ROLES_ORDENADOS.index(objetivo["rol"]),
            format_func=nombre_rol,
        )
        activo = st.checkbox(
            traducir("Cuenta activa", "Account enabled"),
            value=bool(objetivo["activo"]),
        )
        guardar = st.form_submit_button(
            traducir("Guardar permisos", "Save permissions"),
            type="primary",
        )
    if guardar:
        try:
            almacen.actualizar_usuario(usuario["id"], objetivo["id"], rol, activo)
            st.success(traducir("Permisos actualizados.", "Permissions updated."))
            st.rerun()
        except almacen.ErrorAcceso as error:
            st.error(str(error))


def pagina_tecnica(usuario):
    st.title(traducir("Configuración técnica", "Technical settings"))
    st.caption(
        traducir(
            "Solo el técnico modifica estos ajustes. Este perfil no puede abrir documentos, prompts ni resultados.",
            "Only technicians can change these settings. This role cannot view documents, prompts or results.",
        )
    )
    modelos, error_ollama = cargar_modelos_locales()
    if error_ollama:
        st.error(error_ollama)
    elif modelos:
        st.success(f"{traducir('Modelos locales disponibles', 'Local models available')}: {', '.join(modelos)}")
    else:
        st.warning(traducir("Ollama responde, pero no hay modelos instalados.", "Ollama is running but has no installed models."))

    ajustes = almacen.listar_ajustes(usuario["id"])
    predeterminado_modelo = ajustes.get("modelo_ollama", "")
    modelo_opciones = [""] + modelos
    modelo_guardado = st.selectbox(
        traducir("Modelo predeterminado", "Default model"),
        modelo_opciones,
        index=modelo_opciones.index(predeterminado_modelo)
        if predeterminado_modelo in modelo_opciones
        else 0,
        format_func=lambda valor: valor or traducir("Sin seleccionar", "Not selected"),
    )

    ruta_actual = ajustes.get("ruta_tesseract", os.getenv("TESSERACT_CMD", ""))
    ruta_ocr = st.text_input(
        traducir("Ruta local de Tesseract", "Local Tesseract path"),
        value=ruta_actual,
        placeholder=r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    )
    idioma_ocr = st.selectbox(
        traducir("Idiomas OCR instalados", "Installed OCR languages"),
        ["spa+eng", "spa", "eng"],
        index=["spa+eng", "spa", "eng"].index(ajustes.get("idioma_ocr", "spa+eng"))
        if ajustes.get("idioma_ocr", "spa+eng") in ["spa+eng", "spa", "eng"]
        else 0,
    )
    if st.button(traducir("Guardar configuración técnica", "Save technical settings"), type="primary"):
        try:
            almacen.guardar_ajustes(
                usuario["id"],
                {
                    "modelo_ollama": modelo_guardado,
                    "ruta_tesseract": ruta_ocr,
                    "idioma_ocr": idioma_ocr,
                },
            )
            st.success(traducir("Configuración guardada localmente.", "Settings saved locally."))
            st.rerun()
        except almacen.ErrorAcceso as error:
            st.error(str(error))

    st.subheader(traducir("Diagnóstico OCR", "OCR diagnostics"))
    try:
        pytesseract.pytesseract.tesseract_cmd = ruta_ocr or os.getenv("TESSERACT_CMD", "tesseract")
        version = str(pytesseract.get_tesseract_version())
        idiomas = pytesseract.get_languages(config="")
        st.write(f"Tesseract: {version}")
        st.write(
            f"{traducir('Idiomas disponibles', 'Available languages')}: "
            + (", ".join(idiomas) if idiomas else traducir("Ninguno", "None"))
        )
        if idioma_ocr not in idiomas:
            st.warning(
                traducir(
                    f"Falta instalar al menos uno de los paquetes de idioma requeridos: {idioma_ocr}.",
                    f"Install the required OCR language data: {idioma_ocr}.",
                )
            )
    except (pytesseract.TesseractNotFoundError, pytesseract.TesseractError, OSError) as error:
        st.error(
            traducir(
                f"Tesseract no está listo. Comprueba la ruta e instala los datos de idioma: {error}",
                f"Tesseract is unavailable. Check its path and language data: {error}",
            )
        )

    st.subheader(traducir("Alcance del diagnóstico", "Diagnostic scope"))
    st.info(traducir("Ollama: 127.0.0.1:11434 · Streamlit: 127.0.0.1:8501 · Telemetría: desactivada", "Ollama: 127.0.0.1:11434 · Streamlit: 127.0.0.1:8501 · Telemetry: disabled"))


def pagina_perfil(usuario):
    st.title(traducir("Mi cuenta", "My account"))
    st.write(f"{traducir('Usuario', 'Username')}: **{usuario['nombre_usuario']}**")
    st.write(f"{traducir('Rol', 'Role')}: **{nombre_rol(usuario['rol'])}**")
    st.write(f"{traducir('Cuenta creada', 'Account created')}: {usuario['creado_en']}")
    st.subheader(traducir("Cambiar contraseña", "Change password"))
    with st.form("cambiar_contrasena"):
        actual = st.text_input(traducir("Contraseña actual", "Current password"), type="password")
        nueva = st.text_input(
            traducir("Nueva contraseña (mínimo 12 caracteres)", "New password (12 characters minimum)"),
            type="password",
        )
        confirmar = st.text_input(traducir("Confirmar nueva contraseña", "Confirm new password"), type="password")
        guardar = st.form_submit_button(traducir("Actualizar contraseña", "Update password"))
    if guardar:
        if nueva != confirmar:
            st.error(traducir("Las contraseñas no coinciden.", "Passwords do not match."))
        else:
            try:
                almacen.cambiar_contrasena(usuario["id"], actual, nueva)
                st.success(traducir("Contraseña actualizada.", "Password updated."))
            except almacen.ErrorAcceso as error:
                st.error(str(error))


def main():
    usuario_id = st.session_state.get("usuario_id")
    usuario = almacen.obtener_usuario(usuario_id) if usuario_id else None
    if not usuario or not usuario["activo"]:
        st.session_state.pop("usuario_id", None)
        pantalla_acceso()
        return

    idioma_actual = st.session_state.get("idioma_interfaz", "Español")
    idioma = st.sidebar.selectbox(
        "Idioma / Language",
        ["Español", "English"],
        index=["Español", "English"].index(idioma_actual)
        if idioma_actual in ["Español", "English"]
        else 0,
        key="selector_idioma",
    )
    st.session_state["idioma_interfaz"] = idioma
    st.sidebar.title(traducir("Auditoría", "Document review"))
    st.sidebar.caption(traducir("Espacio local y privado", "Private local workspace"))
    st.sidebar.divider()

    if usuario["rol"] == "jefe":
        paginas = [
            traducir("Comparar documentos", "Compare documents"),
            traducir("Prompts guardados", "Saved prompts"),
            traducir("Historial", "History"),
            traducir("Usuarios y permisos", "Users and permissions"),
        ]
    elif usuario["rol"] == "usuario":
        paginas = [
            traducir("Comparar documentos", "Compare documents"),
            traducir("Prompts guardados", "Saved prompts"),
            traducir("Historial", "History"),
        ]
    else:
        paginas = [traducir("Configuración técnica", "Technical settings")]
    paginas.append(traducir("Mi cuenta", "My account"))

    pagina = st.sidebar.radio(traducir("Herramientas", "Tools"), paginas)
    st.sidebar.divider()
    st.sidebar.write(f"**{usuario['nombre_usuario']}**")
    st.sidebar.caption(nombre_rol(usuario["rol"]))
    if st.sidebar.button(traducir("Cerrar sesión", "Sign out"), width="stretch"):
        st.session_state.pop("usuario_id", None)
        st.session_state.pop("usuario_nombre", None)
        st.session_state.pop("resultados_auditoria", None)
        st.rerun()

    if pagina == traducir("Comparar documentos", "Compare documents"):
        if usuario["rol"] == "tecnico":
            st.error(traducir("Tu rol no permite abrir documentos ni resultados.", "Your role cannot open documents or results."))
        else:
            ajustes = {
                clave: almacen.obtener_ajuste(clave)
                for clave in ("modelo_ollama", "ruta_tesseract", "idioma_ocr")
            }
            pagina_auditoria(usuario, ajustes)
    elif pagina == traducir("Prompts guardados", "Saved prompts"):
        if usuario["rol"] == "tecnico":
            st.error(traducir("Tu rol no permite acceder a los prompts.", "Your role cannot access prompts."))
        else:
            pagina_prompts(usuario)
    elif pagina == traducir("Historial", "History"):
        if usuario["rol"] == "tecnico":
            st.error(traducir("Tu rol no permite acceder al historial.", "Your role cannot access history."))
        else:
            pagina_historial(usuario)
    elif pagina == traducir("Usuarios y permisos", "Users and permissions"):
        if usuario["rol"] != "jefe":
            st.error(traducir("Solo un jefe puede administrar usuarios.", "Only a manager can administer users."))
        else:
            pagina_usuarios(usuario)
    elif pagina == traducir("Configuración técnica", "Technical settings"):
        if usuario["rol"] not in {"jefe", "tecnico"}:
            st.error(traducir("No tienes acceso a esta sección.", "You do not have access to this section."))
        else:
            pagina_tecnica(usuario)
    elif pagina == traducir("Mi cuenta", "My account"):
        pagina_perfil(usuario)


main()
