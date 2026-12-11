# 003 - Seguridad de cuentas y datos locales

Fecha: 2026-12-11

## Alcance del acceso local

El inicio de sesión separa roles dentro de la aplicación, pero la base SQLite local no está cifrada y las cuentas no sustituyen cuentas separadas de Windows. Cualquier persona con acceso a la sesión de Windows y a sus archivos puede potencialmente leer o borrar la base. Usa cuentas protegidas de Windows y cifrado de disco cuando el equipo almacene resultados sensibles.

## Primer jefe

Solo la primera cuenta creada cuando no hay usuarios recibe el rol jefe. No se ofrece elección de rol en el registro. Si se perdió el acceso al jefe, no edites directamente la base mientras la app está activa; protege una copia de respaldo y solicita asistencia de mantenimiento.

## No se puede iniciar sesión o trabajar

- Verifica que el usuario siga activo y que la contraseña tenga al menos 12 caracteres.
- Si una cuenta se desactiva, las sesiones existentes dejan de autorizar operaciones protegidas en la siguiente interacción.
- Debe permanecer al menos un jefe activo para administrar los accesos.
- La base se crea en `data/auditoria_local.sqlite3`; comprueba que la cuenta de Windows tenga permiso de escritura en la carpeta.

## Evidencia sensible

El historial local conserva citas de evidencia y criterios para que el equipo pueda revisar resultados. No conserva los archivos fuente. Elimina las auditorías que ya no deban retenerse; el jefe puede hacerlo para cualquier usuario y el usuario normal solo para su propio historial.
