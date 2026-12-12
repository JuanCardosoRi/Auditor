import os
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

from platformdirs import user_data_dir


def migrar_base_datos_anterior(ruta_origen, ruta_destino):
    origen = Path(ruta_origen)
    destino = Path(ruta_destino)
    if destino.exists() or not origen.is_file():
        return
    destino.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(origen)) as conexion_origen:
        with closing(sqlite3.connect(destino)) as conexion_destino:
            conexion_origen.backup(conexion_destino)


def main():
    ruta_datos = Path(user_data_dir("AuditoriaDocumental", appauthor=False))
    ruta_datos.mkdir(parents=True, exist_ok=True)
    if "AUDITORIA_DB_PATH" not in os.environ:
        ruta_destino = ruta_datos / "auditoria_local.sqlite3"
        ruta_anterior = Path(__file__).parent / "data" / "auditoria_local.sqlite3"
        migrar_base_datos_anterior(ruta_anterior, ruta_destino)
        os.environ["AUDITORIA_DB_PATH"] = str(ruta_destino)
    os.environ.setdefault("STREAMLIT_SERVER_ADDRESS", "127.0.0.1")
    os.environ.setdefault("STREAMLIT_SERVER_ENABLE_CORS", "true")
    os.environ.setdefault("STREAMLIT_SERVER_ENABLE_XSRF_PROTECTION", "true")
    os.environ.setdefault("STREAMLIT_BROWSER_GATHER_USAGE_STATS", "false")
    aplicacion = Path(__file__).with_name("app_streamlit.py")
    sys.argv = [
        "streamlit",
        "run",
        str(aplicacion),
        "--server.address",
        "127.0.0.1",
    ]

    from streamlit.web import cli

    cli.main()


if __name__ == "__main__":
    main()
