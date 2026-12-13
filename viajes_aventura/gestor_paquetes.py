"""Gestión de paquetes turísticos (RF-05 a RF-09)."""
from datetime import date

from .base_datos import GestorBaseDatos
from .modelos import Destino, PaqueteTuristico

SQL_PAQUETE = ("SELECT id_paquete, nombre, fecha_inicio, fecha_fin, cupos_totales, "
               "cupos_disponibles FROM paquetes")


class GestorPaquetes:
    def __init__(self, bd: GestorBaseDatos):
        self._bd = bd

    def crear(self, paquete: PaqueteTuristico) -> int:
        """RF-05/RF-06: paquete + sus destinos en una sola transacción."""
        paquete.validar()
        with self._bd.transaccion() as cursor:
            cursor.execute(
                "INSERT INTO paquetes (nombre, fecha_inicio, fecha_fin, cupos_totales, "
                "cupos_disponibles) VALUES (?, ?, ?, ?, ?)",
                (paquete.nombre, paquete.fecha_inicio.isoformat(), paquete.fecha_fin.isoformat(),
                 paquete.cupos_totales, paquete.cupos_disponibles),
            )
            paquete.id_paquete = cursor.lastrowid
            self._guardar_destinos(cursor, paquete)
        return paquete.id_paquete

    def listar_todos(self) -> list:
        filas = self._bd.consultar(SQL_PAQUETE + " ORDER BY fecha_inicio")
        return [self._a_paquete(f) for f in filas]

    def listar_disponibles(self) -> list:
        """RF-08: con cupos y con fecha de inicio posterior a hoy."""
        filas = self._bd.consultar(
            SQL_PAQUETE + " WHERE cupos_disponibles > 0 AND fecha_inicio > ? ORDER BY fecha_inicio",
            (date.today().isoformat(),),
        )
        return [self._a_paquete(f) for f in filas]

    def buscar_por_id(self, id_paquete: int) -> PaqueteTuristico | None:
        filas = self._bd.consultar(SQL_PAQUETE + " WHERE id_paquete = ?", (id_paquete,))
        return self._a_paquete(filas[0]) if filas else None

    def modificar(self, paquete: PaqueteTuristico) -> None:
        """RF-09: actualiza datos y redefine la lista de destinos."""
        paquete.validar()
        with self._bd.transaccion() as cursor:
            cursor.execute(
                "UPDATE paquetes SET nombre = ?, fecha_inicio = ?, fecha_fin = ?, "
                "cupos_totales = ?, cupos_disponibles = ? WHERE id_paquete = ?",
                (paquete.nombre, paquete.fecha_inicio.isoformat(), paquete.fecha_fin.isoformat(),
                 paquete.cupos_totales, paquete.cupos_disponibles, paquete.id_paquete),
            )
            if cursor.rowcount == 0:
                raise ValueError("El paquete indicado no existe.")
            cursor.execute("DELETE FROM paquete_destino WHERE id_paquete = ?", (paquete.id_paquete,))
            self._guardar_destinos(cursor, paquete)

    def eliminar(self, id_paquete: int) -> None:
        """RF-09: solo paquetes sin reservas (se preserva el historial de clientes)."""
        reservas = self._bd.consultar(
            "SELECT COUNT(*) AS total FROM reservas WHERE id_paquete = ?", (id_paquete,))
        if reservas[0]["total"] > 0:
            raise ValueError("No se puede eliminar: el paquete tiene reservas registradas.")
        if self._bd.ejecutar("DELETE FROM paquetes WHERE id_paquete = ?", (id_paquete,)) == 0:
            raise ValueError("El paquete indicado no existe.")

    # --- apoyo ---------------------------------------------------------------- #
    @staticmethod
    def _guardar_destinos(cursor, paquete: PaqueteTuristico) -> None:
        cursor.executemany(
            "INSERT INTO paquete_destino (id_paquete, id_destino) VALUES (?, ?)",
            [(paquete.id_paquete, d.id_destino) for d in paquete.destinos],
        )

    def _cargar_destinos(self, id_paquete: int) -> list:
        filas = self._bd.consultar(
            "SELECT d.id_destino, d.nombre, d.pais, d.descripcion, d.costo_base "
            "FROM destinos d JOIN paquete_destino pd ON pd.id_destino = d.id_destino "
            "WHERE pd.id_paquete = ? ORDER BY d.nombre", (id_paquete,))
        return [Destino(f["nombre"], f["pais"], f["descripcion"], f["costo_base"], f["id_destino"])
                for f in filas]

    def _a_paquete(self, fila) -> PaqueteTuristico:
        return PaqueteTuristico(
            fila["nombre"], fila["fecha_inicio"], fila["fecha_fin"], fila["cupos_totales"],
            fila["cupos_disponibles"], self._cargar_destinos(fila["id_paquete"]),
            fila["id_paquete"],
        )
