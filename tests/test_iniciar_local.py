from contextlib import closing
import sqlite3
import tempfile
import unittest
from pathlib import Path

from iniciar_local import migrar_base_datos_anterior


class PruebasInicioLocal(unittest.TestCase):
    def test_migra_base_existente_sin_reemplazar_destino(self):
        with tempfile.TemporaryDirectory() as directorio:
            ruta = Path(directorio)
            origen = ruta / "proyecto" / "auditoria.sqlite3"
            destino = ruta / "perfil" / "auditoria.sqlite3"
            origen.parent.mkdir()
            with closing(sqlite3.connect(origen)) as conexion, conexion:
                conexion.execute("CREATE TABLE cuentas (nombre TEXT)")
                conexion.execute("INSERT INTO cuentas VALUES ('local')")

            migrar_base_datos_anterior(origen, destino)

            with closing(sqlite3.connect(destino)) as conexion, conexion:
                self.assertEqual(
                    conexion.execute("SELECT nombre FROM cuentas").fetchone()[0],
                    "local",
                )
            with closing(sqlite3.connect(destino)) as conexion, conexion:
                conexion.execute("UPDATE cuentas SET nombre = 'perfil'")

            migrar_base_datos_anterior(origen, destino)

            with closing(sqlite3.connect(destino)) as conexion, conexion:
                self.assertEqual(
                    conexion.execute("SELECT nombre FROM cuentas").fetchone()[0],
                    "perfil",
                )


if __name__ == "__main__":
    unittest.main()
