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

".venv\Scripts\python.exe" -c "import streamlit, streamlit_cookies_controller, pandas, pymupdf, docx, openpyxl, PIL, pytesseract, requests, reportlab, platformdirs" >nul 2>nul
if errorlevel 1 (
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo No se pudieron instalar las dependencias.
        pause
        exit /b 1
    )
)

".venv\Scripts\python.exe" -m iniciar_local
pause
