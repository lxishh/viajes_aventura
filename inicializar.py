"""Script de inicialización (SUP-02): crea la base de datos, la cuenta de
administrador y, opcionalmente, datos de demostración.

Uso: python inicializar.py
"""
import getpass
from datetime import date, timedelta

from viajes_aventura.autenticacion import ServicioAutenticacion
from viajes_aventura.base_datos import GestorBaseDatos
from viajes_aventura.gestor_destinos import GestorDestinos
from viajes_aventura.gestor_paquetes import GestorPaquetes
from viajes_aventura.modelos import Destino, PaqueteTuristico

DESTINOS_DEMO = [
    ("San Pedro de Atacama", "Chile", "Valle de la Luna, géiseres del Tatio y lagunas altiplánicas", 180000),
    ("Bahía Inglesa", "Chile", "Playas de arena blanca y aguas turquesa en la Región de Atacama", 95000),
    ("Torres del Paine", "Chile", "Trekking en el parque nacional más visitado de la Patagonia", 320000),
    ("Cusco", "Perú", "Centro histórico inca y acceso a Machu Picchu", 410000),
    ("Mendoza", "Argentina", "Ruta del vino y vistas a la cordillera de los Andes", 230000),
]


def main() -> None:
    bd = GestorBaseDatos("viajes_aventura.db")
    bd.crear_tablas()
    auth = ServicioAutenticacion(bd)

    if bd.consultar("SELECT COUNT(*) AS n FROM usuarios WHERE rol = ?", ("ADMIN",))[0]["n"] == 0:
        print("=== Creación de la cuenta de administrador ===")
        while True:
            try:
                nombre = input("Nombre: ")
                email = input("Correo: ")
                password = getpass.getpass("Contraseña (mín. 8, con letras y números): ")
                if password != getpass.getpass("Repita la contraseña: "):
                    print("Las contraseñas no coinciden.\n")
                    continue
                admin = auth.crear_administrador(nombre, email, password)
                print(f"Administrador creado: {admin.email}\n")
                break
            except ValueError as error:
                print(f"Error: {error}\n")
    else:
        print("Ya existe una cuenta de administrador.")

    if (bd.consultar("SELECT COUNT(*) AS n FROM destinos")[0]["n"] == 0
            and input("¿Cargar datos de demostración? (s/n): ").strip().lower() == "s"):
        gestor_destinos = GestorDestinos(bd)
        destinos = []
        for nombre, pais, descripcion, costo in DESTINOS_DEMO:
            destino = Destino(nombre, pais, descripcion, costo)
            gestor_destinos.registrar(destino)
            destinos.append(destino)
        inicio = date.today() + timedelta(days=30)
        gestor_paquetes = GestorPaquetes(bd)
        gestor_paquetes.crear(PaqueteTuristico("Norte Mágico", inicio, inicio + timedelta(days=6), 20,
                                               destinos=[destinos[0], destinos[1]]))
        gestor_paquetes.crear(PaqueteTuristico("Andes Express", inicio + timedelta(days=15),
                                               inicio + timedelta(days=22), 12,
                                               destinos=[destinos[3], destinos[4]]))
        print("Datos de demostración cargados: 5 destinos y 2 paquetes.")
    bd.cerrar()


if __name__ == "__main__":
    main()
