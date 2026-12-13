"""Punto de entrada: python main.py"""
from viajes_aventura.sistema import SistemaAgencia


def main() -> None:
    try:
        SistemaAgencia("viajes_aventura.db").iniciar()
    except (KeyboardInterrupt, EOFError):
        print("\nSistema cerrado por el usuario.")


if __name__ == "__main__":
    main()
