"""CRUD de destinos (RF-01 a RF-04)."""
import sqlite3

from .base_datos import GestorBaseDatos
from .modelos import Destino


class GestorDestinos:
    def __init__(self, bd: GestorBaseDatos):
        self._bd = bd

    def registrar(self, destino: Destino) -> int:
        destino.validar()
        try:
            destino.id_destino = self._bd.ejecutar(
                "INSERT INTO destinos (nombre, pais, descripcion, costo_base) VALUES (?, ?, ?, ?)",
                (destino.nombre, destino.pais, destino.descripcion, destino.costo_base),
            )
        except sqlite3.IntegrityError:
            raise ValueError("Ya existe un destino con ese nombre en ese país.") from None
        return destino.id_destino

    def listar(self) -> list:
        filas = self._bd.consultar(
            "SELECT id_destino, nombre, pais, descripcion, costo_base FROM destinos ORDER BY nombre")
        return [self._a_destino(f) for f in filas]

    def buscar_por_id(self, id_destino: int) -> Destino | None:
        filas = self._bd.consultar(
            "SELECT id_destino, nombre, pais, descripcion, costo_base "
            "FROM destinos WHERE id_destino = ?", (id_destino,))
        return self._a_destino(filas[0]) if filas else None

    def modificar(self, destino: Destino) -> None:
        destino.validar()
        try:
            filas = self._bd.ejecutar(
                "UPDATE destinos SET nombre = ?, pais = ?, descripcion = ?, costo_base = ? "
                "WHERE id_destino = ?",
                (destino.nombre, destino.pais, destino.descripcion, destino.costo_base,
                 destino.id_destino),
            )
        except sqlite3.IntegrityError:
            raise ValueError("Ya existe un destino con ese nombre en ese país.") from None
        if filas == 0:
            raise ValueError("El destino indicado no existe.")

    def eliminar(self, id_destino: int) -> None:
        """RF-04: no se elimina un destino que forme parte de algún paquete."""
        uso = self._bd.consultar(
            "SELECT COUNT(*) AS total FROM paquete_destino WHERE id_destino = ?", (id_destino,))
        if uso[0]["total"] > 0:
            raise ValueError("No se puede eliminar: el destino forma parte de uno o más paquetes.")
        if self._bd.ejecutar("DELETE FROM destinos WHERE id_destino = ?", (id_destino,)) == 0:
            raise ValueError("El destino indicado no existe.")

    @staticmethod
    def _a_destino(fila) -> Destino:
        return Destino(fila["nombre"], fila["pais"], fila["descripcion"], fila["costo_base"],
                       fila["id_destino"])
