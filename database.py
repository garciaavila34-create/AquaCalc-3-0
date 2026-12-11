"""Persistencia y control de propiedad de los registros de AquaCalc 3.0.

En producción, configurar DATABASE_URL a PostgreSQL persistente.
SQLite se ofrece solamente para desarrollo local y demostraciones.
"""
from __future__ import annotations
import json
import os
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

from sqlalchemy import (
    MetaData, Table, Column, Integer, String, Text, ForeignKey, create_engine,
    select, insert, update, delete, event,
)
from sqlalchemy.exc import IntegrityError
from auth import hash_password, verificar_password, validar_email, validar_password

metadata = MetaData()

usuarios = Table(
    "usuarios", metadata,
    Column("id", Integer, primary_key=True),
    Column("nombre", String(100), nullable=False),
    Column("email", String(254), unique=True, nullable=False),
    Column("password_hash", String(250), nullable=False),
    Column("intentos_fallidos", Integer, nullable=False, default=0),
    Column("bloqueado_hasta", String(40), nullable=True),
    Column("creado_en", String(40), nullable=False),
)
proyectos = Table(
    "proyectos", metadata,
    Column("id", Integer, primary_key=True),
    Column("usuario_id", Integer, ForeignKey("usuarios.id"), nullable=False, index=True),
    Column("nombre", String(120), nullable=False),
    Column("descripcion", String(500), nullable=False, default=""),
    Column("ubicacion", String(120), nullable=False, default=""),
    Column("creado_en", String(40), nullable=False),
)
analisis = Table(
    "analisis", metadata,
    Column("id", Integer, primary_key=True),
    Column("usuario_id", Integer, ForeignKey("usuarios.id"), nullable=False, index=True),
    Column("proyecto_id", Integer, ForeignKey("proyectos.id"), nullable=False, index=True),
    Column("codigo_muestra", String(100), nullable=False),
    Column("fecha_muestreo", String(10), nullable=False),
    Column("origen", String(100), nullable=False),
    Column("sitio", String(160), nullable=False),
    Column("caudal_m3_dia", String(50), nullable=False),
    Column("notas", Text, nullable=False, default=""),
    Column("resultados_json", Text, nullable=False),
    Column("creado_en", String(40), nullable=False),
)


def ahora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@lru_cache(maxsize=1)
def get_engine():
    url = os.environ.get("DATABASE_URL", "").strip()
    if not url:
        carpeta = Path(__file__).resolve().parent / "data"
        carpeta.mkdir(parents=True, exist_ok=True)
        url = f"sqlite:///{(carpeta / 'aquacalc3.db').as_posix()}"
    if url.startswith("postgres://"):
        url = "postgresql+psycopg://" + url[len("postgres://"):]
    elif url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    sqlite = url.startswith("sqlite:")
    engine = create_engine(
        url, pool_pre_ping=True,
        connect_args={"check_same_thread": False} if sqlite else {},
    )
    if sqlite:
        @event.listens_for(engine, "connect")
        def activar_foreign_keys(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
    return engine


def es_sqlite() -> bool:
    return get_engine().dialect.name == "sqlite"


def inicializar_db():
    metadata.create_all(get_engine())


def crear_usuario(nombre: str, email: str, password: str) -> dict:
    nombre = nombre.strip()
    if len(nombre) < 2 or len(nombre) > 100:
        raise ValueError("El nombre debe tener entre 2 y 100 caracteres.")
    email = validar_email(email)
    password_hash = hash_password(password)
    try:
        with get_engine().begin() as con:
            res = con.execute(insert(usuarios).values(
                nombre=nombre, email=email, password_hash=password_hash,
                intentos_fallidos=0, bloqueado_hasta=None, creado_en=ahora(),
            ))
            return {"id": res.inserted_primary_key[0], "nombre": nombre, "email": email}
    except IntegrityError:
        raise ValueError("Ya existe una cuenta registrada con ese correo.") from None


def iniciar_sesion(email: str, password: str) -> dict | None:
    """Máximo 5 intentos erróneos por cuenta antes de bloquear 15 minutos."""
    try:
        email = validar_email(email)
    except ValueError:
        return None
    with get_engine().begin() as con:
        row = con.execute(select(usuarios).where(usuarios.c.email == email)).mappings().first()
        if row is None:
            # Ejecutar un hash para no crear un atajo trivial de tiempo por usuario.
            verificar_password(password, hash_password("contraseña-ficticia-larga"))
            return None
        bloqueado = row["bloqueado_hasta"]
        if bloqueado and datetime.fromisoformat(bloqueado) > datetime.now(timezone.utc):
            return None
        if verificar_password(password, row["password_hash"]):
            con.execute(update(usuarios).where(usuarios.c.id == row["id"]).values(
                intentos_fallidos=0, bloqueado_hasta=None,
            ))
            return {"id": row["id"], "nombre": row["nombre"], "email": row["email"]}
        fallos = int(row["intentos_fallidos"] or 0) + 1
        hasta = (datetime.now(timezone.utc) + timedelta(minutes=15)).isoformat(timespec="seconds") if fallos >= 5 else None
        con.execute(update(usuarios).where(usuarios.c.id == row["id"]).values(
            intentos_fallidos=fallos, bloqueado_hasta=hasta,
        ))
    return None


def cambiar_password(usuario_id: int, actual: str, nueva: str):
    validar_password(nueva)
    with get_engine().begin() as con:
        row = con.execute(select(usuarios).where(usuarios.c.id == usuario_id)).mappings().first()
        if not row or not verificar_password(actual, row["password_hash"]):
            raise ValueError("La contraseña actual no es correcta.")
        con.execute(update(usuarios).where(usuarios.c.id == usuario_id).values(
            password_hash=hash_password(nueva), intentos_fallidos=0, bloqueado_hasta=None,
        ))


def crear_proyecto(usuario_id: int, nombre: str, descripcion: str = "", ubicacion: str = "") -> int:
    nombre = nombre.strip()
    if not (2 <= len(nombre) <= 120):
        raise ValueError("El proyecto debe tener un nombre de 2 a 120 caracteres.")
    with get_engine().begin() as con:
        res = con.execute(insert(proyectos).values(
            usuario_id=usuario_id, nombre=nombre,
            descripcion=descripcion.strip()[:500], ubicacion=ubicacion.strip()[:120],
            creado_en=ahora(),
        ))
        return res.inserted_primary_key[0]


def listar_proyectos(usuario_id: int) -> list[dict]:
    with get_engine().connect() as con:
        return [dict(r) for r in con.execute(
            select(proyectos).where(proyectos.c.usuario_id == usuario_id).order_by(proyectos.c.id.desc())
        ).mappings()]


def obtener_proyecto(usuario_id: int, proyecto_id: int) -> dict | None:
    with get_engine().connect() as con:
        row = con.execute(select(proyectos).where(
            (proyectos.c.id == proyecto_id) & (proyectos.c.usuario_id == usuario_id)
        )).mappings().first()
        return dict(row) if row else None


def actualizar_proyecto(usuario_id: int, proyecto_id: int, nombre: str, descripcion: str, ubicacion: str) -> bool:
    if not (2 <= len(nombre.strip()) <= 120):
        raise ValueError("El nombre debe tener entre 2 y 120 caracteres.")
    with get_engine().begin() as con:
        res = con.execute(update(proyectos).where(
            (proyectos.c.id == proyecto_id) & (proyectos.c.usuario_id == usuario_id)
        ).values(nombre=nombre.strip(), descripcion=descripcion.strip()[:500], ubicacion=ubicacion.strip()[:120]))
        return res.rowcount > 0


def eliminar_proyecto(usuario_id: int, proyecto_id: int) -> bool:
    """Elimina solo proyectos propios y sus análisis."""
    with get_engine().begin() as con:
        propio = con.execute(select(proyectos.c.id).where(
            (proyectos.c.id == proyecto_id) & (proyectos.c.usuario_id == usuario_id)
        )).first()
        if not propio:
            return False
        con.execute(delete(analisis).where(
            (analisis.c.proyecto_id == proyecto_id) & (analisis.c.usuario_id == usuario_id)
        ))
        return con.execute(delete(proyectos).where(
            (proyectos.c.id == proyecto_id) & (proyectos.c.usuario_id == usuario_id)
        )).rowcount > 0


def guardar_analisis(usuario_id: int, proyecto_id: int, *, codigo_muestra: str, fecha_muestreo: str,
                     origen: str, sitio: str, caudal_m3_dia: float, notas: str, resultados: list[dict]) -> int:
    if not codigo_muestra.strip() or not resultados:
        raise ValueError("El código de muestra y los resultados son obligatorios.")
    if caudal_m3_dia <= 0:
        raise ValueError("El caudal debe ser mayor que cero.")
    with get_engine().begin() as con:
        propio = con.execute(select(proyectos.c.id).where(
            (proyectos.c.id == proyecto_id) & (proyectos.c.usuario_id == usuario_id)
        )).first()
        if not propio:
            raise PermissionError("No tienes acceso a ese proyecto.")
        res = con.execute(insert(analisis).values(
            usuario_id=usuario_id, proyecto_id=proyecto_id,
            codigo_muestra=codigo_muestra.strip()[:100], fecha_muestreo=fecha_muestreo,
            origen=origen[:100], sitio=sitio.strip()[:160],
            caudal_m3_dia=str(float(caudal_m3_dia)), notas=notas.strip()[:5000],
            resultados_json=json.dumps(resultados, ensure_ascii=False, allow_nan=False),
            creado_en=ahora(),
        ))
        return res.inserted_primary_key[0]


def listar_analisis(usuario_id: int, proyecto_id: int | None = None, limite: int = 1000) -> list[dict]:
    consulta = select(analisis).where(analisis.c.usuario_id == usuario_id)
    if proyecto_id is not None:
        consulta = consulta.where(analisis.c.proyecto_id == proyecto_id)
    consulta = consulta.order_by(analisis.c.id.desc()).limit(limite)
    with get_engine().connect() as con:
        return [dict(r) for r in con.execute(consulta).mappings()]


def obtener_analisis(usuario_id: int, analisis_id: int) -> dict | None:
    with get_engine().connect() as con:
        row = con.execute(select(analisis).where(
            (analisis.c.id == analisis_id) & (analisis.c.usuario_id == usuario_id)
        )).mappings().first()
        return dict(row) if row else None


def eliminar_analisis(usuario_id: int, analisis_id: int) -> bool:
    with get_engine().begin() as con:
        return con.execute(delete(analisis).where(
            (analisis.c.id == analisis_id) & (analisis.c.usuario_id == usuario_id)
        )).rowcount > 0
