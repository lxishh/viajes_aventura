"""Versión con interfaz gráfica: python app_grafica.py

Usa la misma base de datos (viajes_aventura.db) y las mismas clases que main.py.
Primero ejecute `python inicializar.py` para crear la cuenta de administrador.
"""
from viajes_aventura.interfaz import AplicacionGrafica


def main() -> None:
    AplicacionGrafica("viajes_aventura.db").mainloop()


if __name__ == "__main__":
    main()
