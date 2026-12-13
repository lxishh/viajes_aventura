"""Capa de modelo (dominio). Trazabilidad con el diagrama de clases UML.

- Usuario (abstracta) -> Administrador, Cliente     : herencia + polimorfismo
- Destino, PaqueteTuristico, Reserva                : encapsulamiento con @property
"""
from abc import ABC, abstractmethod
from datetime import date, datetime

from .validador import Validador

ROL_ADMIN = "ADMIN"
ROL_CLIENTE = "CLIENTE"


# --------------------------------------------------------------------------- #
# Usuarios
# --------------------------------------------------------------------------- #
class Usuario(ABC):
    """Usuario autenticado del sistema. No guarda la contraseña, solo su hash."""

    ROL = ""

    def __init__(self, id_usuario: int, nombre: str, email: str, password_hash: bytes = b""):
        self._id_usuario = id_usuario
        self._nombre = Validador.validar_texto(nombre, "nombre", 80)
        self._email = Validador.validar_email(email)
        self._password_hash = password_hash

    @property
    def id_usuario(self) -> int:
        return self._id_usuario

    @property
    def nombre(self) -> str:
        return self._nombre

    @property
    def email(self) -> str:
        return self._email

    @property
    def rol(self) -> str:
        return self.ROL

    def es_admin(self) -> bool:
        return self.rol == ROL_ADMIN

    @abstractmethod
    def obtener_menu(self) -> list:
        """Devuelve [(texto_opcion, clave_accion), ...]; cada rol lo redefine."""

    def __repr__(self) -> str:  # nunca expone el hash (RNF-07)
        return f"{self.__class__.__name__}(id={self._id_usuario}, email={self._email!r})"


class Administrador(Usuario):
    ROL = ROL_ADMIN

    def obtener_menu(self) -> list:
        return [
            ("Registrar destino", "registrar_destino"),
            ("Listar destinos", "listar_destinos"),
            ("Modificar destino", "modificar_destino"),
            ("Eliminar destino", "eliminar_destino"),
            ("Crear paquete turístico", "crear_paquete"),
            ("Listar todos los paquetes", "listar_paquetes"),
            ("Modificar paquete", "modificar_paquete"),
            ("Eliminar paquete", "eliminar_paquete"),
            ("Consultar paquetes disponibles", "paquetes_disponibles"),
            ("Listar todas las reservas", "listar_reservas"),
        ]


class Cliente(Usuario):
    ROL = ROL_CLIENTE

    def obtener_menu(self) -> list:
        return [
            ("Consultar paquetes disponibles", "paquetes_disponibles"),
            ("Reservar paquete", "reservar_paquete"),
            ("Consultar mi historial de reservas", "historial"),
            ("Cancelar una reserva", "cancelar_reserva"),
        ]


# --------------------------------------------------------------------------- #
# Destino
# --------------------------------------------------------------------------- #
class Destino:
    def __init__(self, nombre, pais, descripcion, costo_base, id_destino: int | None = None):
        self._id_destino = id_destino
        self.nombre = nombre
        self.pais = pais
        self.descripcion = descripcion
        self.costo_base = costo_base

    @property
    def id_destino(self):
        return self._id_destino

    @id_destino.setter
    def id_destino(self, valor: int):
        self._id_destino = valor

    @property
    def nombre(self) -> str:
        return self._nombre

    @nombre.setter
    def nombre(self, valor):
        self._nombre = Validador.validar_texto(valor, "nombre del destino", 80)

    @property
    def pais(self) -> str:
        return self._pais

    @pais.setter
    def pais(self, valor):
        self._pais = Validador.validar_texto(valor, "país", 60)

    @property
    def descripcion(self) -> str:
        return self._descripcion

    @descripcion.setter
    def descripcion(self, valor):
        self._descripcion = Validador.validar_texto(valor, "descripción", 250)

    @property
    def costo_base(self) -> float:
        return self._costo_base

    @costo_base.setter
    def costo_base(self, valor):
        self._costo_base = Validador.validar_decimal_positivo(valor, "costo base")

    def validar(self) -> None:
        """Revalida todos los atributos (se usa antes de persistir)."""
        self.nombre, self.pais = self._nombre, self._pais
        self.descripcion, self.costo_base = self._descripcion, self._costo_base

    def mostrar_detalle(self) -> str:
        return f"[{self._id_destino}] {self._nombre} ({self._pais}) - {formatear_monto(self._costo_base)}"


# --------------------------------------------------------------------------- #
# Paquete turístico
# --------------------------------------------------------------------------- #
class PaqueteTuristico:
    def __init__(self, nombre, fecha_inicio, fecha_fin, cupos_totales,
                 cupos_disponibles: int | None = None, destinos: list | None = None,
                 id_paquete: int | None = None):
        self._id_paquete = id_paquete
        self.nombre = nombre
        self._fecha_inicio = Validador.validar_fecha(fecha_inicio, "fecha de inicio")
        self._fecha_fin = Validador.validar_fecha(fecha_fin, "fecha de término")
        self._cupos_totales = Validador.validar_entero_positivo(cupos_totales, "cupos totales")
        self._cupos_disponibles = (self._cupos_totales if cupos_disponibles is None
                                   else int(cupos_disponibles))
        self._destinos: list[Destino] = []
        for destino in destinos or []:
            self.agregar_destino(destino)

    # --- propiedades -------------------------------------------------------- #
    @property
    def id_paquete(self):
        return self._id_paquete

    @id_paquete.setter
    def id_paquete(self, valor: int):
        self._id_paquete = valor

    @property
    def nombre(self) -> str:
        return self._nombre

    @nombre.setter
    def nombre(self, valor):
        self._nombre = Validador.validar_texto(valor, "nombre del paquete", 80)

    @property
    def fecha_inicio(self) -> date:
        return self._fecha_inicio

    @property
    def fecha_fin(self) -> date:
        return self._fecha_fin

    @property
    def cupos_totales(self) -> int:
        return self._cupos_totales

    @property
    def cupos_disponibles(self) -> int:
        return self._cupos_disponibles

    @property
    def cupos_reservados(self) -> int:
        return self._cupos_totales - self._cupos_disponibles

    @property
    def destinos(self) -> list:
        return list(self._destinos)  # copia: nadie modifica la lista desde fuera

    # --- reglas de negocio --------------------------------------------------- #
    def definir_fechas(self, fecha_inicio, fecha_fin) -> None:
        self._fecha_inicio = Validador.validar_fecha(fecha_inicio, "fecha de inicio")
        self._fecha_fin = Validador.validar_fecha(fecha_fin, "fecha de término")

    def cambiar_cupos_totales(self, nuevo_total) -> None:
        """Ajusta el total sin perder las reservas ya hechas."""
        nuevo_total = Validador.validar_entero_positivo(nuevo_total, "cupos totales")
        if nuevo_total < self.cupos_reservados:
            raise ValueError(f"Ya hay {self.cupos_reservados} cupos reservados; "
                             "el total no puede ser menor.")
        self._cupos_disponibles = nuevo_total - self.cupos_reservados
        self._cupos_totales = nuevo_total

    def agregar_destino(self, destino: Destino) -> None:
        if not isinstance(destino, Destino):
            raise ValueError("Solo se pueden agregar destinos válidos.")
        if any(d.id_destino == destino.id_destino for d in self._destinos):
            raise ValueError(f"El destino '{destino.nombre}' ya está en el paquete.")
        self._destinos.append(destino)

    def quitar_destino(self, id_destino: int) -> None:
        self._destinos = [d for d in self._destinos if d.id_destino != id_destino]

    def limpiar_destinos(self) -> None:
        self._destinos = []

    def calcular_costo(self) -> float:
        """RF-07: costo por persona = suma del costo base de sus destinos."""
        return round(sum(d.costo_base for d in self._destinos), 2)

    def esta_disponible(self, cantidad: int = 1) -> bool:
        """RF-08: hay cupos suficientes y el viaje todavía no comienza."""
        return self._cupos_disponibles >= cantidad and self._fecha_inicio > date.today()

    def descontar_cupos(self, cantidad: int) -> None:
        if cantidad > self._cupos_disponibles:
            raise ValueError("No hay cupos suficientes para esa cantidad de personas.")
        self._cupos_disponibles -= cantidad

    def devolver_cupos(self, cantidad: int) -> None:
        self._cupos_disponibles = min(self._cupos_totales, self._cupos_disponibles + cantidad)

    def validar(self, exigir_fecha_futura: bool = True) -> None:
        """RF-05 y RF-06: reglas que debe cumplir un paquete antes de guardarse."""
        if self._fecha_fin <= self._fecha_inicio:
            raise ValueError("La fecha de término debe ser posterior a la fecha de inicio.")
        if exigir_fecha_futura and self._fecha_inicio <= date.today():
            raise ValueError("La fecha de inicio debe ser posterior a hoy.")
        if not self._destinos:
            raise ValueError("El paquete debe incluir al menos un destino.")

    def mostrar_detalle(self) -> str:
        nombres = ", ".join(d.nombre for d in self._destinos) or "(sin destinos)"
        return (f"[{self._id_paquete}] {self._nombre} | {self._fecha_inicio} a {self._fecha_fin} | "
                f"Cupos: {self._cupos_disponibles}/{self._cupos_totales} | "
                f"Costo por persona: {formatear_monto(self.calcular_costo())}\n"
                f"      Destinos: {nombres}")


# --------------------------------------------------------------------------- #
# Reserva
# --------------------------------------------------------------------------- #
class Reserva:
    PENDIENTE = "PENDIENTE"
    CONFIRMADA = "CONFIRMADA"
    CANCELADA = "CANCELADA"

    def __init__(self, cliente: Cliente, paquete: PaqueteTuristico, cantidad_personas,
                 id_reserva: int | None = None, monto_total: float | None = None,
                 fecha_reserva: datetime | None = None, estado: str = PENDIENTE):
        if not isinstance(cliente, Cliente):
            raise ValueError("Solo un cliente puede realizar reservas.")
        self._cliente = cliente
        self._paquete = paquete
        self._cantidad_personas = Validador.validar_entero_positivo(
            cantidad_personas, "cantidad de personas", 50)
        self._id_reserva = id_reserva
        self._monto_total = monto_total
        self._fecha_reserva = fecha_reserva
        self._estado = estado

    @property
    def id_reserva(self):
        return self._id_reserva

    @id_reserva.setter
    def id_reserva(self, valor: int):
        self._id_reserva = valor

    @property
    def cliente(self) -> Cliente:
        return self._cliente

    @property
    def paquete(self) -> PaqueteTuristico:
        return self._paquete

    @property
    def cantidad_personas(self) -> int:
        return self._cantidad_personas

    @property
    def monto_total(self):
        return self._monto_total

    @property
    def fecha_reserva(self):
        return self._fecha_reserva

    @property
    def estado(self) -> str:
        return self._estado

    def calcular_monto(self) -> float:
        return round(self._paquete.calcular_costo() * self._cantidad_personas, 2)

    def confirmar(self) -> None:
        """RF-13: verifica disponibilidad, fija el monto y descuenta cupos."""
        if self._estado != self.PENDIENTE:
            raise ValueError("La reserva ya fue procesada.")
        if not self._paquete.esta_disponible(self._cantidad_personas):
            raise ValueError("El paquete no tiene disponibilidad para esa cantidad de personas.")
        self._monto_total = self.calcular_monto()  # el precio queda fijo en la reserva
        self._paquete.descontar_cupos(self._cantidad_personas)
        self._fecha_reserva = datetime.now().replace(microsecond=0)
        self._estado = self.CONFIRMADA

    def cancelar(self) -> None:
        """RF-16: solo reservas confirmadas de viajes que aún no comienzan."""
        if self._estado != self.CONFIRMADA:
            raise ValueError("Solo se pueden cancelar reservas confirmadas.")
        if self._paquete.fecha_inicio <= date.today():
            raise ValueError("No se puede cancelar un viaje que ya comenzó.")
        self._paquete.devolver_cupos(self._cantidad_personas)
        self._estado = self.CANCELADA


def formatear_monto(valor: float) -> str:
    """Formato de pesos chilenos: $1.234.567"""
    return "$" + f"{valor:,.0f}".replace(",", ".")
