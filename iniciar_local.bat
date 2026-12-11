@echo off
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    py -3 -m venv .venv
    if errorlevel 1 (
        echo No se pudo crear el entorno virtual. Instala Python 3 y vuelve a intentarlo.
        pause
        exit /b 1
    )
)

".venv\Scripts\python.exe" -c "import streamlit, pandas, pymupdf, docx, openpyxl, PIL, pytesseract, requests, reportlab" >nul 2>nul
if errorlevel 1 (
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo No se pudieron instalar las dependencias.
        pause
        exit /b 1
    )
)

".venv\Scripts\python.exe" -m streamlit run app_streamlit.py --server.address 127.0.0.1 --server.port 8501
pause
