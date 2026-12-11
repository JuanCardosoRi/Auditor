# 003 - Cuentas locales, permisos e historial

Fecha: 2026-12-11

- Se añadió inicio de sesión y registro local con contraseñas PBKDF2-SHA256 con sal individual y un mínimo de 12 caracteres.
- La primera cuenta recibe el rol jefe; los registros siguientes solo pueden crear usuarios normales.
- Se añadieron los roles jefe, usuario normal y técnico, con autorización comprobada tanto en la interfaz como en las operaciones SQLite.
- El jefe administra cuentas, roles, activación de usuarios, prompts compartidos e historial de todos.
- El usuario normal compara documentos y administra solo sus prompts e historial.
- El técnico configura el modelo Ollama y el OCR, y ve diagnósticos sin acceso a documentos, prompts o resultados.
- Se añadió selector de idioma español/inglés, perfil local y cambio de contraseña.
- Se añadió historial local SQLite con criterios, estados, detalles y citas de evidencia; no se guardan archivos ni el texto completo de los documentos.
- Se añadió administración local de prompts personales y compartidos.
