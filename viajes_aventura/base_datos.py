"""Capa de acceso a datos (RNF-04 y RNF-05).

Toda sentencia SQL pasa por esta clase y SIEMPRE con parámetros '?'.
Nunca se concatenan datos del usuario dentro del texto SQL.
"""
import sqlite3
from contextlib import contextmanager

ESQUEMA = """
CREATE TABLE IF NOT EXISTS usuarios (
    id_usuario     INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre         TEXT    NOT NULL,
    email          TEXT    NOT NULL UNIQUE,
    password_hash  BLOB    NOT NULL,
    rol            TEXT    NOT NULL CHECK (rol IN ('ADMIN', 'CLIENTE')),
    fecha_registro TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS destinos (
    id_destino  INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre      TEXT    NOT NULL,
    pais        TEXT    NOT NULL,
    descripcion TEXT    NOT NULL,
    costo_base  REAL    NOT NULL CHECK (costo_base > 0),
    UNIQUE (nombre, pais)
);

CREATE TABLE IF NOT EXISTS paquetes (
    id_paquete        INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre            TEXT    NOT NULL,
    fecha_inicio      TEXT    NOT NULL,
    fecha_fin         TEXT    NOT NULL,
    cupos_totales     INTEGER NOT NULL CHECK (cupos_totales > 0),
    cupos_disponibles INTEGER NOT NULL CHECK (cupos_disponibles >= 0
                                              AND cupos_disponibles <= cupos_totales),
    CHECK (fecha_fin > fecha_inicio)
);

CREATE TABLE IF NOT EXISTS paquete_destino (
    id_paquete INTEGER NOT NULL REFERENCES paquetes (id_paquete) ON DELETE CASCADE,
    id_destino INTEGER NOT NULL REFERENCES destinos (id_destino) ON DELETE RESTRICT,
    PRIMARY KEY (id_paquete, id_destino)
);

CREATE TABLE IF NOT EXISTS reservas (
    id_reserva        INTEGER PRIMARY KEY AUTOINCREMENT,
    id_usuario        INTEGER NOT NULL REFERENCES usuarios (id_usuario) ON DELETE RESTRICT,
    id_paquete        INTEGER NOT NULL REFERENCES paquetes (id_paquete) ON DELETE RESTRICT,
    cantidad_personas INTEGER NOT NULL CHECK (cantidad_personas > 0),
    monto_total       REAL    NOT NULL CHECK (monto_total > 0),
    fecha_reserva     TEXT    NOT NULL,
    estado            TEXT    NOT NULL CHECK (estado IN ('CONFIRMADA', 'CANCELADA'))
);
"""


class GestorBaseDatos:
    def __init__(self, ruta_bd: str = "viajes_aventura.db"):
        self._ruta_bd = ruta_bd
        self._conexion: sqlite3.Connection | None = None

    def conectar(self) -> sqlite3.Connection:
        if self._conexion is None:
            self._conexion = sqlite3.connect(self._ruta_bd)
            self._conexion.row_factory = sqlite3.Row  # acceso por nombre de columna
            self._conexion.execute("PRAGMA foreign_keys = ON")  # integridad referencial
        return self._conexion

    def crear_tablas(self) -> None:
        conexion = self.conectar()
        conexion.executescript(ESQUEMA)  # texto fijo del programa, sin datos de usuario
        conexion.commit()

    def ejecutar(self, sql: str, parametros: tuple = ()) -> int:
        """INSERT/UPDATE/DELETE. Devuelve el id insertado o las filas afectadas."""
        conexion = self.conectar()
        with conexion:  # commit si todo sale bien, rollback si hay excepción
            cursor = conexion.execute(sql, parametros)
        if sql.lstrip().upper().startswith("INSERT"):
            return cursor.lastrowid
        return cursor.rowcount

    def consultar(self, sql: str, parametros: tuple = ()) -> list:
        return self.conectar().execute(sql, parametros).fetchall()

    @contextmanager
    def transaccion(self):
        """Varias sentencias como una sola unidad: o se guardan todas o ninguna."""
        conexion = self.conectar()
        cursor = conexion.cursor()
        try:
            yield cursor
            conexion.commit()
        except Exception:
            conexion.rollback()
            raise
        finally:
            cursor.close()

    def cerrar(self) -> None:
        if self._conexion is not None:
            self._conexion.close()
            self._conexion = None
