"""Gestión de reservas (RF-13 a RF-16)."""
from .base_datos import GestorBaseDatos
from .gestor_paquetes import GestorPaquetes
from .modelos import Cliente, PaqueteTuristico, Reserva


class GestorReservas:
    def __init__(self, bd: GestorBaseDatos, gestor_paquetes: GestorPaquetes):
        self._bd = bd
        self._gestor_paquetes = gestor_paquetes

    def crear_reserva(self, cliente: Cliente, paquete: PaqueteTuristico, cantidad) -> Reserva:
        """RF-13: reglas en el modelo, persistencia atómica aquí.

        El UPDATE solo descuenta si todavía quedan cupos (condición en el WHERE).
        Así, aunque los datos en memoria estuvieran desactualizados, la base de
        datos nunca queda con sobreventa.
        """
        reserva = Reserva(cliente, paquete, cantidad)
        reserva.confirmar()
        with self._bd.transaccion() as cursor:
            cursor.execute(
                "UPDATE paquetes SET cupos_disponibles = cupos_disponibles - ? "
                "WHERE id_paquete = ? AND cupos_disponibles >= ?",
                (reserva.cantidad_personas, paquete.id_paquete, reserva.cantidad_personas),
            )
            if cursor.rowcount != 1:
                raise ValueError("El paquete ya no tiene cupos suficientes.")
            cursor.execute(
                "INSERT INTO reservas (id_usuario, id_paquete, cantidad_personas, monto_total, "
                "fecha_reserva, estado) VALUES (?, ?, ?, ?, ?, ?)",
                (cliente.id_usuario, paquete.id_paquete, reserva.cantidad_personas,
                 reserva.monto_total, reserva.fecha_reserva.isoformat(sep=" "), reserva.estado),
            )
            reserva.id_reserva = cursor.lastrowid
        return reserva

    def historial_cliente(self, id_cliente: int) -> list:
        """RF-14: solo las reservas del cliente autenticado (RNF-06)."""
        return self._bd.consultar(
            "SELECT r.id_reserva, p.nombre AS paquete, p.fecha_inicio, r.cantidad_personas, "
            "r.monto_total, r.fecha_reserva, r.estado "
            "FROM reservas r JOIN paquetes p ON p.id_paquete = r.id_paquete "
            "WHERE r.id_usuario = ? ORDER BY r.fecha_reserva DESC", (id_cliente,))

    def listar_todas(self) -> list:
        """RF-15: vista del administrador."""
        return self._bd.consultar(
            "SELECT r.id_reserva, u.nombre AS cliente, u.email, p.nombre AS paquete, "
            "r.cantidad_personas, r.monto_total, r.fecha_reserva, r.estado "
            "FROM reservas r JOIN usuarios u ON u.id_usuario = r.id_usuario "
            "JOIN paquetes p ON p.id_paquete = r.id_paquete ORDER BY r.fecha_reserva DESC")

    def cancelar(self, id_reserva: int, cliente: Cliente) -> Reserva:
        """RF-16: el filtro por id_usuario impide cancelar reservas ajenas."""
        filas = self._bd.consultar(
            "SELECT id_reserva, id_paquete, cantidad_personas, monto_total, fecha_reserva, estado "
            "FROM reservas WHERE id_reserva = ? AND id_usuario = ?",
            (id_reserva, cliente.id_usuario))
        if not filas:
            raise ValueError("La reserva no existe o no le pertenece.")
        fila = filas[0]
        paquete = self._gestor_paquetes.buscar_por_id(fila["id_paquete"])
        reserva = Reserva(cliente, paquete, fila["cantidad_personas"], fila["id_reserva"],
                          fila["monto_total"], fila["fecha_reserva"], fila["estado"])
        reserva.cancelar()
        with self._bd.transaccion() as cursor:
            cursor.execute(
                "UPDATE reservas SET estado = ? WHERE id_reserva = ? AND estado = ?",
                (Reserva.CANCELADA, reserva.id_reserva, Reserva.CONFIRMADA))
            if cursor.rowcount != 1:
                raise ValueError("La reserva ya fue cancelada.")
            cursor.execute(
                "UPDATE paquetes SET cupos_disponibles = cupos_disponibles + ? WHERE id_paquete = ?",
                (reserva.cantidad_personas, paquete.id_paquete))
        return reserva
