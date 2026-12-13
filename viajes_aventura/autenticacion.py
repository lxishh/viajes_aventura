"""Autenticación segura con bcrypt (RNF-01, RNF-02)."""
import sqlite3

import bcrypt

from .base_datos import GestorBaseDatos
from .modelos import ROL_ADMIN, ROL_CLIENTE, Administrador, Cliente, Usuario
from .validador import Validador


class AccesoBloqueadoError(Exception):
    """Se superó el máximo de intentos fallidos de inicio de sesión."""


class ServicioAutenticacion:
    MAX_INTENTOS = 3

    def __init__(self, bd: GestorBaseDatos, costo_bcrypt: int = 12):
        self._bd = bd
        self._costo_bcrypt = costo_bcrypt
        self._intentos_fallidos = 0
        self._hash_ficticio: bytes | None = None

    @property
    def intentos_restantes(self) -> int:
        return max(0, self.MAX_INTENTOS - self._intentos_fallidos)

    # --- registro ------------------------------------------------------------ #
    def registrar_cliente(self, nombre: str, email: str, password: str) -> Cliente:
        """RF-10: el rol CLIENTE es fijo; nadie se registra solo como administrador."""
        return self._crear_usuario(nombre, email, password, ROL_CLIENTE)

    def crear_administrador(self, nombre: str, email: str, password: str) -> Administrador:
        """Solo lo usa el script de inicialización (SUP-02)."""
        return self._crear_usuario(nombre, email, password, ROL_ADMIN)

    def _crear_usuario(self, nombre, email, password, rol) -> Usuario:
        nombre = Validador.validar_texto(nombre, "nombre", 80)
        email = Validador.validar_email(email)
        password = Validador.validar_password(password)
        password_hash = self._generar_hash(password)
        try:
            id_usuario = self._bd.ejecutar(
                "INSERT INTO usuarios (nombre, email, password_hash, rol) VALUES (?, ?, ?, ?)",
                (nombre, email, password_hash, rol),
            )
        except sqlite3.IntegrityError:
            raise ValueError("El correo electrónico ya está registrado.") from None
        clase = Administrador if rol == ROL_ADMIN else Cliente
        return clase(id_usuario, nombre, email, password_hash)

    # --- inicio de sesión ---------------------------------------------------- #
    def iniciar_sesion(self, email: str, password: str) -> Usuario | None:
        """RF-11 / RNF-02. Devuelve el usuario o None si las credenciales no son válidas.

        - El mensaje de error es el mismo si falla el correo o la contraseña.
        - Si el correo no existe igual se ejecuta bcrypt contra un hash ficticio,
          para que el tiempo de respuesta no revele qué correos están registrados.
        - Tras MAX_INTENTOS fallos seguidos se lanza AccesoBloqueadoError.
        """
        if self._intentos_fallidos >= self.MAX_INTENTOS:
            raise AccesoBloqueadoError("Se superó el máximo de intentos de inicio de sesión.")

        try:
            email = Validador.validar_email(email)
            filas = self._bd.consultar(
                "SELECT id_usuario, nombre, email, password_hash, rol "
                "FROM usuarios WHERE email = ?",
                (email,),
            )
        except ValueError:
            filas = []
        fila = filas[0] if filas else None

        hash_guardado = fila["password_hash"] if fila else self._obtener_hash_ficticio()
        valido = self._verificar_hash(password, hash_guardado) and fila is not None

        if not valido:
            self._intentos_fallidos += 1
            if self._intentos_fallidos >= self.MAX_INTENTOS:
                raise AccesoBloqueadoError("Se superó el máximo de intentos de inicio de sesión.")
            return None

        self._intentos_fallidos = 0
        clase = Administrador if fila["rol"] == ROL_ADMIN else Cliente
        return clase(fila["id_usuario"], fila["nombre"], fila["email"], fila["password_hash"])

    # --- bcrypt -------------------------------------------------------------- #
    def _generar_hash(self, password: str) -> bytes:
        return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=self._costo_bcrypt))

    @staticmethod
    def _verificar_hash(password: str, password_hash: bytes) -> bool:
        if not isinstance(password, str) or not password:
            return False
        try:
            return bcrypt.checkpw(password.encode("utf-8"), password_hash)
        except ValueError:  # contraseña de más de 72 bytes o hash corrupto
            return False

    def _obtener_hash_ficticio(self) -> bytes:
        if self._hash_ficticio is None:
            self._hash_ficticio = self._generar_hash("hash-ficticio-sin-uso-1")
        return self._hash_ficticio
