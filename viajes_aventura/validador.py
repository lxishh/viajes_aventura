"""Validación centralizada de entradas (RNF-03).

Cada método recibe el valor tal como llega (texto de consola o dato tipado),
lo normaliza y lo devuelve. Si el valor no es válido lanza ValueError con
un mensaje pensado para el usuario final.
"""
import re
from datetime import date

PATRON_EMAIL = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}$")
PATRON_FECHA = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class Validador:
    """Clase utilitaria: solo métodos estáticos, no se instancia."""

    @staticmethod
    def validar_texto(valor, campo: str, max_len: int = 100) -> str:
        texto = str(valor).strip() if valor is not None else ""
        if not texto:
            raise ValueError(f"El campo '{campo}' es obligatorio.")
        if len(texto) > max_len:
            raise ValueError(f"El campo '{campo}' admite como máximo {max_len} caracteres.")
        if not texto.isprintable():
            raise ValueError(f"El campo '{campo}' contiene caracteres no permitidos.")
        return texto

    @staticmethod
    def validar_email(email) -> str:
        texto = Validador.validar_texto(email, "correo electrónico", 120).lower()
        if not PATRON_EMAIL.match(texto):
            raise ValueError("El correo electrónico no tiene un formato válido.")
        return texto

    @staticmethod
    def validar_password(password) -> str:
        """Política RNF-02: 8 a 64 caracteres, al menos una letra y un número.

        bcrypt solo procesa los primeros 72 bytes; con el límite de 64
        caracteres y el control de bytes se evita que una contraseña larga
        quede truncada sin aviso.
        """
        if not isinstance(password, str):
            raise ValueError("La contraseña no es válida.")
        if len(password) < 8 or len(password) > 64:
            raise ValueError("La contraseña debe tener entre 8 y 64 caracteres.")
        if len(password.encode("utf-8")) > 72:
            raise ValueError("La contraseña es demasiado larga.")
        if not re.search(r"[A-Za-zÁÉÍÓÚáéíóúÑñ]", password) or not re.search(r"\d", password):
            raise ValueError("La contraseña debe incluir al menos una letra y un número.")
        return password

    @staticmethod
    def validar_entero_positivo(valor, campo: str = "valor", maximo: int = 10_000) -> int:
        try:
            numero = int(str(valor).strip())
        except (TypeError, ValueError):
            raise ValueError(f"El campo '{campo}' debe ser un número entero.") from None
        if numero <= 0 or numero > maximo:
            raise ValueError(f"El campo '{campo}' debe estar entre 1 y {maximo}.")
        return numero

    @staticmethod
    def validar_decimal_positivo(valor, campo: str = "monto", maximo: float = 100_000_000) -> float:
        try:
            numero = float(str(valor).strip().replace(",", "."))
        except (TypeError, ValueError):
            raise ValueError(f"El campo '{campo}' debe ser numérico.") from None
        if not (0 < numero <= maximo):
            raise ValueError(f"El campo '{campo}' debe ser mayor que 0 y menor o igual a {maximo:,.0f}.")
        return round(numero, 2)

    @staticmethod
    def validar_fecha(valor, campo: str = "fecha") -> date:
        if isinstance(valor, date):
            return valor
        texto = str(valor).strip() if valor is not None else ""
        if not PATRON_FECHA.match(texto):
            raise ValueError(f"El campo '{campo}' debe tener formato AAAA-MM-DD.")
        try:
            return date.fromisoformat(texto)
        except ValueError:
            raise ValueError(f"El campo '{campo}' no es una fecha real.") from None
