import os
from datetime import datetime

import pandas as pd
import streamlit as st

from documentos import EXTENSIONES_ADMITIDAS, ErrorDocumento, extraer_texto
from ollama_local import ErrorOllama, comparar_documentos, listar_modelos
from reportes import generar_reporte_pdf


st.set_page_config(
    page_title="Auditoría documental local",
    page_icon="A",
    layout="wide",
    initial_sidebar_state="collapsed",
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


@st.cache_data(ttl=8)
def cargar_modelos_locales():
    return listar_modelos()


def tabla_resultados(resultados):
    filas = [
        {
            "Estado": resultado["estado"].replace("_", " ").upper(),
            "Documento": resultado.get("documento", ""),
            "Criterio": resultado.get("criterio", ""),
            "Detalle": resultado.get("detalle", ""),
            "Evidencia referencia": resultado.get("evidencia_referencia", ""),
            "Evidencia evaluada": resultado.get("evidencia_evaluada", ""),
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

    return datos.style.map(estilo_estado, subset=["Estado"])


st.title("Auditoría documental")
st.markdown(
    "Comparación guiada por criterios, ejecutada en este equipo con un modelo Ollama local."
)
st.success("Privacidad local: los documentos y criterios se procesan en este equipo y no se guardan automáticamente.")

with st.sidebar:
    st.header("Motor de análisis")
    try:
        modelos = cargar_modelos_locales()
        ollama_disponible = True
        st.success("Ollama responde en este equipo.")
    except ErrorOllama as error:
        modelos = []
        ollama_disponible = False
        st.error(str(error))

    if modelos:
        modelo_predeterminado = os.getenv("OLLAMA_MODEL", "")
        indice_modelo = modelos.index(modelo_predeterminado) if modelo_predeterminado in modelos else 0
        modelo = st.selectbox("Modelo instalado", modelos, index=indice_modelo)
    else:
        modelo = st.text_input(
            "Nombre del modelo local",
            value=os.getenv("OLLAMA_MODEL", "qwen2.5:7b"),
            help="Este modelo debe estar instalado localmente en Ollama.",
        )
        if ollama_disponible:
            st.warning("No hay modelos instalados. Instala uno localmente antes de analizar.")

    if not ollama_disponible or not modelos:
        st.caption("Instala Ollama, inícialo y descarga un modelo local. Consulta handbook/README.md.")
        st.code("ollama pull qwen2.5:7b", language="powershell")

    st.divider()
    st.caption("Sin telemetría ni conexiones externas desde la aplicación.")

if not ollama_disponible:
    st.warning("Para iniciar una comparación, instala e inicia Ollama localmente. La app solo se conecta a este equipo.")
elif not modelos:
    st.warning("Ollama está activo, pero primero debes instalar un modelo local.")

st.subheader("1. Añade documentos")
archivos = st.file_uploader(
    "Selecciona documentos para comparar",
    type=list(EXTENSIONES_ADMITIDAS),
    accept_multiple_files=True,
    help="PDF, Word DOCX, Excel XLSX, CSV, TXT, Markdown, PNG o JPG. Máximo 50 MB por archivo.",
)

if archivos:
    indices = list(range(len(archivos)))
    indice_referencia = st.selectbox(
        "Documento de referencia",
        indices,
        format_func=lambda indice: archivos[indice].name,
    )
    opciones_evaluadas = [indice for indice in indices if indice != indice_referencia]
    indices_evaluados = st.multiselect(
        "Documentos que se compararán con la referencia",
        opciones_evaluados,
        default=opciones_evaluados,
        format_func=lambda indice: archivos[indice].name,
    )
else:
    indice_referencia = None
    indices_evaluados = []
    st.info("Añade al menos dos documentos para empezar una comparación.")

st.subheader("2. Define qué buscar y comparar")
criterios_texto = st.text_area(
    "Escribe un criterio por línea",
    placeholder=(
        "El nombre y la identificación deben coincidir con el documento de referencia.\n"
        "Compara las fechas y señala cualquier diferencia.\n"
        "Verifica si el total indicado es el mismo."
    ),
    height=150,
    help="Puedes introducir uno o varios criterios en lenguaje natural; se evaluará cada uno por separado.",
)
criterios = [
    criterio
    for criterio in (linea.strip().lstrip("-* ").strip() for linea in criterios_texto.splitlines())
    if criterio
]

puede_ejecutar = (
    bool(archivos)
    and len(archivos) >= 2
    and bool(indices_evaluados)
    and bool(criterios)
    and bool(modelo.strip())
    and ollama_disponible
    and modelo in modelos
)

ejecucion_actual = st.button("Iniciar auditoría", type="primary", disabled=not puede_ejecutar)

if ejecucion_actual:
    st.session_state["resultados_auditoria"] = []
    st.session_state.pop("reporte_auditoria_pdf", None)
    textos = {}
    with st.status("Leyendo documentos localmente...", expanded=True) as estado_lectura:
        for indice, archivo in enumerate(archivos):
            try:
                textos[indice] = extraer_texto(archivo.name, archivo.getvalue())
                st.write(f"Leído: {archivo.name}")
            except ErrorDocumento as error:
                st.error(f"No se pudo leer {archivo.name}: {error}")
        estado_lectura.update(label="Lectura de documentos finalizada", state="complete")

    if indice_referencia not in textos:
        st.error("No se pudo leer el documento de referencia; la comparación no se inició.")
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
                        "criterio": "Lectura del documento",
                        "detalle": "No se pudo extraer texto de este archivo.",
                        "evidencia_referencia": "",
                        "evidencia_evaluada": "",
                    }
                )
                procesados += len(criterios)
                st.session_state["resultados_auditoria"] = resultados.copy()
                tabla_viva.dataframe(tabla_resultados(resultados), width="stretch", hide_index=True)
                progreso.progress(min(procesados / total, 1.0))
                continue

            for numero_criterio, criterio in enumerate(criterios, start=1):
                mensaje_progreso.info(
                    f"Evaluando {documento.name} · criterio {numero_criterio} de {len(criterios)}"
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
                tabla_viva.dataframe(tabla_resultados(resultados), width="stretch", hide_index=True)
                progreso.progress(procesados / total)

        mensaje_progreso.success("Auditoría finalizada.")
        st.session_state["reporte_auditoria_pdf"] = generar_reporte_pdf(resultados, referencia.name)

resultados_actuales = st.session_state.get("resultados_auditoria", [])
if resultados_actuales:
    if not ejecucion_actual:
        st.subheader("Resultados de la auditoría")
        correctos = sum(resultado["estado"] == "correcto" for resultado in resultados_actuales)
        incorrectos = sum(resultado["estado"] == "incorrecto" for resultado in resultados_actuales)
        no_verificables = sum(resultado["estado"] == "no_verificable" for resultado in resultados_actuales)
        errores = sum(resultado["estado"] == "error" for resultado in resultados_actuales)
        metricas = st.columns(4)
        metricas[0].metric("Correctos", correctos)
        metricas[1].metric("Diferencias", incorrectos)
        metricas[2].metric("Sin verificar", no_verificables)
        metricas[3].metric("Errores", errores)
        st.dataframe(tabla_resultados(resultados_actuales), width="stretch", hide_index=True)

    if st.session_state.get("reporte_auditoria_pdf"):
        st.download_button(
            "Descargar reporte PDF",
            data=st.session_state["reporte_auditoria_pdf"],
            file_name=f"auditoria-{datetime.now().strftime('%Y%m%d-%H%M%S')}.pdf",
            mime="application/pdf",
            type="primary",
        )
