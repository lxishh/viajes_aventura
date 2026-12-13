"""Pruebas automatizadas funcionales y de seguridad (PB-16).

Uso: python -m unittest pruebas -v
Cada prueba usa una base de datos en memoria, independiente de la real.
"""
import unittest
from datetime import date, timedelta

from viajes_aventura.autenticacion import AccesoBloqueadoError, ServicioAutenticacion
from viajes_aventura.base_datos import GestorBaseDatos
from viajes_aventura.gestor_destinos import GestorDestinos
from viajes_aventura.gestor_paquetes import GestorPaquetes
from viajes_aventura.gestor_reservas import GestorReservas
from viajes_aventura.modelos import Administrador, Cliente, Destino, PaqueteTuristico, Reserva
from viajes_aventura.validador import Validador

CLAVE = "Segura123"


class BasePrueba(unittest.TestCase):
    def setUp(self):
        self.bd = GestorBaseDatos(":memory:")
        self.bd.crear_tablas()
        self.auth = ServicioAutenticacion(self.bd, costo_bcrypt=4)  # costo bajo solo para rapidez
        self.destinos = GestorDestinos(self.bd)
        self.paquetes = GestorPaquetes(self.bd)
        self.reservas = GestorReservas(self.bd, self.paquetes)

    def tearDown(self):
        self.bd.cerrar()

    def crear_paquete(self, cupos=10):
        d1 = Destino("Bahía Inglesa", "Chile", "Playa", 100000)
        d2 = Destino("Cusco", "Perú", "Ciudad inca", 250000)
        self.destinos.registrar(d1)
        self.destinos.registrar(d2)
        inicio = date.today() + timedelta(days=20)
        paquete = PaqueteTuristico("Combo", inicio, inicio + timedelta(days=5), cupos,
                                   destinos=[d1, d2])
        self.paquetes.crear(paquete)
        return paquete


class PruebasSeguridad(BasePrueba):
    def test_password_se_guarda_como_hash_bcrypt(self):
        self.auth.registrar_cliente("Ana", "ana@mail.cl", CLAVE)
        guardado = self.bd.consultar("SELECT password_hash FROM usuarios")[0]["password_hash"]
        self.assertNotIn(CLAVE.encode(), guardado)
        self.assertTrue(guardado.startswith(b"$2b$"))

    def test_login_correcto_devuelve_cliente(self):
        self.auth.registrar_cliente("Ana", "ana@mail.cl", CLAVE)
        usuario = self.auth.iniciar_sesion("ANA@mail.cl", CLAVE)
        self.assertIsInstance(usuario, Cliente)

    def test_login_incorrecto_y_bloqueo_tras_tres_intentos(self):
        self.auth.registrar_cliente("Ana", "ana@mail.cl", CLAVE)
        self.assertIsNone(self.auth.iniciar_sesion("ana@mail.cl", "Mala1234"))
        self.assertIsNone(self.auth.iniciar_sesion("noexiste@mail.cl", CLAVE))
        with self.assertRaises(AccesoBloqueadoError):
            self.auth.iniciar_sesion("ana@mail.cl", "Mala1234")

    def test_inyeccion_sql_en_login_no_autentica(self):
        self.auth.registrar_cliente("Ana", "ana@mail.cl", CLAVE)
        self.assertIsNone(self.auth.iniciar_sesion("' OR '1'='1", "' OR '1'='1"))

    def test_inyeccion_sql_en_destino_se_guarda_como_texto(self):
        malicioso = "Roma'); DROP TABLE destinos;--"
        self.destinos.registrar(Destino(malicioso, "Italia", "Prueba", 1000))
        self.assertEqual(self.destinos.listar()[0].nombre, malicioso)  # la tabla sigue existiendo

    def test_politica_de_contrasena(self):
        for invalida in ("corta1", "sinnumeros", "12345678", "a1" * 40):
            with self.assertRaises(ValueError):
                Validador.validar_password(invalida)

    def test_email_duplicado_rechazado(self):
        self.auth.registrar_cliente("Ana", "ana@mail.cl", CLAVE)
        with self.assertRaises(ValueError):
            self.auth.registrar_cliente("Otra", "ana@mail.cl", CLAVE)

    def test_admin_tiene_menu_distinto(self):
        admin = self.auth.crear_administrador("Admin", "admin@viajes.cl", CLAVE)
        self.assertIsInstance(admin, Administrador)
        self.assertNotEqual(admin.obtener_menu(), Cliente(1, "a", "a@a.cl").obtener_menu())


class PruebasNegocio(BasePrueba):
    def test_costo_es_suma_de_destinos(self):
        self.assertEqual(self.crear_paquete().calcular_costo(), 350000)

    def test_reserva_calcula_monto_y_descuenta_cupos(self):
        paquete = self.crear_paquete(cupos=10)
        cliente = self.auth.registrar_cliente("Ana", "ana@mail.cl", CLAVE)
        reserva = self.reservas.crear_reserva(cliente, paquete, 3)
        self.assertEqual(reserva.monto_total, 1050000)
        self.assertEqual(self.paquetes.buscar_por_id(paquete.id_paquete).cupos_disponibles, 7)

    def test_no_permite_sobreventa(self):
        paquete = self.crear_paquete(cupos=2)
        cliente = self.auth.registrar_cliente("Ana", "ana@mail.cl", CLAVE)
        with self.assertRaises(ValueError):
            self.reservas.crear_reserva(cliente, paquete, 3)

    def test_no_elimina_destino_usado_en_paquete(self):
        paquete = self.crear_paquete()
        with self.assertRaises(ValueError):
            self.destinos.eliminar(paquete.destinos[0].id_destino)

    def test_historial_solo_muestra_reservas_propias(self):
        paquete = self.crear_paquete()
        ana = self.auth.registrar_cliente("Ana", "ana@mail.cl", CLAVE)
        luis = self.auth.registrar_cliente("Luis", "luis@mail.cl", CLAVE)
        self.reservas.crear_reserva(ana, self.paquetes.buscar_por_id(paquete.id_paquete), 1)
        self.assertEqual(len(self.reservas.historial_cliente(ana.id_usuario)), 1)
        self.assertEqual(len(self.reservas.historial_cliente(luis.id_usuario)), 0)

    def test_no_cancela_reserva_ajena_y_cancelar_devuelve_cupos(self):
        paquete = self.crear_paquete(cupos=5)
        ana = self.auth.registrar_cliente("Ana", "ana@mail.cl", CLAVE)
        luis = self.auth.registrar_cliente("Luis", "luis@mail.cl", CLAVE)
        reserva = self.reservas.crear_reserva(ana, paquete, 2)
        with self.assertRaises(ValueError):
            self.reservas.cancelar(reserva.id_reserva, luis)
        cancelada = self.reservas.cancelar(reserva.id_reserva, ana)
        self.assertEqual(cancelada.estado, Reserva.CANCELADA)
        self.assertEqual(self.paquetes.buscar_por_id(paquete.id_paquete).cupos_disponibles, 5)

    def test_paquete_con_fechas_invalidas(self):
        hoy = date.today()
        paquete = PaqueteTuristico("Malo", hoy + timedelta(days=5), hoy + timedelta(days=1), 5,
                                   destinos=[Destino("X", "Y", "Z", 1, 1)])
        with self.assertRaises(ValueError):
            paquete.validar()

    def test_no_elimina_paquete_con_reservas(self):
        paquete = self.crear_paquete()
        cliente = self.auth.registrar_cliente("Ana", "ana@mail.cl", CLAVE)
        self.reservas.crear_reserva(cliente, paquete, 1)
        with self.assertRaises(ValueError):
            self.paquetes.eliminar(paquete.id_paquete)


if __name__ == "__main__":
    unittest.main(verbosity=2)
