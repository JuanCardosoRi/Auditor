import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path


RUTA_BASE_DATOS = Path(
    os.getenv("AUDITORIA_DB_PATH", Path(__file__).parent / "data" / "auditoria_local.sqlite3")
)
ROLES_VALIDOS = {"jefe", "usuario", "tecnico"}
ITERACIONES_HASH = 310_000
SALT_FICTICIO = bytes.fromhex("847c5f3278dca3223c6649a18f13bc24")
HASH_FICTICIO = hashlib.pbkdf2_hmac("sha256", b"clave-ficticia", SALT_FICTICIO, ITERACIONES_HASH)
PATRON_SCRIPT = re.compile(
    r"<\s*(?:script|iframe|object|embed|svg)\b|javascript\s*:|"
    r"\bon[a-z]{2,}\s*=|<\?php|^\s*#!",
    re.IGNORECASE | re.MULTILINE,
)


class ErrorAcceso(ValueError):
    pass


def _ahora():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def _conexion():
    RUTA_BASE_DATOS.parent.mkdir(parents=True, exist_ok=True)
    conexion = sqlite3.connect(RUTA_BASE_DATOS, timeout=10)
    conexion.row_factory = sqlite3.Row
    conexion.execute("PRAGMA foreign_keys = ON")
    conexion.execute("PRAGMA busy_timeout = 10000")
    try:
        yield conexion
        conexion.commit()
    except Exception:
        conexion.rollback()
        raise
    finally:
        conexion.close()


def inicializar_base_datos():
    with _conexion() as conexion:
        conexion.executescript(
            """
            CREATE TABLE IF NOT EXISTS usuarios (
                id INTEGER PRIMARY KEY,
                nombre_usuario TEXT NOT NULL UNIQUE COLLATE NOCASE,
                sal BLOB NOT NULL,
                hash_clave BLOB NOT NULL,
                rol TEXT NOT NULL CHECK (rol IN ('jefe', 'usuario', 'tecnico')),
                rol_solicitado TEXT CHECK (rol_solicitado IS NULL OR rol_solicitado IN ('jefe', 'usuario', 'tecnico')),
                solicitud_rol_estado TEXT NOT NULL DEFAULT 'ninguna'
                    CHECK (solicitud_rol_estado IN ('ninguna', 'pendiente', 'aprobada', 'rechazada')),
                activo INTEGER NOT NULL DEFAULT 1 CHECK (activo IN (0, 1)),
                creado_en TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS prompts (
                id INTEGER PRIMARY KEY,
                propietario_id INTEGER NOT NULL REFERENCES usuarios(id),
                nombre TEXT NOT NULL,
                contenido TEXT NOT NULL,
                compartido INTEGER NOT NULL DEFAULT 0 CHECK (compartido IN (0, 1)),
                creado_en TEXT NOT NULL,
                actualizado_en TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS auditorias (
                id INTEGER PRIMARY KEY,
                usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
                referencia TEXT NOT NULL,
                resultados_json TEXT NOT NULL,
                creado_en TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS ajustes (
                clave TEXT PRIMARY KEY,
                valor TEXT NOT NULL,
                actualizado_por INTEGER REFERENCES usuarios(id),
                actualizado_en TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS sesiones (
                id INTEGER PRIMARY KEY,
                usuario_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
                token_hash TEXT NOT NULL UNIQUE,
                expira_en TEXT NOT NULL,
                creado_en TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS indice_auditorias_usuario_fecha
                ON auditorias(usuario_id, creado_en DESC);
            CREATE INDEX IF NOT EXISTS indice_prompts_propietario
                ON prompts(propietario_id, compartido);
            CREATE INDEX IF NOT EXISTS indice_sesiones_usuario
                ON sesiones(usuario_id, expira_en);
            """
        )
        columnas_usuario = {
            fila["name"] for fila in conexion.execute("PRAGMA table_info(usuarios)")
        }
        if "rol_solicitado" not in columnas_usuario:
            conexion.execute("ALTER TABLE usuarios ADD COLUMN rol_solicitado TEXT")
        if "solicitud_rol_estado" not in columnas_usuario:
            conexion.execute(
                "ALTER TABLE usuarios ADD COLUMN solicitud_rol_estado TEXT NOT NULL DEFAULT 'ninguna'"
            )


def _validar_nombre_usuario(nombre_usuario):
    nombre = nombre_usuario.strip().lower()
    if not re.fullmatch(r"[a-z0-9_.-]{3,32}", nombre):
        raise ErrorAcceso("El usuario debe tener 3-32 caracteres: letras, números, punto, guion o guion bajo.")
    return nombre


def _crear_campo_clave(clave):
    if not isinstance(clave, str) or not 12 <= len(clave) <= 1024:
        raise ErrorAcceso("La contraseña debe tener entre 12 y 1024 caracteres.")
    sal = secrets.token_bytes(16)
    hash_clave = hashlib.pbkdf2_hmac("sha256", clave.encode("utf-8"), sal, ITERACIONES_HASH)
    return sal, hash_clave


def contar_usuarios():
    inicializar_base_datos()
    with _conexion() as conexion:
        return conexion.execute("SELECT COUNT(*) FROM usuarios").fetchone()[0]


def validar_texto_plano(texto, campo, maximo):
    if not isinstance(texto, str):
        raise ErrorAcceso(f"{campo} debe ser texto.")
    texto = texto.strip()
    if not texto:
        raise ErrorAcceso(f"Completa el campo {campo.lower()}.")
    if len(texto) > maximo:
        raise ErrorAcceso(f"{campo} no puede superar {maximo} caracteres.")
    if any(ord(caracter) < 32 and caracter not in "\n\r\t" for caracter in texto):
        raise ErrorAcceso(f"{campo} contiene caracteres de control no permitidos.")
    if PATRON_SCRIPT.search(texto):
        raise ErrorAcceso(f"{campo} no puede contener etiquetas HTML ni scripts.")
    return texto


def registrar_usuario(nombre_usuario, clave, rol_solicitado="usuario"):
    nombre = _validar_nombre_usuario(nombre_usuario)
    sal, hash_clave = _crear_campo_clave(clave)
    if rol_solicitado not in ROLES_VALIDOS:
        raise ErrorAcceso("Selecciona un rol válido.")
    usuario_id = None
    with _conexion() as conexion:
        conexion.execute("BEGIN IMMEDIATE")
        existentes = conexion.execute("SELECT COUNT(*) FROM usuarios").fetchone()[0]
        rol = "jefe" if existentes == 0 else "usuario"
        rol_pedido = None if rol == "jefe" or rol_solicitado == "usuario" else rol_solicitado
        estado_solicitud = "pendiente" if rol_pedido else "ninguna"
        try:
            cursor = conexion.execute(
                """
                INSERT INTO usuarios
                    (nombre_usuario, sal, hash_clave, rol, rol_solicitado, solicitud_rol_estado, creado_en)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (nombre, sal, hash_clave, rol, rol_pedido, estado_solicitud, _ahora()),
            )
        except sqlite3.IntegrityError as error:
            raise ErrorAcceso("Ese nombre de usuario ya está registrado.") from error
        usuario_id = cursor.lastrowid
    return obtener_usuario(usuario_id)


def autenticar_usuario(nombre_usuario, clave):
    if not isinstance(nombre_usuario, str) or not isinstance(clave, str):
        raise ErrorAcceso("Completa el usuario y la contraseña.")
    if not nombre_usuario.strip() or not clave or len(clave) > 1024:
        raise ErrorAcceso("Completa el usuario y la contraseña.")
    nombre = nombre_usuario.strip().lower()
    with _conexion() as conexion:
        fila = conexion.execute(
            "SELECT * FROM usuarios WHERE nombre_usuario = ? COLLATE NOCASE",
            (nombre,),
        ).fetchone()

    sal = bytes(fila["sal"]) if fila else SALT_FICTICIO
    esperado = bytes(fila["hash_clave"]) if fila else HASH_FICTICIO
    proporcionado = hashlib.pbkdf2_hmac(
        "sha256",
        clave.encode("utf-8"),
        sal,
        ITERACIONES_HASH,
    )
    if not fila or not fila["activo"] or not hmac.compare_digest(esperado, proporcionado):
        raise ErrorAcceso("Usuario o contraseña incorrectos, o cuenta desactivada.")
    return {
        "id": fila["id"],
        "nombre_usuario": fila["nombre_usuario"],
        "rol": fila["rol"],
        "rol_solicitado": fila["rol_solicitado"],
        "solicitud_rol_estado": fila["solicitud_rol_estado"],
        "activo": fila["activo"],
        "creado_en": fila["creado_en"],
    }


def obtener_usuario(usuario_id):
    with _conexion() as conexion:
        fila = conexion.execute(
            """
            SELECT id, nombre_usuario, rol, rol_solicitado, solicitud_rol_estado, activo, creado_en
            FROM usuarios WHERE id = ?
            """,
            (usuario_id,),
        ).fetchone()
    return dict(fila) if fila else None


def _obtener_actor_activo(conexion, usuario_id):
    fila = conexion.execute(
        """
        SELECT id, nombre_usuario, rol, rol_solicitado, solicitud_rol_estado, activo, creado_en
        FROM usuarios WHERE id = ?
        """,
        (usuario_id,),
    ).fetchone()
    actor = dict(fila) if fila else None
    if not actor or not actor["activo"]:
        raise ErrorAcceso("La cuenta ya no está disponible.")
    return actor


def cambiar_contrasena(usuario_id, clave_actual, clave_nueva):
    sal_nueva, hash_nuevo = _crear_campo_clave(clave_nueva)
    with _conexion() as conexion:
        conexion.execute("BEGIN IMMEDIATE")
        fila = conexion.execute(
            "SELECT sal, hash_clave, activo FROM usuarios WHERE id = ?",
            (usuario_id,),
        ).fetchone()
        if not fila or not fila["activo"]:
            raise ErrorAcceso("La cuenta ya no está disponible.")
        hash_actual = hashlib.pbkdf2_hmac(
            "sha256",
            clave_actual.encode("utf-8"),
            bytes(fila["sal"]),
            ITERACIONES_HASH,
        )
        if not hmac.compare_digest(bytes(fila["hash_clave"]), hash_actual):
            raise ErrorAcceso("La contraseña actual no es correcta.")
        conexion.execute(
            "UPDATE usuarios SET sal = ?, hash_clave = ? WHERE id = ?",
            (sal_nueva, hash_nuevo, usuario_id),
        )
        conexion.execute("DELETE FROM sesiones WHERE usuario_id = ?", (usuario_id,))


def listar_usuarios(actor_id):
    with _conexion() as conexion:
        conexion.execute("BEGIN")
        actor = _obtener_actor_activo(conexion, actor_id)
        if actor["rol"] != "jefe":
            raise ErrorAcceso("Solo el jefe puede administrar usuarios.")
        return [
            dict(fila)
            for fila in conexion.execute(
                """
                SELECT id, nombre_usuario, rol, rol_solicitado, solicitud_rol_estado, activo, creado_en
                FROM usuarios ORDER BY nombre_usuario
                """
            )
        ]


def actualizar_usuario(actor_id, usuario_objetivo_id, rol, activo):
    if rol not in ROLES_VALIDOS:
        raise ErrorAcceso("El rol indicado no es válido.")
    with _conexion() as conexion:
        conexion.execute("BEGIN IMMEDIATE")
        actor = _obtener_actor_activo(conexion, actor_id)
        if actor["rol"] != "jefe":
            raise ErrorAcceso("Solo el jefe puede administrar usuarios.")
        objetivo = conexion.execute(
            "SELECT id, rol, activo FROM usuarios WHERE id = ?",
            (usuario_objetivo_id,),
        ).fetchone()
        if not objetivo:
            raise ErrorAcceso("La cuenta seleccionada ya no existe.")
        if objetivo["id"] == actor_id and (rol != "jefe" or not activo):
            raise ErrorAcceso("No puedes quitarte el rol de jefe ni desactivar tu propia cuenta.")
        mantiene_jefe = objetivo["rol"] == "jefe" and objetivo["activo"] and (
            rol != "jefe" or not activo
        )
        if mantiene_jefe:
            otros_jefes = conexion.execute(
                "SELECT COUNT(*) FROM usuarios WHERE rol = 'jefe' AND activo = 1 AND id != ?",
                (usuario_objetivo_id,),
            ).fetchone()[0]
            if otros_jefes == 0:
                raise ErrorAcceso("Debe quedar al menos un jefe activo.")
        conexion.execute(
            """
            UPDATE usuarios
            SET rol = ?, activo = ?,
                solicitud_rol_estado = CASE
                    WHEN rol_solicitado = ? THEN 'aprobada'
                    WHEN solicitud_rol_estado = 'pendiente' THEN 'rechazada'
                    ELSE solicitud_rol_estado
                END
            WHERE id = ?
            """,
            (rol, int(activo), rol, usuario_objetivo_id),
        )
    return obtener_usuario(usuario_objetivo_id)


def resolver_solicitud_rol(actor_id, usuario_objetivo_id, aprobar):
    with _conexion() as conexion:
        conexion.execute("BEGIN IMMEDIATE")
        actor = _obtener_actor_activo(conexion, actor_id)
        if actor["rol"] != "jefe":
            raise ErrorAcceso("Solo el jefe puede aprobar solicitudes de rol.")
        objetivo = conexion.execute(
            """
            SELECT id, rol, rol_solicitado, solicitud_rol_estado, activo
            FROM usuarios WHERE id = ?
            """,
            (usuario_objetivo_id,),
        ).fetchone()
        if not objetivo or objetivo["solicitud_rol_estado"] != "pendiente":
            raise ErrorAcceso("La solicitud ya fue atendida o no existe.")
        rol_final = objetivo["rol_solicitado"] if aprobar else objetivo["rol"]
        if aprobar and not objetivo["activo"]:
            raise ErrorAcceso("Activa la cuenta antes de aprobar su solicitud.")
        conexion.execute(
            """
            UPDATE usuarios
            SET rol = ?, solicitud_rol_estado = ?
            WHERE id = ?
            """,
            (rol_final, "aprobada" if aprobar else "rechazada", usuario_objetivo_id),
        )
    return obtener_usuario(usuario_objetivo_id)


def _hash_token(token):
    if not isinstance(token, str) or not re.fullmatch(r"[A-Za-z0-9_-]{40,256}", token):
        return None
    return hashlib.sha256(token.encode("ascii", errors="ignore")).hexdigest()


def crear_sesion_persistente(usuario_id, token, dias=30):
    token_hash = _hash_token(token)
    if not token_hash or not 1 <= dias <= 30:
        raise ErrorAcceso("No se pudo crear una sesión persistente válida.")
    creado = datetime.now(timezone.utc)
    expiracion = (creado + timedelta(days=dias)).isoformat(timespec="seconds")
    with _conexion() as conexion:
        conexion.execute("BEGIN IMMEDIATE")
        actor = _obtener_actor_activo(conexion, usuario_id)
        conexion.execute("DELETE FROM sesiones WHERE expira_en <= ?", (_ahora(),))
        conexion.execute(
            "INSERT INTO sesiones (usuario_id, token_hash, expira_en, creado_en) VALUES (?, ?, ?, ?)",
            (actor["id"], token_hash, expiracion, creado.isoformat(timespec="seconds")),
        )


def autenticar_sesion_persistente(token):
    token_hash = _hash_token(token)
    if not token_hash:
        return None
    ahora = _ahora()
    with _conexion() as conexion:
        fila = conexion.execute(
            """
            SELECT u.id, u.nombre_usuario, u.rol, u.rol_solicitado,
                   u.solicitud_rol_estado, u.activo, u.creado_en, s.expira_en
            FROM sesiones s
            JOIN usuarios u ON u.id = s.usuario_id
            WHERE s.token_hash = ?
            """,
            (token_hash,),
        ).fetchone()
        if not fila or not fila["activo"] or fila["expira_en"] <= ahora:
            conexion.execute("DELETE FROM sesiones WHERE token_hash = ?", (token_hash,))
            return None
        return dict(fila)


def revocar_sesion_persistente(token):
    token_hash = _hash_token(token)
    if not token_hash:
        return
    with _conexion() as conexion:
        conexion.execute("DELETE FROM sesiones WHERE token_hash = ?", (token_hash,))


def listar_prompts(usuario_id):
    with _conexion() as conexion:
        conexion.execute("BEGIN")
        actor = _obtener_actor_activo(conexion, usuario_id)
        if actor["rol"] == "tecnico":
            raise ErrorAcceso("El perfil técnico no tiene acceso a los prompts.")
        filas = conexion.execute(
            """
            SELECT p.*, u.nombre_usuario AS propietario
            FROM prompts p
            JOIN usuarios u ON u.id = p.propietario_id
            WHERE p.compartido = 1 OR p.propietario_id = ?
            ORDER BY p.compartido DESC, p.nombre COLLATE NOCASE
            """,
            (usuario_id,),
        )
        return [dict(fila) for fila in filas]


def guardar_prompt(usuario_id, nombre, contenido, prompt_id=None, compartir=False):
    nombre = validar_texto_plano(nombre, "Nombre del prompt", 80)
    contenido = validar_texto_plano(contenido, "Prompt", 2000)
    with _conexion() as conexion:
        conexion.execute("BEGIN IMMEDIATE")
        actor = _obtener_actor_activo(conexion, usuario_id)
        if actor["rol"] == "tecnico":
            raise ErrorAcceso("El perfil técnico no puede administrar prompts.")
        if compartir and actor["rol"] != "jefe":
            raise ErrorAcceso("Solo el jefe puede publicar prompts compartidos.")
        if prompt_id is None:
            cursor = conexion.execute(
                """
                INSERT INTO prompts (propietario_id, nombre, contenido, compartido, creado_en, actualizado_en)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (usuario_id, nombre, contenido, int(compartir), _ahora(), _ahora()),
            )
            prompt_id = cursor.lastrowid
        else:
            existente = conexion.execute(
                "SELECT * FROM prompts WHERE id = ?",
                (prompt_id,),
            ).fetchone()
            puede_editar = existente and (
                existente["propietario_id"] == usuario_id
                or (actor["rol"] == "jefe" and existente["compartido"])
            )
            if not puede_editar:
                raise ErrorAcceso("No tienes permiso para modificar este prompt.")
            if existente["compartido"] and actor["rol"] == "jefe":
                compartir = True
            conexion.execute(
                """
                UPDATE prompts
                SET nombre = ?, contenido = ?, compartido = ?, actualizado_en = ?
                WHERE id = ?
                """,
                (nombre, contenido, int(compartir), _ahora(), prompt_id),
            )
    return prompt_id


def eliminar_prompt(usuario_id, prompt_id):
    with _conexion() as conexion:
        conexion.execute("BEGIN IMMEDIATE")
        actor = _obtener_actor_activo(conexion, usuario_id)
        if actor["rol"] == "tecnico":
            raise ErrorAcceso("El perfil técnico no puede administrar prompts.")
        existente = conexion.execute("SELECT * FROM prompts WHERE id = ?", (prompt_id,)).fetchone()
        puede_eliminar = existente and (
            existente["propietario_id"] == usuario_id
            or (actor["rol"] == "jefe" and existente["compartido"])
        )
        if not puede_eliminar:
            raise ErrorAcceso("No tienes permiso para eliminar este prompt.")
        conexion.execute("DELETE FROM prompts WHERE id = ?", (prompt_id,))


def guardar_auditoria(usuario_id, referencia, resultados):
    resultados_sanitizados = [
        {
            "documento": str(resultado.get("documento", ""))[:255],
            "criterio": str(resultado.get("criterio", ""))[:2000],
            "estado": str(resultado.get("estado", ""))[:32],
            "detalle": str(resultado.get("detalle", ""))[:5000],
            "evidencia_referencia": str(resultado.get("evidencia_referencia", ""))[:2000],
            "evidencia_evaluada": str(resultado.get("evidencia_evaluada", ""))[:2000],
        }
        for resultado in resultados
    ]
    with _conexion() as conexion:
        conexion.execute("BEGIN IMMEDIATE")
        actor = _obtener_actor_activo(conexion, usuario_id)
        if actor["rol"] == "tecnico":
            raise ErrorAcceso("El perfil técnico no puede guardar ni consultar auditorías.")
        cursor = conexion.execute(
            """
            INSERT INTO auditorias (usuario_id, referencia, resultados_json, creado_en)
            VALUES (?, ?, ?, ?)
            """,
            (
                usuario_id,
                str(referencia)[:255],
                json.dumps(resultados_sanitizados, ensure_ascii=False),
                _ahora(),
            ),
        )
        return cursor.lastrowid


def listar_auditorias(usuario_id):
    with _conexion() as conexion:
        conexion.execute("BEGIN")
        actor = _obtener_actor_activo(conexion, usuario_id)
        if actor["rol"] == "tecnico":
            raise ErrorAcceso("El perfil técnico no puede consultar auditorías.")
        if actor["rol"] == "jefe":
            filas = conexion.execute(
                """
                SELECT a.*, u.nombre_usuario
                FROM auditorias a
                JOIN usuarios u ON u.id = a.usuario_id
                ORDER BY a.creado_en DESC
                LIMIT 200
                """
            )
        else:
            filas = conexion.execute(
                """
                SELECT a.*, u.nombre_usuario
                FROM auditorias a
                JOIN usuarios u ON u.id = a.usuario_id
                WHERE a.usuario_id = ?
                ORDER BY a.creado_en DESC
                LIMIT 200
                """,
                (usuario_id,),
            )
        auditorias = []
        for fila in filas:
            auditoria = dict(fila)
            auditoria["resultados"] = json.loads(auditoria.pop("resultados_json"))
            auditorias.append(auditoria)
        return auditorias


def eliminar_auditoria(usuario_id, auditoria_id):
    with _conexion() as conexion:
        conexion.execute("BEGIN IMMEDIATE")
        actor = _obtener_actor_activo(conexion, usuario_id)
        if actor["rol"] == "tecnico":
            raise ErrorAcceso("El perfil técnico no puede administrar auditorías.")
        auditoria = conexion.execute(
            "SELECT usuario_id FROM auditorias WHERE id = ?",
            (auditoria_id,),
        ).fetchone()
        if not auditoria or (
            actor["rol"] != "jefe" and auditoria["usuario_id"] != usuario_id
        ):
            raise ErrorAcceso("No tienes permiso para eliminar esta auditoría.")
        conexion.execute("DELETE FROM auditorias WHERE id = ?", (auditoria_id,))


def obtener_ajuste(clave, predeterminado=""):
    with _conexion() as conexion:
        fila = conexion.execute("SELECT valor FROM ajustes WHERE clave = ?", (clave,)).fetchone()
    return fila["valor"] if fila else predeterminado


def listar_ajustes(usuario_id):
    with _conexion() as conexion:
        conexion.execute("BEGIN")
        actor = _obtener_actor_activo(conexion, usuario_id)
        if actor["rol"] not in {"jefe", "tecnico"}:
            raise ErrorAcceso("Solo jefe o técnico pueden consultar la configuración del sistema.")
        return {fila["clave"]: fila["valor"] for fila in conexion.execute("SELECT clave, valor FROM ajustes")}


def guardar_ajustes(usuario_id, valores):
    permitidos = {"modelo_ollama", "ruta_tesseract", "idioma_ocr"}
    if set(valores) - permitidos:
        raise ErrorAcceso("Se intentó modificar un ajuste no permitido.")
    with _conexion() as conexion:
        conexion.execute("BEGIN IMMEDIATE")
        actor = _obtener_actor_activo(conexion, usuario_id)
        if actor["rol"] != "tecnico":
            raise ErrorAcceso("Solo el técnico puede cambiar la configuración del sistema.")
        for clave, valor in valores.items():
            conexion.execute(
                """
                INSERT INTO ajustes (clave, valor, actualizado_por, actualizado_en)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(clave) DO UPDATE SET
                    valor = excluded.valor,
                    actualizado_por = excluded.actualizado_por,
                    actualizado_en = excluded.actualizado_en
                """,
                (clave, str(valor).strip(), usuario_id, _ahora()),
            )
