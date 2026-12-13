"""Interfaz de consola: coordina menús, entradas y gestores (SistemaAgencia en el UML)."""
import getpass
import sqlite3

from .autenticacion import AccesoBloqueadoError, ServicioAutenticacion
from .base_datos import GestorBaseDatos
from .gestor_destinos import GestorDestinos
from .gestor_paquetes import GestorPaquetes
from .gestor_reservas import GestorReservas
from .modelos import Destino, PaqueteTuristico, Usuario, formatear_monto
from .validador import Validador

CANCELAR = "x"


class OperacionCancelada(Exception):
    """El usuario escribió 'x' para salir de la operación en curso."""


class SistemaAgencia:
    def __init__(self, ruta_bd: str = "viajes_aventura.db"):
        self._bd = GestorBaseDatos(ruta_bd)
        self._bd.crear_tablas()
        self._auth = ServicioAutenticacion(self._bd)
        self._destinos = GestorDestinos(self._bd)
        self._paquetes = GestorPaquetes(self._bd)
        self._reservas = GestorReservas(self._bd, self._paquetes)
        self._usuario_actual: Usuario | None = None
        # Cada clave de acción de obtener_menu() se resuelve aquí (polimorfismo por rol).
        self._acciones = {
            "registrar_destino": self._registrar_destino,
            "listar_destinos": self._listar_destinos,
            "modificar_destino": self._modificar_destino,
            "eliminar_destino": self._eliminar_destino,
            "crear_paquete": self._crear_paquete,
            "listar_paquetes": self._listar_paquetes,
            "modificar_paquete": self._modificar_paquete,
            "eliminar_paquete": self._eliminar_paquete,
            "paquetes_disponibles": self._paquetes_disponibles,
            "listar_reservas": self._listar_reservas,
            "reservar_paquete": self._reservar_paquete,
            "historial": self._historial,
            "cancelar_reserva": self._cancelar_reserva,
        }

    # ======================================================================= #
    # Flujo principal
    # ======================================================================= #
    def iniciar(self) -> None:
        print("\n=== VIAJES AVENTURA - Sistema de gestión ===")
        try:
            self._mostrar_menu_principal()
        finally:
            self._bd.cerrar()

    def _mostrar_menu_principal(self) -> None:
        while True:
            print("\n--- MENÚ PRINCIPAL ---\n1. Iniciar sesión\n2. Registrarse como cliente\n0. Salir")
            opcion = input("Opción: ").strip()
            if opcion == "1":
                if not self._iniciar_sesion():
                    return  # acceso bloqueado: termina la aplicación
                if self._usuario_actual:
                    self._ejecutar_menu_usuario()
            elif opcion == "2":
                self._proteger(self._registrarse)
            elif opcion == "0":
                print("Hasta pronto.")
                return
            else:
                print("Opción no válida.")

    def _ejecutar_menu_usuario(self) -> None:
        opciones = self._usuario_actual.obtener_menu()  # distinto según el rol
        while self._usuario_actual:
            print(f"\n--- MENÚ {self._usuario_actual.rol} | {self._usuario_actual.nombre} ---")
            for i, (texto, _) in enumerate(opciones, start=1):
                print(f"{i}. {texto}")
            print("0. Cerrar sesión")
            opcion = input("Opción: ").strip()
            if opcion == "0":
                self._cerrar_sesion()
            elif opcion.isdigit() and 1 <= int(opcion) <= len(opciones):
                clave = opciones[int(opcion) - 1][1]
                self._proteger(self._acciones[clave])
            else:
                print("Opción no válida.")

    def _cerrar_sesion(self) -> None:
        print(f"Sesión cerrada. Hasta pronto, {self._usuario_actual.nombre}.")
        self._usuario_actual = None

    def _proteger(self, accion) -> None:
        """Ejecuta una acción mostrando solo mensajes controlados (RNF-07)."""
        try:
            accion()
        except OperacionCancelada:
            print("Operación cancelada.")
        except ValueError as error:
            print(f"Error: {error}")
        except sqlite3.Error:
            print("Error: no fue posible completar la operación en la base de datos.")

    # ======================================================================= #
    # Autenticación
    # ======================================================================= #
    def _registrarse(self) -> None:
        print("\n--- REGISTRO DE CLIENTE --- (escriba 'x' para cancelar)")
        nombre = self._pedir("Nombre completo: ", lambda v: Validador.validar_texto(v, "nombre", 80))
        email = self._pedir("Correo electrónico: ", Validador.validar_email)
        while True:
            password = getpass.getpass("Contraseña (mín. 8, con letras y números): ")
            try:
                Validador.validar_password(password)
            except ValueError as error:
                print(f"Error: {error}")
                continue
            if password != getpass.getpass("Repita la contraseña: "):
                print("Error: las contraseñas no coinciden.")
                continue
            break
        cliente = self._auth.registrar_cliente(nombre, email, password)
        print(f"Registro exitoso. Bienvenido/a, {cliente.nombre}. Ya puede iniciar sesión.")

    def _iniciar_sesion(self) -> bool:
        """Devuelve False si se bloqueó el acceso por intentos fallidos."""
        print("\n--- INICIAR SESIÓN ---")
        email = input("Correo electrónico: ")
        password = getpass.getpass("Contraseña: ")
        try:
            usuario = self._auth.iniciar_sesion(email, password)
        except AccesoBloqueadoError:
            print("Credenciales inválidas. Se superó el máximo de intentos; el sistema se cerrará.")
            return False
        if usuario is None:
            print(f"Credenciales inválidas. Intentos restantes: {self._auth.intentos_restantes}")
        else:
            self._usuario_actual = usuario
            print(f"Bienvenido/a, {usuario.nombre}.")
        return True

    # ======================================================================= #
    # Destinos (Administrador)
    # ======================================================================= #
    def _registrar_destino(self) -> None:
        print("\n--- REGISTRAR DESTINO --- (escriba 'x' para cancelar)")
        destino = Destino(
            self._pedir("Nombre: ", lambda v: Validador.validar_texto(v, "nombre", 80)),
            self._pedir("País: ", lambda v: Validador.validar_texto(v, "país", 60)),
            self._pedir("Descripción: ", lambda v: Validador.validar_texto(v, "descripción", 250)),
            self._pedir("Costo base por persona (CLP): ",
                        lambda v: Validador.validar_decimal_positivo(v, "costo base")),
        )
        self._destinos.registrar(destino)
        print(f"Destino registrado con ID {destino.id_destino}.")

    def _listar_destinos(self) -> list:
        destinos = self._destinos.listar()
        print("\n--- DESTINOS ---")
        if not destinos:
            print("No hay destinos registrados.")
        for d in destinos:
            print(d.mostrar_detalle())
        return destinos

    def _modificar_destino(self) -> None:
        if not self._listar_destinos():
            return
        destino = self._seleccionar(self._destinos.buscar_por_id, "ID del destino a modificar: ")
        print("Deje en blanco para mantener el valor actual.")
        destino.nombre = self._pedir(f"Nombre [{destino.nombre}]: ",
                                     lambda v: Validador.validar_texto(v, "nombre", 80), destino.nombre)
        destino.pais = self._pedir(f"País [{destino.pais}]: ",
                                   lambda v: Validador.validar_texto(v, "país", 60), destino.pais)
        destino.descripcion = self._pedir(
            "Descripción [actual]: ", lambda v: Validador.validar_texto(v, "descripción", 250),
            destino.descripcion)
        destino.costo_base = self._pedir(
            f"Costo base [{formatear_monto(destino.costo_base)}]: ",
            lambda v: Validador.validar_decimal_positivo(v, "costo base"), destino.costo_base)
        self._destinos.modificar(destino)
        print("Destino actualizado.")

    def _eliminar_destino(self) -> None:
        if not self._listar_destinos():
            return
        destino = self._seleccionar(self._destinos.buscar_por_id, "ID del destino a eliminar: ")
        if self._confirmar(f"¿Eliminar '{destino.nombre}'? Esta acción no se puede deshacer"):
            self._destinos.eliminar(destino.id_destino)
            print("Destino eliminado.")

    # ======================================================================= #
    # Paquetes (Administrador)
    # ======================================================================= #
    def _crear_paquete(self) -> None:
        print("\n--- CREAR PAQUETE TURÍSTICO --- (escriba 'x' para cancelar)")
        if not self._destinos.listar():
            print("Primero debe registrar al menos un destino.")
            return
        nombre = self._pedir("Nombre del paquete: ",
                             lambda v: Validador.validar_texto(v, "nombre", 80))
        inicio = self._pedir("Fecha de inicio (AAAA-MM-DD): ",
                             lambda v: Validador.validar_fecha(v, "fecha de inicio"))
        fin = self._pedir("Fecha de término (AAAA-MM-DD): ",
                          lambda v: Validador.validar_fecha(v, "fecha de término"))
        cupos = self._pedir("Cupos totales: ",
                            lambda v: Validador.validar_entero_positivo(v, "cupos totales"))
        paquete = PaqueteTuristico(nombre, inicio, fin, cupos)
        self._elegir_destinos(paquete)
        paquete.validar()
        print("\nResumen:\n" + paquete.mostrar_detalle())
        if self._confirmar("¿Guardar el paquete?"):
            self._paquetes.crear(paquete)
            print(f"Paquete creado con ID {paquete.id_paquete}.")

    def _elegir_destinos(self, paquete: PaqueteTuristico) -> None:
        while True:
            self._listar_destinos()
            destino = self._seleccionar(self._destinos.buscar_por_id, "ID del destino a agregar: ")
            try:
                paquete.agregar_destino(destino)
                print(f"Agregado. Costo actual por persona: {formatear_monto(paquete.calcular_costo())}")
            except ValueError as error:
                print(f"Error: {error}")
            if paquete.destinos and not self._confirmar("¿Agregar otro destino?"):
                return

    def _listar_paquetes(self) -> list:
        paquetes = self._paquetes.listar_todos()
        print("\n--- TODOS LOS PAQUETES ---")
        if not paquetes:
            print("No hay paquetes registrados.")
        for p in paquetes:
            print(p.mostrar_detalle())
        return paquetes

    def _modificar_paquete(self) -> None:
        if not self._listar_paquetes():
            return
        paquete = self._seleccionar(self._paquetes.buscar_por_id, "ID del paquete a modificar: ")
        print("Deje en blanco para mantener el valor actual.")
        paquete.nombre = self._pedir(f"Nombre [{paquete.nombre}]: ",
                                     lambda v: Validador.validar_texto(v, "nombre", 80), paquete.nombre)
        inicio = self._pedir(f"Fecha de inicio [{paquete.fecha_inicio}]: ",
                             lambda v: Validador.validar_fecha(v, "fecha de inicio"),
                             paquete.fecha_inicio)
        fin = self._pedir(f"Fecha de término [{paquete.fecha_fin}]: ",
                          lambda v: Validador.validar_fecha(v, "fecha de término"), paquete.fecha_fin)
        paquete.definir_fechas(inicio, fin)
        total = self._pedir(f"Cupos totales [{paquete.cupos_totales}]: ",
                            lambda v: Validador.validar_entero_positivo(v, "cupos totales"),
                            paquete.cupos_totales)
        paquete.cambiar_cupos_totales(total)
        if self._confirmar("¿Redefinir los destinos del paquete?"):
            paquete.limpiar_destinos()
            self._elegir_destinos(paquete)
        paquete.validar()
        self._paquetes.modificar(paquete)
        print("Paquete actualizado:\n" + paquete.mostrar_detalle())

    def _eliminar_paquete(self) -> None:
        if not self._listar_paquetes():
            return
        paquete = self._seleccionar(self._paquetes.buscar_por_id, "ID del paquete a eliminar: ")
        if self._confirmar(f"¿Eliminar '{paquete.nombre}'? Esta acción no se puede deshacer"):
            self._paquetes.eliminar(paquete.id_paquete)
            print("Paquete eliminado.")

    def _paquetes_disponibles(self) -> list:
        paquetes = self._paquetes.listar_disponibles()
        print("\n--- PAQUETES DISPONIBLES ---")
        if not paquetes:
            print("No hay paquetes disponibles por ahora.")
        for p in paquetes:
            print(p.mostrar_detalle())
        return paquetes

    # ======================================================================= #
    # Reservas
    # ======================================================================= #
    def _listar_reservas(self) -> None:
        reservas = self._reservas.listar_todas()
        print("\n--- TODAS LAS RESERVAS ---")
        if not reservas:
            print("No hay reservas registradas.")
        for r in reservas:
            print(f"[{r['id_reserva']}] {r['fecha_reserva']} | {r['cliente']} ({r['email']}) | "
                  f"{r['paquete']} | {r['cantidad_personas']} pers. | "
                  f"{formatear_monto(r['monto_total'])} | {r['estado']}")

    def _reservar_paquete(self) -> None:
        if not self._paquetes_disponibles():
            return
        paquete = self._seleccionar(self._paquetes.buscar_por_id, "ID del paquete a reservar: ")
        cantidad = self._pedir("Cantidad de personas: ",
                               lambda v: Validador.validar_entero_positivo(v, "cantidad de personas", 50))
        if not paquete.esta_disponible(cantidad):
            print(f"Sin disponibilidad: quedan {paquete.cupos_disponibles} cupos.")
            return
        total = paquete.calcular_costo() * cantidad
        print(f"\n{paquete.nombre} | {cantidad} persona(s) | Total: {formatear_monto(total)}")
        if not self._confirmar("¿Confirmar la reserva?"):
            print("Reserva no realizada.")
            return
        reserva = self._reservas.crear_reserva(self._usuario_actual, paquete, cantidad)
        print(f"\nRESERVA CONFIRMADA N° {reserva.id_reserva}\n"
              f"Paquete: {paquete.nombre} ({paquete.fecha_inicio} a {paquete.fecha_fin})\n"
              f"Personas: {reserva.cantidad_personas} | Total: {formatear_monto(reserva.monto_total)}\n"
              f"Fecha: {reserva.fecha_reserva}")

    def _historial(self) -> list:
        reservas = self._reservas.historial_cliente(self._usuario_actual.id_usuario)
        print("\n--- MI HISTORIAL DE RESERVAS ---")
        if not reservas:
            print("Aún no tiene reservas.")
        for r in reservas:
            print(f"[{r['id_reserva']}] {r['fecha_reserva']} | {r['paquete']} (sale {r['fecha_inicio']}) | "
                  f"{r['cantidad_personas']} pers. | {formatear_monto(r['monto_total'])} | {r['estado']}")
        return reservas

    def _cancelar_reserva(self) -> None:
        if not self._historial():
            return
        id_reserva = self._pedir("ID de la reserva a cancelar: ",
                                 lambda v: Validador.validar_entero_positivo(v, "ID", 10**9))
        if self._confirmar("¿Confirma la cancelación?"):
            self._reservas.cancelar(id_reserva, self._usuario_actual)
            print("Reserva cancelada y cupos liberados.")

    # ======================================================================= #
    # Utilidades de entrada
    # ======================================================================= #
    @staticmethod
    def _pedir(mensaje: str, validar, valor_actual=None):
        """Pide un dato hasta que sea válido. 'x' cancela; vacío conserva valor_actual."""
        while True:
            texto = input(mensaje).strip()
            if texto.lower() == CANCELAR:
                raise OperacionCancelada()
            if texto == "" and valor_actual is not None:
                return valor_actual
            try:
                return validar(texto)
            except ValueError as error:
                print(f"Error: {error}")

    def _seleccionar(self, buscar, mensaje: str):
        while True:
            id_ = self._pedir(mensaje, lambda v: Validador.validar_entero_positivo(v, "ID", 10**9))
            objeto = buscar(id_)
            if objeto is not None:
                return objeto
            print("Error: no existe un registro con ese ID.")

    @staticmethod
    def _confirmar(pregunta: str) -> bool:
        while True:
            respuesta = input(f"{pregunta} (s/n): ").strip().lower()
            if respuesta in ("s", "si", "sí"):
                return True
            if respuesta in ("n", "no"):
                return False
            print("Responda 's' o 'n'.")
