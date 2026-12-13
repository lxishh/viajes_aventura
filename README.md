# Viajes Aventura – Sistema de gestión (TI3021 · ES4)

Sistema por consola en Python 3.10+ con POO, persistencia en SQLite y autenticación con bcrypt.

## Instalación y uso

```bash
pip install -r requirements.txt
python inicializar.py      # crea la BD, la cuenta de administrador y (opcional) datos de demostración
python main.py             # inicia el sistema (consola)
python app_grafica.py      # inicia el sistema con interfaz gráfica (Tkinter)
python -m unittest pruebas -v   # 16 pruebas funcionales y de seguridad
```

> Ejecuta el sistema desde una terminal (CMD, PowerShell o la terminal de VS Code).
> En la consola "Run" de algunos IDE, `getpass` no puede ocultar la contraseña y muestra una advertencia.

## Estructura (capas del diagrama de clases)

| Archivo | Capa | Clases | Requerimientos |
|---|---|---|---|
| `viajes_aventura/modelos.py` | Modelo | Usuario, Administrador, Cliente, Destino, PaqueteTuristico, Reserva | RF-05 a RF-08, RF-13, RF-16 |
| `viajes_aventura/validador.py` | Servicio | Validador | RNF-03 |
| `viajes_aventura/autenticacion.py` | Servicio | ServicioAutenticacion | RF-10, RF-11, RNF-01, RNF-02 |
| `viajes_aventura/gestor_destinos.py` | Servicio | GestorDestinos | RF-01 a RF-04 |
| `viajes_aventura/gestor_paquetes.py` | Servicio | GestorPaquetes | RF-05 a RF-09 |
| `viajes_aventura/gestor_reservas.py` | Servicio | GestorReservas | RF-13 a RF-16 |
| `viajes_aventura/base_datos.py` | Datos | GestorBaseDatos | RNF-04, RNF-05 |
| `viajes_aventura/sistema.py` | Presentación | SistemaAgencia (consola) | RF-12, RNF-06, RNF-07, RNF-08 |
| `viajes_aventura/interfaz.py` | Presentación | AplicacionGrafica (Tkinter), reutiliza los mismos gestores | Todos los RF |
| `app_grafica.py` | Entrada | Lanza la interfaz gráfica | – |
| `inicializar.py` | Utilidad | – | SUP-02 |
| `pruebas.py` | Pruebas | – | PB-16 |

## Seguridad aplicada

- **Contraseñas:** solo se guarda el hash bcrypt (factor de costo 12, *salt* automático); nunca texto plano.
- **Login:**
  - mensaje genérico ante cualquier fallo;
  - bloqueo al tercer intento;
  - si el correo no existe, se verifica contra un hash ficticio para que el tiempo de respuesta no revele qué correos están registrados.
- **Inyección SQL:** todas las consultas usan parámetros `?`; no hay SQL armado con datos del usuario.
- **Integridad:**
  - `PRAGMA foreign_keys = ON`;
  - restricciones `CHECK` y `UNIQUE`;
  - transacciones con *commit* o *rollback*;
  - `UPDATE ... WHERE cupos_disponibles >= ?`, que impide la sobreventa.
- **Autorización:** el menú depende del rol (polimorfismo de `obtener_menu()`), y un cliente solo ve y cancela sus propias reservas (filtro por `id_usuario` en SQL).
- **Errores:** el usuario solo ve mensajes controlados; nunca trazas ni sentencias SQL.
