# 004 - Registro, sesiones persistentes e instalación

Fecha: 2026-12-11

- Se documentó la descarga, instalación local, ejecución y API Python en el README de GitHub.
- Se empaquetó la aplicación con `pyproject.toml` y se agregó el comando `auditor-documental-local`.
- El iniciador conserva los datos y cuentas existentes al migrar la base SQLite del proyecto a la carpeta local del usuario.
- Se agregaron recuadros independientes para A y B y selector reversible para marcar el documento de referencia.
- Se incorporó solicitud explícita de los roles jefe y técnico, pendiente de aprobación por un jefe.
- Se agregó la opción «Recordarme durante 30 días» con token aleatorio en cookie y almacenamiento del hash en SQLite.
- Se implementó la restauración de sesión al recargar la página, cierre que revoca el token y revocación al cambiar contraseña.
- Se valida el texto de los criterios antes de comparar y se añadieron pruebas de solicitudes, sesiones y entradas de script.
- Se actualizó el manual para reflejar los flujos y los límites locales de la cookie.
