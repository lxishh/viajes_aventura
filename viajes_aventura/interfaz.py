"""Interfaz gráfica (Tkinter) de Viajes Aventura.

Reutiliza las mismas capas que la versión de consola: modelos, gestores,
ServicioAutenticacion y GestorBaseDatos. Solo cambia la presentación, lo que
demuestra la separación en capas del diseño.

Estilo visual: paleta índigo + verde agua con fondos suaves, controles
segmentados, campos con ícono a la derecha, tarjetas de dato y etiquetas
(chips) con botón para quitar.
"""
import calendar
import math
import sqlite3
import tkinter as tk
import tkinter.font as tkfont
from datetime import date
from tkinter import ttk

from PIL import Image, ImageDraw, ImageTk

from .autenticacion import AccesoBloqueadoError, ServicioAutenticacion
from .base_datos import GestorBaseDatos
from .gestor_destinos import GestorDestinos
from .gestor_paquetes import GestorPaquetes
from .gestor_reservas import GestorReservas
from .modelos import Destino, PaqueteTuristico, formatear_monto
from .validador import Validador

# --------------------------------------------------------------------------- #
# Paleta (tomada de la imagen de referencia)
# --------------------------------------------------------------------------- #
INDIGO = "#5B5EF4"
INDIGO_OSC = "#4A4DE0"
INDIGO_SUAVE = "#ECECFD"
INDIGO_BORDE = "#B9BAF7"
TEAL = "#17C9A3"
TEAL_OSC = "#0FAE8B"
TEAL_SUAVE = "#E1F8F2"
TEAL_BORDE = "#9DE6D3"
GRIS_SUAVE = "#EEEEF3"
GRIS_BORDE = "#CBCCD8"
GRIS_TEXTO = "#9C9DB2"
TEXTO = "#3E406E"
BLANCO = "#FFFFFF"
FONDO = "#F7F7FC"

MESES = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto",
         "Septiembre", "Octubre", "Noviembre", "Diciembre"]

_FAMILIA = "Segoe UI"


def fuente(tamano: int, negrita: bool = False):
    """Tamaño en píxeles (negativo) para que texto y dibujos escalen igual."""
    return (_FAMILIA, -tamano, "bold") if negrita else (_FAMILIA, -tamano)


class Lienzo(tk.Canvas):
    """Canvas con bordes suavizados.

    El Canvas de Tk en Windows dibuja sin antialiasing (círculos y esquinas dentados).
    Esta clase registra las figuras, las dibuja con Pillow a 4x y las reduce con
    filtro LANCZOS: el resultado se muestra como una imagen de fondo nítida.
    El texto sigue siendo texto de Tk (ya suavizado por Windows) y queda encima.
    """

    SS = 4  # factor de sobremuestreo

    def __init__(self, padre, **kw):
        super().__init__(padre, **kw)
        self._ops, self._img, self._pendiente = [], None, False
        self.bind("<Configure>", lambda e: self._programar(), add="+")

    # --- registro de figuras (misma firma que tk.Canvas) ---------------------
    def _registrar(self, op):
        self._ops.append(op)
        self._programar()

    def _programar(self):
        if not self._pendiente:
            self._pendiente = True
            self.after_idle(self.pintar)

    def create_oval(self, x1, y1, x2, y2, **kw):
        self._registrar(("oval", (x1, y1, x2, y2), kw))

    def create_rectangle(self, x1, y1, x2, y2, **kw):
        self._registrar(("rect", (x1, y1, x2, y2), kw))

    def create_rrect(self, x1, y1, x2, y2, r, **kw):
        self._registrar(("rrect", (x1, y1, x2, y2, r), kw))

    def create_line(self, *pts, **kw):
        self._registrar(("line", pts, kw))

    def create_polygon(self, *pts, **kw):
        if len(pts) == 1:
            pts = tuple(pts[0])
        self._registrar(("poly", pts, kw))

    def create_arc(self, x1, y1, x2, y2, **kw):
        self._registrar(("arc", (x1, y1, x2, y2), kw))

    def delete(self, *args):
        if "all" in args:
            self._ops = []
        return super().delete(*args)

    # --- dibujo con Pillow ----------------------------------------------------
    def pintar(self):
        self._pendiente = False
        ancho, alto = self.winfo_width(), self.winfo_height()
        if ancho <= 1:
            ancho, alto = int(self.cget("width")), int(self.cget("height"))
        k = self.SS
        img = Image.new("RGB", (ancho * k, alto * k), self.winfo_rgb_hex())
        d = ImageDraw.Draw(img)
        for tipo, c, kw in self._ops:
            relleno = kw.get("fill") or None
            borde = kw.get("outline") or None
            grosor = max(1, round(float(kw.get("width", 1)) * k))
            if tipo == "rrect":
                x1, y1, x2, y2, r = c
                d.rounded_rectangle([x1 * k, y1 * k, x2 * k - 1, y2 * k - 1], radius=r * k, fill=relleno,
                                    outline=borde, width=grosor if borde else 0)
            elif tipo == "rect":
                d.rectangle([c[0] * k, c[1] * k, c[2] * k - 1, c[3] * k - 1], fill=relleno,
                            outline=borde, width=grosor if borde else 0)
            elif tipo == "oval":
                d.ellipse([c[0] * k, c[1] * k, c[2] * k, c[3] * k], fill=relleno,
                          outline=borde, width=grosor if borde else 0)
            elif tipo == "line":
                pts = [v * k for v in c]
                d.line(pts, fill=relleno or "#000000", width=grosor, joint="curve")
                for i in range(0, len(pts), 2):  # extremos redondeados
                    x, y, r = pts[i], pts[i + 1], grosor / 2
                    d.ellipse([x - r, y - r, x + r, y + r], fill=relleno or "#000000")
            elif tipo == "poly":
                pts = [v * k for v in c]
                d.polygon(pts, fill=relleno, outline=borde, width=grosor if borde else 1)
            elif tipo == "arc":
                inicio, extension = float(kw.get("start", 0)), float(kw.get("extent", 90))
                d.arc([c[0] * k, c[1] * k, c[2] * k, c[3] * k], start=-(inicio + extension), end=-inicio,
                      fill=borde or relleno, width=grosor)
        img = img.resize((ancho, alto), Image.LANCZOS)
        self._img = ImageTk.PhotoImage(img)
        super().delete("fondo")
        self.create_image(0, 0, image=self._img, anchor="nw", tags=("fondo",))
        self.tag_lower("fondo")

    def winfo_rgb_hex(self):
        r, g, b = self.winfo_rgb(self.cget("bg"))
        return f"#{r // 256:02x}{g // 256:02x}{b // 256:02x}"


def rect_redondeado(cv, x1, y1, x2, y2, r, **kw):
    if isinstance(cv, Lienzo):
        return cv.create_rrect(x1, y1, x2, y2, r, **kw)
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
           x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return cv.create_polygon(pts, smooth=True, **kw)


# --------------------------------------------------------------------------- #
# Íconos dibujados (sin imágenes externas)
# --------------------------------------------------------------------------- #
def dibujar_icono(cv: tk.Canvas, nombre: str, cx: float, cy: float, color: str, k: float = 1.0):
    a = 1.7 * k
    if nombre == "buscar":
        cv.create_oval(cx - 6 * k, cy - 6 * k, cx + 3 * k, cy + 3 * k, outline=color, width=a)
        cv.create_line(cx + 2 * k, cy + 2 * k, cx + 7 * k, cy + 7 * k, fill=color, width=a)
    elif nombre == "usuario":
        cv.create_oval(cx - 3.5 * k, cy - 8 * k, cx + 3.5 * k, cy - 1 * k, outline=color, width=a)
        cv.create_arc(cx - 7 * k, cy + 1 * k, cx + 7 * k, cy + 15 * k, start=0, extent=180,
                      style="arc", outline=color, width=a)
    elif nombre == "candado":
        cv.create_arc(cx - 4.5 * k, cy - 10 * k, cx + 4.5 * k, cy + 1 * k, start=0, extent=180,
                      style="arc", outline=color, width=a)
        cv.create_line(cx - 4.5 * k, cy - 4.5 * k, cx - 4.5 * k, cy - 1 * k, fill=color, width=a)
        cv.create_line(cx + 4.5 * k, cy - 4.5 * k, cx + 4.5 * k, cy - 1 * k, fill=color, width=a)
        cv.create_rectangle(cx - 7 * k, cy - 1 * k, cx + 7 * k, cy + 8 * k, outline=color, width=a)
        cv.create_line(cx, cy + 2 * k, cx, cy + 5 * k, fill=color, width=a)
    elif nombre == "correo":
        cv.create_rectangle(cx - 7 * k, cy - 5 * k, cx + 7 * k, cy + 5 * k, outline=color, width=a)
        cv.create_line(cx - 7 * k, cy - 5 * k, cx, cy + 1 * k, cx + 7 * k, cy - 5 * k, fill=color, width=a)
    elif nombre == "calendario":
        cv.create_rectangle(cx - 7 * k, cy - 5 * k, cx + 7 * k, cy + 7 * k, outline=color, width=a)
        cv.create_line(cx - 7 * k, cy - 1 * k, cx + 7 * k, cy - 1 * k, fill=color, width=a)
        cv.create_line(cx - 3 * k, cy - 8 * k, cx - 3 * k, cy - 3 * k, fill=color, width=a)
        cv.create_line(cx + 3 * k, cy - 8 * k, cx + 3 * k, cy - 3 * k, fill=color, width=a)
    elif nombre == "pin":
        cv.create_oval(cx - 7 * k, cy - 10 * k, cx + 7 * k, cy + 4 * k, outline=color, width=a)
        cv.create_line(cx - 5 * k, cy + 1 * k, cx, cy + 10 * k, cx + 5 * k, cy + 1 * k, fill=color, width=a)
        cv.create_oval(cx - 2.5 * k, cy - 5.5 * k, cx + 2.5 * k, cy - 0.5 * k, outline=color, width=a)
    elif nombre == "maleta":
        cv.create_rectangle(cx - 9 * k, cy - 5 * k, cx + 9 * k, cy + 8 * k, outline=color, width=a)
        cv.create_rectangle(cx - 4 * k, cy - 9 * k, cx + 4 * k, cy - 5 * k, outline=color, width=a)
        cv.create_line(cx - 9 * k, cy + 1 * k, cx + 9 * k, cy + 1 * k, fill=color, width=a)
    elif nombre == "ticket":
        cv.create_rectangle(cx - 9 * k, cy - 6 * k, cx + 9 * k, cy + 6 * k, outline=color, width=a)
        cv.create_line(cx + 3 * k, cy - 6 * k, cx + 3 * k, cy + 6 * k, fill=color, width=a, dash=(2, 2))
    elif nombre == "dinero":
        cv.create_oval(cx - 9 * k, cy - 9 * k, cx + 9 * k, cy + 9 * k, outline=color, width=a)
        cv.create_text(cx, cy, text="$", fill=color, font=fuente(int(13 * k), True))
    elif nombre == "check":
        cv.create_line(cx - 6 * k, cy, cx - 2 * k, cy + 4 * k, cx + 6 * k, cy - 5 * k, fill=color, width=a)
    elif nombre == "estrella":
        pts = []
        for i in range(10):
            ang = -1.5708 + i * 0.6283
            r = (7 if i % 2 == 0 else 3) * k
            pts += [cx + r * math.cos(ang), cy + r * math.sin(ang)]
        cv.create_polygon(pts, outline=color, fill="", width=1.5 * k)
    elif nombre == "alerta":
        cv.create_line(cx, cy - 7 * k, cx, cy + 2 * k, fill=color, width=a + 1)
        cv.create_oval(cx - 1.5 * k, cy + 5 * k, cx + 1.5 * k, cy + 8 * k, fill=color, outline=color)
    elif nombre == "avion":
        cv.create_polygon(cx - 9 * k, cy + 1 * k, cx + 9 * k, cy - 6 * k, cx + 2 * k, cy + 8 * k,
                          cx - 1 * k, cy + 2 * k, fill=color, outline=color)


# --------------------------------------------------------------------------- #
# Componentes visuales
# --------------------------------------------------------------------------- #
ESTILOS_BOTON = {
    # estilo: (relleno, borde, texto, relleno al pasar el mouse)
    "indigo": (INDIGO, INDIGO, BLANCO, INDIGO_OSC),
    "teal": (TEAL, TEAL, BLANCO, TEAL_OSC),
    "suave_indigo": (INDIGO_SUAVE, INDIGO_BORDE, INDIGO, "#E0E0FC"),
    "suave_teal": (TEAL_SUAVE, TEAL_BORDE, TEAL_OSC, "#D2F4EB"),
    "suave_gris": (GRIS_SUAVE, GRIS_BORDE, TEXTO, "#E4E4EC"),
}


class Boton(Lienzo):
    def __init__(self, padre, texto, comando, estilo="indigo", ancho=140, alto=38, bg=BLANCO):
        super().__init__(padre, width=ancho, height=alto, bg=bg, highlightthickness=0, bd=0, cursor="hand2")
        self._texto, self._comando, self._estilo = texto, comando, estilo
        self._ancho, self._alto, self._hover = ancho, alto, False
        self.bind("<Enter>", lambda e: self._set_hover(True))
        self.bind("<Leave>", lambda e: self._set_hover(False))
        self.bind("<Button-1>", lambda e: self._comando())
        self._dibujar()

    def _set_hover(self, valor):
        self._hover = valor
        self._dibujar()

    def _dibujar(self):
        self.delete("all")
        relleno, borde, color, hover = ESTILOS_BOTON[self._estilo]
        rect_redondeado(self, 1, 1, self._ancho - 1, self._alto - 1, 9,
                        fill=hover if self._hover else relleno, outline=borde)
        self.create_text(self._ancho / 2, self._alto / 2, text=self._texto, fill=color, font=fuente(13))


class Segmentado(Lienzo):
    """Control segmentado tipo 'Day | Week | Month | Year'."""

    def __init__(self, padre, opciones, comando, estilo="indigo", ancho_seg=120, alto=40, bg=BLANCO, activo=0):
        self._n = len(opciones)
        super().__init__(padre, width=ancho_seg * self._n + 4, height=alto, bg=bg,
                         highlightthickness=0, cursor="hand2")
        self._opciones, self._comando = opciones, comando
        self._aseg, self._alto_seg, self.activo = ancho_seg, alto, activo
        self._color = INDIGO if estilo == "indigo" else TEAL
        self._suave = INDIGO_SUAVE if estilo == "indigo" else TEAL_SUAVE
        self._borde = INDIGO_BORDE if estilo == "indigo" else TEAL_BORDE
        self.bind("<Button-1>", self._click)
        self._dibujar()

    def _dibujar(self):
        self.delete("all")
        total = self._aseg * self._n + 2
        rect_redondeado(self, 2, 2, total, self._alto_seg - 2, 6, fill=self._suave, outline=self._borde)
        for i, texto in enumerate(self._opciones):
            x0 = 2 + i * self._aseg
            if i == self.activo:
                rect_redondeado(self, x0, 2, x0 + self._aseg, self._alto_seg - 2, 6, fill=self._color, outline=self._color)
                self.create_text(x0 + self._aseg / 2, self._alto_seg / 2, text=texto, fill=BLANCO, font=fuente(14))
            else:
                self.create_text(x0 + self._aseg / 2, self._alto_seg / 2, text=texto, fill=self._color, font=fuente(14))
                siguiente = i + 1
                if siguiente < self._n and siguiente != self.activo:
                    self.create_line(x0 + self._aseg, 13, x0 + self._aseg, self._alto_seg - 13, fill=self._borde)

    def _click(self, evento):
        indice = min(self._n - 1, max(0, int((evento.x - 2) // self._aseg)))
        if indice != self.activo:
            self.activo = indice
            self._dibujar()
            self._comando(indice)


class CampoIcono(tk.Frame):
    """Campo de texto con cuadro de ícono a la derecha (Search / Login / Password)."""

    def __init__(self, padre, icono, estilo="indigo", oculto=False, marcador="", al_click_icono=None):
        suave = INDIGO_SUAVE if estilo == "indigo" else TEAL_SUAVE
        borde = INDIGO_BORDE if estilo == "indigo" else TEAL_BORDE
        color = INDIGO if estilo == "indigo" else TEAL
        super().__init__(padre, bg=suave, highlightthickness=1, highlightbackground=borde, highlightcolor=color)
        self._oculto, self._marcador, self._mostrando_marcador = oculto, marcador, False
        self._visible = False
        if oculto and al_click_icono is None:
            al_click_icono = self._alternar_visibilidad
        self.entry = tk.Entry(self, bd=0, bg=suave, fg=TEXTO, insertbackground=color, font=fuente(14), width=10,
                              relief="flat", disabledbackground=suave, highlightthickness=0)
        self.entry.pack(side="left", fill="both", expand=True, padx=(12, 6), pady=9)
        cv = Lienzo(self, width=30, height=30, bg=suave, highlightthickness=0)
        cv.pack(side="right", padx=6)
        rect_redondeado(cv, 1, 1, 29, 29, 6, fill=color, outline=color)
        dibujar_icono(cv, icono, 15, 15, BLANCO, 0.9)
        if al_click_icono:
            cv.configure(cursor="hand2")
            cv.bind("<Button-1>", lambda e: al_click_icono())
        if marcador:
            self.entry.bind("<FocusIn>", self._quitar_marcador)
            self.entry.bind("<FocusOut>", self._poner_marcador)
            self._poner_marcador()
        elif oculto:
            self.entry.configure(show="•")

    def _poner_marcador(self, _=None):
        if not self.entry.get():
            self._mostrando_marcador = True
            self.entry.configure(show="", fg=GRIS_TEXTO)
            self.entry.insert(0, self._marcador)

    def _quitar_marcador(self, _=None):
        if self._mostrando_marcador:
            self._mostrando_marcador = False
            self.entry.delete(0, "end")
            self.entry.configure(fg=TEXTO, show="•" if self._oculto and not self._visible else "")

    def _alternar_visibilidad(self):
        """Clic en el candado: muestra u oculta la contraseña escrita."""
        if self._mostrando_marcador:
            return
        self._visible = not self._visible
        self.entry.configure(show="" if self._visible else "•")

    def get(self) -> str:
        return "" if self._mostrando_marcador else self.entry.get()

    def set(self, valor) -> None:
        self._quitar_marcador()
        self.entry.delete(0, "end")
        self.entry.insert(0, "" if valor is None else str(valor))
        if not self.entry.get() and self._marcador:
            self._poner_marcador()


class Chip(tk.Frame):
    """Etiqueta tipo '#Lorem' con cuadro × para quitar."""

    def __init__(self, padre, texto, estilo="indigo", al_quitar=None):
        suave = INDIGO_SUAVE if estilo == "indigo" else TEAL_SUAVE
        borde = INDIGO_BORDE if estilo == "indigo" else TEAL_BORDE
        color = INDIGO if estilo == "indigo" else TEAL
        super().__init__(padre, bg=suave, highlightthickness=1, highlightbackground=borde)
        if al_quitar:
            x = tk.Label(self, text="×", bg=color, fg=BLANCO, font=fuente(12, True), width=2, cursor="hand2")
            x.pack(side="left", padx=(5, 3), pady=4)
            x.bind("<Button-1>", lambda e: al_quitar())
        tk.Label(self, text=f"#{texto}", bg=suave, fg=color, font=fuente(12)).pack(side="left", padx=(4, 8), pady=3)


class TarjetaDato(Lienzo):
    """Tarjeta con círculo, ícono, número y leyenda (como las de candado)."""

    def __init__(self, padre, icono, numero, leyenda, estilo="teal_suave", bg=FONDO):
        super().__init__(padre, width=176, height=176, bg=bg, highlightthickness=0)
        if estilo == "teal_solido":
            fondo, borde, circulo, icono_c, texto = TEAL, TEAL, BLANCO, TEAL, BLANCO
        elif estilo == "indigo_suave":
            fondo, borde, circulo, icono_c, texto = INDIGO_SUAVE, INDIGO_BORDE, INDIGO, BLANCO, INDIGO
        else:
            fondo, borde, circulo, icono_c, texto = TEAL_SUAVE, TEAL_BORDE, TEAL, BLANCO, TEAL_OSC
        self.create_rectangle(2, 2, 174, 174, fill=fondo, outline=borde)
        self.create_oval(58, 22, 118, 82, fill=circulo, outline=circulo)
        dibujar_icono(self, icono, 88, 52, icono_c, 1.6)
        self.create_text(88, 116, text=str(numero), fill=texto, font=fuente(22, True))
        self.create_text(88, 146, text=leyenda, fill=texto, font=fuente(12), width=160, justify="center")


class TarjetaResumen(Lienzo):
    """Tarjeta horizontal: círculo con ícono a la izquierda, número y leyenda a la derecha.
    Se redibuja al cambiar de tamaño para ocupar todo el ancho de su columna."""

    ESTILOS = {
        "teal_suave": (TEAL_SUAVE, TEAL_BORDE, TEAL, BLANCO, TEAL_OSC, TEAL_OSC),
        "indigo_suave": (INDIGO_SUAVE, INDIGO_BORDE, INDIGO, BLANCO, INDIGO, INDIGO),
        "teal_solido": (TEAL, TEAL, BLANCO, TEAL, BLANCO, BLANCO),
        "indigo_solido": (INDIGO, INDIGO, BLANCO, INDIGO, BLANCO, BLANCO),
    }

    def __init__(self, padre, icono, valor, leyenda, estilo="teal_suave", bg=FONDO):
        super().__init__(padre, height=104, bg=bg, highlightthickness=0)
        self._datos = (icono, str(valor), leyenda, estilo)
        self.bind("<Configure>", lambda e: self._dibujar(e.width))

    def _dibujar(self, ancho):
        icono, valor, leyenda, estilo = self._datos
        fondo, borde, circulo, icono_c, numero_c, texto_c = self.ESTILOS[estilo]
        self.delete("all")
        rect_redondeado(self, 1, 1, ancho - 1, 103, 10, fill=fondo, outline=borde)
        self.create_oval(22, 24, 78, 80, fill=circulo, outline=circulo)
        dibujar_icono(self, icono, 50, 52, icono_c, 1.45)
        tam = 24 if len(valor) <= 8 else 19
        self.create_text(96, 44, text=valor, anchor="w", fill=numero_c, font=fuente(tam, True))
        self.create_text(96, 74, text=leyenda, anchor="w", fill=texto_c, font=fuente(13))


class Aviso(Lienzo):
    """Tarjeta de notificación (bloque de color + título + texto + indicador)."""

    def __init__(self, padre, tipo, titulo, texto, ancho=560, bg=FONDO):
        super().__init__(padre, width=ancho, height=74, bg=bg, highlightthickness=0)
        if tipo == "ok":
            fondo, borde, bloque, color, icono = TEAL_SUAVE, TEAL_BORDE, TEAL, TEAL_OSC, "usuario"
        elif tipo == "error":
            fondo, borde, bloque, color, icono = INDIGO_SUAVE, INDIGO_BORDE, INDIGO, INDIGO, "alerta"
        else:
            fondo, borde, bloque, color, icono = GRIS_SUAVE, GRIS_BORDE, "#BDBECF", GRIS_TEXTO, "estrella"
        self.create_rectangle(2, 2, ancho - 2, 72, fill=fondo, outline=borde)
        self.create_rectangle(2, 2, 74, 72, fill=bloque, outline=bloque)
        dibujar_icono(self, icono, 38, 37, BLANCO, 1.5)
        self.create_text(92, 22, text=titulo, anchor="w", fill=color, font=fuente(15))
        self.create_text(92, 47, text=texto, anchor="w", fill=color, font=fuente(12), width=ancho - 170)
        if tipo == "ok":
            self.create_oval(ancho - 50, 20, ancho - 16, 54, fill=TEAL, outline=TEAL)
            dibujar_icono(self, "check", ancho - 33, 37, BLANCO, 1.1)
        elif tipo == "error":
            self.create_oval(ancho - 50, 20, ancho - 16, 54, fill=INDIGO, outline=INDIGO)
            self.create_text(ancho - 33, 36, text="×", fill=BLANCO, font=fuente(18, True))
        else:
            self.create_oval(ancho - 48, 22, ancho - 18, 52, fill="#C4C5D3", outline="#C4C5D3")


class BarraOcupacion(Lienzo):
    """Barra vertical con perilla y porcentaje (como los sliders de la imagen)."""

    def __init__(self, padre, porcentaje, nombre, estilo="indigo", bg=BLANCO):
        super().__init__(padre, width=132, height=250, bg=bg, highlightthickness=0)
        color = INDIGO if estilo == "indigo" else TEAL
        suave = INDIGO_SUAVE if estilo == "indigo" else TEAL_SUAVE
        borde = INDIGO_BORDE if estilo == "indigo" else TEAL_BORDE
        cx, arriba, abajo = 46, 16, 196
        rect_redondeado(self, cx - 8, arriba, cx + 8, abajo, 3, fill=suave, outline=borde)
        porcentaje = max(0, min(100, porcentaje))
        nivel = abajo - (abajo - arriba) * porcentaje / 100
        if porcentaje > 0:
            rect_redondeado(self, cx - 8, nivel, cx + 8, abajo, 3, fill=color, outline=color)
        self.create_oval(cx - 16, nivel - 16, cx + 16, nivel + 16, fill=BLANCO, outline=borde, width=1.5)
        self.create_oval(cx - 6, nivel - 6, cx + 6, nivel + 6, fill=color, outline=color)
        self.create_text(cx + 24, nivel, text=f"{porcentaje:.0f}%", anchor="w", fill=color, font=fuente(14))
        if porcentaje < 90:
            self.create_text(cx + 14, arriba, text="— 100%", anchor="w", fill=GRIS_TEXTO, font=fuente(10))
        if porcentaje > 10:
            self.create_text(cx + 14, abajo, text="— 0%", anchor="w", fill=GRIS_TEXTO, font=fuente(10))
        corto = nombre if len(nombre) <= 17 else nombre[:16] + "…"
        self.create_text(66, 230, text=corto, fill=TEXTO, font=fuente(12), anchor="center")


class CalendarioPopup(tk.Toplevel):
    """Selector de fecha con encabezado índigo, fines de semana en verde agua."""

    ANCHO, ALTO_CELDA = 336, 34

    def __init__(self, padre, al_elegir, inicial: date | None = None):
        super().__init__(padre)
        self.withdraw()
        self.title("Elegir fecha")
        self.resizable(False, False)
        self.configure(bg=BLANCO)
        self.transient(padre.winfo_toplevel())
        self._al_elegir = al_elegir
        hoy = date.today()
        self._sel = inicial
        self._mes = (inicial or hoy).month
        self._anio = (inicial or hoy).year
        self.cv = Lienzo(self, width=self.ANCHO, height=300, bg=INDIGO_SUAVE, highlightthickness=1,
                            highlightbackground=INDIGO_BORDE)
        self.cv.pack(padx=10, pady=10)
        self.cv.bind("<Button-1>", self._click)
        self.bind("<Escape>", lambda e: (self.grab_release(), self.destroy()))
        self._dibujar()
        self.update_idletasks()
        x = padre.winfo_rootx()
        y = padre.winfo_rooty() + padre.winfo_height() + 4
        self.geometry(f"+{x}+{y}")
        self.deiconify()
        self.grab_set()

    def _dibujar(self):
        cv, w = self.cv, self.ANCHO
        cv.delete("all")
        cv.create_rectangle(0, 0, w + 2, 44, fill=INDIGO, outline=INDIGO)
        cv.create_text(28, 22, text="◀", fill=BLANCO, font=fuente(12), tags="mes_ant")
        cv.create_text(125, 22, text=MESES[self._mes - 1], fill=BLANCO, font=fuente(16))
        cv.create_text(222, 22, text="▶", fill=BLANCO, font=fuente(12), tags="mes_sig")
        cv.create_text(250, 22, text="◀", fill=BLANCO, font=fuente(12), tags="anio_ant")
        cv.create_text(287, 22, text=str(self._anio), fill=BLANCO, font=fuente(16))
        cv.create_text(322, 22, text="▶", fill=BLANCO, font=fuente(12), tags="anio_sig")
        col = w / 7
        for i, d in enumerate("LMMJVSD"):
            cv.create_text(col * i + col / 2, 64, text=d, fill=TEAL if i >= 5 else TEXTO, font=fuente(13))
        semanas = calendar.Calendar(firstweekday=0).monthdayscalendar(self._anio, self._mes)
        for fila, semana in enumerate(semanas):
            y = 94 + fila * self.ALTO_CELDA
            for i, dia in enumerate(semana):
                if not dia:
                    continue
                x = col * i + col / 2
                elegido = self._sel == date(self._anio, self._mes, dia)
                if elegido:
                    rect_redondeado(cv, x - 19, y - 14, x + 19, y + 14, 5, fill=INDIGO, outline=INDIGO)
                color = BLANCO if elegido else (TEAL if i >= 5 else TEXTO)
                cv.create_text(x, y, text=str(dia), fill=color, font=fuente(14), tags=(f"d{dia}",))

    def _click(self, evento):
        for tag in self.cv.gettags(self.cv.find_closest(evento.x, evento.y)[0]):
            if tag == "mes_ant":
                self._mes, self._anio = (12, self._anio - 1) if self._mes == 1 else (self._mes - 1, self._anio)
            elif tag == "mes_sig":
                self._mes, self._anio = (1, self._anio + 1) if self._mes == 12 else (self._mes + 1, self._anio)
            elif tag == "anio_ant":
                self._anio -= 1
            elif tag == "anio_sig":
                self._anio += 1
            elif tag.startswith("d") and tag[1:].isdigit():
                self._al_elegir(date(self._anio, self._mes, int(tag[1:])))
                self.grab_release()
                self.destroy()
                return
        self._dibujar()


# --------------------------------------------------------------------------- #
# Utilidades de maquetación
# --------------------------------------------------------------------------- #
def etiqueta(padre, texto, tamano=13, color=TEXTO, negrita=False, bg=None, **kw):
    return tk.Label(padre, text=texto, fg=color, bg=bg or padre.cget("bg"), font=fuente(tamano, negrita), **kw)


def panel(padre, **kw):
    return tk.Frame(padre, bg=BLANCO, highlightthickness=1, highlightbackground=GRIS_BORDE,
                    highlightcolor=GRIS_BORDE, **kw)


def campo_con_titulo(padre, titulo, icono, estilo="indigo", **kw):
    etiqueta(padre, titulo, 12, GRIS_TEXTO).pack(anchor="w", pady=(8, 3))
    campo = CampoIcono(padre, icono, estilo, **kw)
    campo.pack(fill="x")
    return campo


def crear_tabla(padre, columnas, alto=12):
    marco = tk.Frame(padre, bg=BLANCO, highlightthickness=1, highlightbackground=INDIGO_BORDE)
    tabla = ttk.Treeview(marco, columns=[c[0] for c in columnas], show="headings", height=alto,
                         style="VA.Treeview", selectmode="browse")
    for clave, titulo, ancho, alineacion in columnas:
        tabla.heading(clave, text=titulo, anchor=alineacion)
        tabla.column(clave, width=ancho, anchor=alineacion, stretch=True)
    barra = ttk.Scrollbar(marco, orient="vertical", command=tabla.yview, style="VA.Vertical.TScrollbar")
    tabla.configure(yscrollcommand=barra.set)
    tabla.pack(side="left", fill="both", expand=True)
    barra.pack(side="right", fill="y")
    tabla.tag_configure("par", background="#FAFAFF")
    tabla.tag_configure("confirmada", foreground=TEAL_OSC)
    tabla.tag_configure("cancelada", foreground=GRIS_TEXTO)
    return marco, tabla


def confirmar(padre, titulo: str, mensaje: str, texto_ok: str = "Confirmar", peligro: bool = False) -> bool:
    """Diálogo modal con el estilo de la app (reemplaza al cuadro nativo de Windows)."""
    raiz = padre.winfo_toplevel()
    dialogo = tk.Toplevel(raiz)
    dialogo.withdraw()
    dialogo.title(titulo)
    dialogo.configure(bg=BLANCO)
    dialogo.resizable(False, False)
    dialogo.transient(raiz)
    resultado = {"ok": False}

    cuerpo = tk.Frame(dialogo, bg=BLANCO)
    cuerpo.pack(padx=28, pady=(24, 20))
    fila = tk.Frame(cuerpo, bg=BLANCO)
    fila.pack(fill="x")
    icono = Lienzo(fila, width=52, height=52, bg=BLANCO, highlightthickness=0)
    icono.pack(side="left", anchor="n")
    color = INDIGO if peligro else TEAL
    icono.create_oval(2, 2, 50, 50, fill=INDIGO_SUAVE if peligro else TEAL_SUAVE, outline="")
    dibujar_icono(icono, "alerta" if peligro else "check", 26, 26, color, 1.3)
    textos = tk.Frame(fila, bg=BLANCO)
    textos.pack(side="left", padx=(16, 0))
    etiqueta(textos, titulo, 17, TEXTO, True).pack(anchor="w")
    etiqueta(textos, mensaje, 13, GRIS_TEXTO, justify="left", wraplength=340).pack(anchor="w", pady=(4, 0))

    def cerrar(valor):
        resultado["ok"] = valor
        dialogo.grab_release()
        dialogo.destroy()

    botones = tk.Frame(cuerpo, bg=BLANCO)
    botones.pack(fill="x", pady=(22, 0))
    Boton(botones, texto_ok, lambda: cerrar(True), "indigo" if peligro else "teal", ancho=140).pack(side="right")
    Boton(botones, "Volver", lambda: cerrar(False), "suave_gris", ancho=110).pack(side="right", padx=10)
    dialogo.bind("<Escape>", lambda e: cerrar(False))
    dialogo.bind("<Return>", lambda e: cerrar(True))
    dialogo.protocol("WM_DELETE_WINDOW", lambda: cerrar(False))

    dialogo.update_idletasks()
    x = raiz.winfo_rootx() + (raiz.winfo_width() - dialogo.winfo_reqwidth()) // 2
    y = raiz.winfo_rooty() + (raiz.winfo_height() - dialogo.winfo_reqheight()) // 3
    dialogo.geometry(f"+{x}+{y}")
    dialogo.deiconify()
    dialogo.grab_set()
    dialogo.focus_set()
    raiz.wait_window(dialogo)
    return resultado["ok"]


def mostrar_vacio(tabla, texto: str) -> None:
    """Muestra un mensaje centrado cuando la tabla no tiene filas."""
    marco = tabla.master
    anterior = getattr(marco, "_aviso_vacio", None)
    if anterior is not None:
        anterior.destroy()
        marco._aviso_vacio = None
    if not tabla.get_children():
        etiqueta_vacia = tk.Label(marco, text=texto, bg=BLANCO, fg=GRIS_TEXTO, font=fuente(14))
        etiqueta_vacia.place(relx=0.5, rely=0.45, anchor="center")
        marco._aviso_vacio = etiqueta_vacia


def configurar_estilos(raiz: tk.Tk) -> None:
    global _FAMILIA
    familias = set(tkfont.families(raiz))
    _FAMILIA = next((f for f in ("Poppins", "Segoe UI", "Helvetica") if f in familias), "TkDefaultFont")
    estilo = ttk.Style(raiz)
    estilo.theme_use("clam")
    estilo.configure("VA.Treeview", background=BLANCO, fieldbackground=BLANCO, foreground=TEXTO,
                     rowheight=32, font=fuente(13), borderwidth=0, relief="flat")
    estilo.configure("VA.Treeview.Heading", background=INDIGO_SUAVE, foreground=INDIGO,
                     font=fuente(13), relief="flat", borderwidth=0, padding=(6, 8))
    estilo.map("VA.Treeview.Heading", background=[("active", "#E0E0FC")])
    estilo.map("VA.Treeview", background=[("selected", INDIGO)], foreground=[("selected", BLANCO)])
    estilo.layout("VA.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
    estilo.layout("VA.Vertical.TScrollbar", [("Vertical.Scrollbar.trough", {"sticky": "ns", "children": [
        ("Vertical.Scrollbar.thumb", {"expand": "1", "sticky": "nswe"})]})])
    estilo.configure("VA.Vertical.TScrollbar", troughcolor=BLANCO, background=INDIGO_BORDE, bordercolor=BLANCO,
                     lightcolor=INDIGO_BORDE, darkcolor=INDIGO_BORDE, gripcount=0, width=8, arrowsize=8)
    estilo.map("VA.Vertical.TScrollbar", background=[("active", INDIGO)])
    estilo.configure("VA.TCombobox", fieldbackground=TEAL_SUAVE, background=TEAL_SUAVE, foreground=TEXTO,
                     bordercolor=TEAL_BORDE, arrowcolor=TEAL_OSC, padding=6)
    estilo.map("VA.TCombobox", fieldbackground=[("readonly", TEAL_SUAVE)],
               selectbackground=[("readonly", TEAL_SUAVE)], selectforeground=[("readonly", TEXTO)])
    estilo.configure("VA.TSpinbox", fieldbackground=TEAL_SUAVE, background=TEAL_SUAVE, foreground=TEXTO,
                     bordercolor=TEAL_BORDE, arrowcolor=TEAL_OSC, padding=6)
    raiz.option_add("*TCombobox*Listbox.font", fuente(13))
    raiz.option_add("*TCombobox*Listbox.selectBackground", TEAL)


# --------------------------------------------------------------------------- #
# Vista de acceso (inicio de sesión / registro)
# --------------------------------------------------------------------------- #
class VistaAcceso(tk.Frame):
    def __init__(self, app):
        super().__init__(app, bg=FONDO)
        self.app = app
        tarjeta = panel(self)
        tarjeta.place(relx=0.5, rely=0.5, anchor="center")
        interior = tk.Frame(tarjeta, bg=BLANCO)
        interior.pack(padx=40, pady=34)

        marca = tk.Frame(interior, bg=BLANCO)
        marca.pack(anchor="w")
        logo = Lienzo(marca, width=48, height=48, bg=BLANCO, highlightthickness=0)
        rect_redondeado(logo, 1, 1, 47, 47, 10, fill=INDIGO, outline=INDIGO)
        dibujar_icono(logo, "avion", 24, 24, BLANCO, 1.4)
        logo.pack(side="left", padx=(0, 12))
        textos = tk.Frame(marca, bg=BLANCO)
        textos.pack(side="left")
        etiqueta(textos, "Viajes Aventura", 24, TEXTO, True).pack(anchor="w")
        etiqueta(textos, "Destinos, paquetes y reservas", 13, GRIS_TEXTO).pack(anchor="w")

        self.selector = Segmentado(interior, ["Iniciar sesión", "Registrarse"], self._cambiar_modo,
                                   estilo="teal", ancho_seg=188, alto=42)
        self.selector.pack(pady=(26, 6))
        self.formulario = tk.Frame(interior, bg=BLANCO, width=380)
        self.formulario.pack(fill="x")
        self.zona_aviso = tk.Frame(interior, bg=BLANCO)
        self.zona_aviso.pack(fill="x", pady=(14, 0))
        self._cambiar_modo(0)

    def _limpiar_formulario(self):
        for hijo in self.formulario.winfo_children():
            hijo.destroy()

    def _cambiar_modo(self, indice):
        self._limpiar_formulario()
        for hijo in self.zona_aviso.winfo_children():
            hijo.destroy()
        if indice == 0:
            self.c_email = campo_con_titulo(self.formulario, "Correo electrónico", "usuario", "teal")
            self.c_pass = campo_con_titulo(self.formulario, "Contraseña", "candado", "teal", oculto=True)
            Boton(self.formulario, "Ingresar", self._ingresar, "teal", ancho=376, alto=44).pack(pady=(20, 0))
            self.c_pass.entry.bind("<Return>", lambda e: self._ingresar())
            self.c_email.entry.focus_set()
        else:
            self.r_nombre = campo_con_titulo(self.formulario, "Nombre completo", "usuario")
            self.r_email = campo_con_titulo(self.formulario, "Correo electrónico", "correo")
            self.r_pass = campo_con_titulo(self.formulario, "Contraseña (8 a 64, con letras y números)",
                                           "candado", oculto=True)
            self.r_pass2 = campo_con_titulo(self.formulario, "Repetir contraseña", "candado", oculto=True)
            Boton(self.formulario, "Crear cuenta", self._registrar, "indigo", ancho=376, alto=44).pack(pady=(20, 0))
            self.r_pass2.entry.bind("<Return>", lambda e: self._registrar())
            self.r_nombre.entry.focus_set()

    def _aviso(self, tipo, titulo, texto):
        for hijo in self.zona_aviso.winfo_children():
            hijo.destroy()
        Aviso(self.zona_aviso, tipo, titulo, texto, ancho=376, bg=BLANCO).pack()

    def _ingresar(self):
        try:
            usuario = self.app.auth.iniciar_sesion(self.c_email.get(), self.c_pass.get())
        except AccesoBloqueadoError:
            self._aviso("error", "Acceso bloqueado", "Se superó el máximo de intentos. La aplicación se cerrará.")
            self.after(3000, self.app.salir)
            return
        except sqlite3.Error:
            self._aviso("error", "Error", "No fue posible consultar la base de datos.")
            return
        if usuario is None:
            self.c_pass.set("")
            self._aviso("error", "Credenciales inválidas",
                        f"Intentos restantes: {self.app.auth.intentos_restantes}")
            return
        self.app.iniciar_sesion(usuario)

    def _registrar(self):
        if self.r_pass.get() != self.r_pass2.get():
            self._aviso("error", "Revisa la contraseña", "Las contraseñas no coinciden.")
            return
        try:
            cliente = self.app.auth.registrar_cliente(self.r_nombre.get(), self.r_email.get(), self.r_pass.get())
        except ValueError as error:
            self._aviso("error", "No se pudo registrar", str(error))
            return
        except sqlite3.Error:
            self._aviso("error", "Error", "No fue posible guardar en la base de datos.")
            return
        self.selector.activo = 0
        self.selector._dibujar()
        self._cambiar_modo(0)
        self.c_email.set(cliente.email)
        self._aviso("ok", "Cuenta creada", f"Bienvenido/a, {cliente.nombre}. Ya puedes ingresar.")


# --------------------------------------------------------------------------- #
# Vista principal
# --------------------------------------------------------------------------- #
class VistaPrincipal(tk.Frame):
    # Pestaña -> acciones del menú que la habilitan (None = siempre visible).
    # Las acciones vienen de usuario.obtener_menu(): el polimorfismo decide las pestañas.
    PESTANAS = [
        ("Inicio", None),
        ("Destinos", {"registrar_destino", "listar_destinos", "modificar_destino", "eliminar_destino"}),
        ("Paquetes", {"crear_paquete", "paquetes_disponibles", "reservar_paquete"}),
        ("Reservas", {"listar_reservas"}),
        ("Mis reservas", {"historial", "cancelar_reserva"}),
    ]

    def __init__(self, app):
        super().__init__(app, bg=FONDO)
        self.app = app
        acciones = {clave for _, clave in app.usuario.obtener_menu()}
        self.pestanas = [n for n, req in self.PESTANAS if req is None or req & acciones]
        self.acciones = acciones

        cabecera = tk.Frame(self, bg=BLANCO, height=74)
        cabecera.pack(fill="x")
        cabecera.pack_propagate(False)
        tk.Frame(self, bg=GRIS_BORDE, height=1).pack(fill="x")
        marca = tk.Frame(cabecera, bg=BLANCO)
        marca.pack(side="left", padx=24)
        logo = Lienzo(marca, width=40, height=40, bg=BLANCO, highlightthickness=0)
        rect_redondeado(logo, 1, 1, 39, 39, 9, fill=INDIGO, outline=INDIGO)
        dibujar_icono(logo, "avion", 20, 20, BLANCO, 1.15)
        logo.pack(side="left", padx=(0, 10), pady=17)
        etiqueta(marca, "Viajes Aventura", 19, TEXTO, True).pack(side="left")

        derecha = tk.Frame(cabecera, bg=BLANCO)
        derecha.pack(side="right", padx=24)
        Boton(derecha, "Cerrar sesión", self.app.cerrar_sesion, "suave_gris", ancho=130, alto=38).pack(side="right")
        rol = "Administrador" if app.usuario.es_admin() else "Cliente"
        info = tk.Frame(derecha, bg=BLANCO)
        info.pack(side="right", padx=16)
        etiqueta(info, app.usuario.nombre, 14, TEXTO, True).pack(anchor="e")
        etiqueta(info, rol, 12, TEAL_OSC if not app.usuario.es_admin() else INDIGO).pack(anchor="e")

        self.navegacion = Segmentado(cabecera, self.pestanas, self.mostrar, "indigo", ancho_seg=118, alto=42)
        self.navegacion.place(relx=0.5, rely=0.5, anchor="center")

        self.zona_aviso = tk.Frame(self, bg=FONDO)
        self.zona_aviso.pack(fill="x", padx=24)
        self.contenido = tk.Frame(self, bg=FONDO)
        self.contenido.pack(fill="both", expand=True)
        self._temporizador = None
        self.mostrar(0)

    def mostrar(self, indice):
        for hijo in self.contenido.winfo_children():
            hijo.destroy()
        nombre = self.pestanas[indice]
        clase = {"Inicio": PestanaInicio, "Destinos": PestanaDestinos, "Paquetes": PestanaPaquetes,
                 "Reservas": PestanaReservas, "Mis reservas": PestanaMisReservas}[nombre]
        clase(self.contenido, self).pack(fill="both", expand=True)

    def ir_a(self, nombre):
        """Cambia de pestaña desde un botón o enlace interno."""
        if nombre in self.pestanas:
            indice = self.pestanas.index(nombre)
            self.navegacion.activo = indice
            self.navegacion._dibujar()
            self.mostrar(indice)

    def aviso(self, tipo, titulo, texto):
        for hijo in self.zona_aviso.winfo_children():
            hijo.destroy()
        Aviso(self.zona_aviso, tipo, titulo, texto, ancho=620).pack(anchor="w", pady=(14, 0))
        if self._temporizador:
            self.after_cancel(self._temporizador)
        self._temporizador = self.after(5000, self._ocultar_aviso)

    def _ocultar_aviso(self):
        self._temporizador = None
        for hijo in self.zona_aviso.winfo_children():
            hijo.destroy()

    def ejecutar(self, accion, mensaje_ok=None):
        """Ejecuta una acción mostrando solo mensajes controlados (RNF-07)."""
        try:
            resultado = accion()
        except ValueError as error:
            self.aviso("error", "No se pudo completar", str(error))
            return None
        except sqlite3.Error:
            self.aviso("error", "Error de datos", "No fue posible completar la operación en la base de datos.")
            return None
        if mensaje_ok:
            self.aviso("ok", mensaje_ok[0], mensaje_ok[1] if len(mensaje_ok) > 1 else "")
        return resultado if resultado is not None else True


class Pestana(tk.Frame):
    def __init__(self, padre, vista: VistaPrincipal):
        super().__init__(padre, bg=FONDO)
        self.vista, self.app = vista, vista.app
        self.construir()

    def construir(self):
        raise NotImplementedError

    def encabezado(self, padre, titulo, subtitulo):
        etiqueta(padre, titulo, 22, TEXTO, True).pack(anchor="w")
        etiqueta(padre, subtitulo, 13, GRIS_TEXTO).pack(anchor="w", pady=(0, 12))

    @staticmethod
    def id_seleccionado(tabla):
        seleccion = tabla.selection()
        return int(tabla.item(seleccion[0], "values")[0]) if seleccion else None


class PestanaInicio(Pestana):
    def construir(self):
        cuerpo = tk.Frame(self, bg=FONDO)
        cuerpo.pack(fill="both", expand=True, padx=28, pady=18)
        es_admin = self.app.usuario.es_admin()

        cabecera = tk.Frame(cuerpo, bg=FONDO)
        cabecera.pack(fill="x")
        textos = tk.Frame(cabecera, bg=FONDO)
        textos.pack(side="left")
        primer_nombre = self.app.usuario.nombre.split()[0]
        etiqueta(textos, f"Hola, {primer_nombre}", 24, TEXTO, True).pack(anchor="w")
        etiqueta(textos, "Panel de administración" if es_admin else "Tu resumen de viajes", 13,
                 GRIS_TEXTO).pack(anchor="w")
        fecha = tk.Frame(cabecera, bg=INDIGO_SUAVE, highlightthickness=1, highlightbackground=INDIGO_BORDE)
        fecha.pack(side="right", anchor="n", pady=4)
        cv = Lienzo(fecha, width=30, height=30, bg=INDIGO_SUAVE, highlightthickness=0)
        cv.pack(side="left", padx=(8, 0), pady=6)
        rect_redondeado(cv, 1, 1, 29, 29, 6, fill=INDIGO, outline=INDIGO)
        dibujar_icono(cv, "calendario", 15, 16, BLANCO, 0.85)
        etiqueta(fecha, f"{date.today():%d-%m-%Y}", 14, INDIGO).pack(side="left", padx=(8, 12))

        # --- tarjetas de resumen, repartidas en columnas iguales ---------------
        if es_admin:
            reservas = self.app.reservas.listar_todas()
            confirmadas = [r for r in reservas if r["estado"] == "CONFIRMADA"]
            datos = [("pin", len(self.app.destinos.listar()), "Destinos registrados", "teal_suave"),
                     ("maleta", len(self.app.paquetes.listar_todos()), "Paquetes creados", "indigo_suave"),
                     ("ticket", len(confirmadas), "Reservas confirmadas", "teal_solido"),
                     ("dinero", formatear_monto(sum(r["monto_total"] for r in confirmadas)), "Ventas confirmadas",
                      "indigo_solido")]
        else:
            reservas = self.app.reservas.historial_cliente(self.app.usuario.id_usuario)
            confirmadas = [r for r in reservas if r["estado"] == "CONFIRMADA"]
            futuras = sorted(r["fecha_inicio"] for r in confirmadas if r["fecha_inicio"] >= date.today().isoformat())
            proximo = date.fromisoformat(futuras[0]).strftime("%d-%m-%Y") if futuras else "Sin viajes"
            datos = [("maleta", len(self.app.paquetes.listar_disponibles()), "Paquetes disponibles", "teal_suave"),
                     ("ticket", len(confirmadas), "Mis reservas activas", "indigo_suave"),
                     ("calendario", proximo, "Próximo viaje", "teal_solido"),
                     ("dinero", formatear_monto(sum(r["monto_total"] for r in confirmadas)), "Total reservado",
                      "indigo_solido")]
        fila = tk.Frame(cuerpo, bg=FONDO)
        fila.pack(fill="x", pady=(18, 18))
        for col, (icono, valor, leyenda, estilo) in enumerate(datos):
            fila.columnconfigure(col, weight=1, uniform="tarjetas")
            TarjetaResumen(fila, icono, valor, leyenda, estilo).grid(
                row=0, column=col, sticky="ew", padx=(0 if col == 0 else 8, 0 if col == len(datos) - 1 else 8))

        # --- dos paneles del mismo ancho ---------------------------------------
        inferior = tk.Frame(cuerpo, bg=FONDO)
        inferior.pack(fill="both", expand=True)
        inferior.columnconfigure(0, weight=1, uniform="paneles")
        inferior.columnconfigure(1, weight=1, uniform="paneles")
        inferior.rowconfigure(0, weight=1)

        izquierda = panel(inferior)
        izquierda.grid(row=0, column=0, sticky="nsew", padx=(0, 9))
        titulo = tk.Frame(izquierda, bg=BLANCO)
        titulo.pack(fill="x", padx=20, pady=(16, 0))
        etiqueta(titulo, "Ocupación de paquetes", 16, TEXTO, True, bg=BLANCO).pack(side="left")
        etiqueta(titulo, "cupos reservados", 12, GRIS_TEXTO, bg=BLANCO).pack(side="right")
        barras = tk.Frame(izquierda, bg=BLANCO)
        barras.pack(expand=True, pady=(4, 10))
        paquetes = (self.app.paquetes.listar_todos() if es_admin else self.app.paquetes.listar_disponibles())[:4]
        if not paquetes:
            etiqueta(barras, "Aún no hay paquetes.", 14, GRIS_TEXTO, bg=BLANCO).pack(pady=60)
        for i, p in enumerate(paquetes):
            ocupacion = 100 * p.cupos_reservados / p.cupos_totales
            BarraOcupacion(barras, ocupacion, p.nombre, "indigo" if i % 2 == 0 else "teal").pack(side="left", padx=4)

        derecha = tk.Frame(inferior, bg=FONDO)
        derecha.grid(row=0, column=1, sticky="nsew", padx=(9, 0))
        caja = panel(derecha)
        caja.pack(fill="both", expand=True)
        titulo = tk.Frame(caja, bg=BLANCO)
        titulo.pack(fill="x", padx=20, pady=(16, 10))
        etiqueta(titulo, "Últimas reservas", 16, TEXTO, True, bg=BLANCO).pack(side="left")
        destino = "Reservas" if es_admin else "Mis reservas"
        if destino in self.vista.pestanas:
            enlace = etiqueta(titulo, "Ver todas  ›", 13, INDIGO, bg=BLANCO, cursor="hand2")
            enlace.pack(side="right")
            enlace.bind("<Button-1>", lambda e: self.vista.ir_a(destino))
        contenedor = tk.Frame(caja, bg=BLANCO)
        contenedor.pack(fill="both", expand=True, padx=16, pady=(0, 16))
        marco, tabla = crear_tabla(contenedor, [("paquete", "Paquete", 170, "w"), ("personas", "Pers.", 60, "center"),
                                                ("monto", "Monto", 110, "e"), ("estado", "Estado", 120, "center")],
                                   alto=4)
        marco.pack(fill="both", expand=True)
        for columna in ("personas", "monto", "estado"):
            tabla.column(columna, stretch=False)
        for r in reservas[:5]:
            tabla.insert("", "end", tags=(r["estado"].lower(),), values=(
                r["paquete"], r["cantidad_personas"], formatear_monto(r["monto_total"]), r["estado"]))
        mostrar_vacio(tabla, "Todavía no hay reservas.")

        # --- llamada a la acción -------------------------------------------------
        accion = tk.Frame(cuerpo, bg=TEAL_SUAVE, highlightthickness=1, highlightbackground=TEAL_BORDE)
        accion.pack(fill="x", pady=(18, 0))
        bloque = Lienzo(accion, width=64, height=64, bg=TEAL, highlightthickness=0)
        bloque.pack(side="left")
        dibujar_icono(bloque, "candado" if es_admin else "avion", 32, 33, BLANCO, 1.3)
        textos = tk.Frame(accion, bg=TEAL_SUAVE)
        textos.pack(side="left", padx=16)
        if es_admin:
            titulo_txt, texto_txt, boton_txt, ir = ("Acceso protegido con bcrypt",
                                                    "Crea paquetes combinando destinos: el costo se calcula solo.",
                                                    "Crear paquete", "Paquetes")
        else:
            titulo_txt, texto_txt, boton_txt, ir = ("¿Listo para tu próximo viaje?",
                                                    "Elige un paquete y verás el total antes de confirmar.",
                                                    "Ver paquetes", "Paquetes")
        etiqueta(textos, titulo_txt, 15, TEAL_OSC, True).pack(anchor="w")
        etiqueta(textos, texto_txt, 13, TEAL_OSC).pack(anchor="w")
        Boton(accion, boton_txt, lambda: self.vista.ir_a(ir), "teal", ancho=150, alto=40, bg=TEAL_SUAVE).pack(
            side="right", padx=14)


class PestanaDestinos(Pestana):
    def construir(self):
        self.actual = None
        izquierda = tk.Frame(self, bg=FONDO)
        izquierda.pack(side="left", fill="both", expand=True, padx=(24, 12), pady=16)
        self.encabezado(izquierda, "Destinos", "Registra, modifica o elimina los destinos turísticos.")
        self.buscador = CampoIcono(izquierda, "buscar", "indigo", marcador="Buscar por nombre o país")
        self.buscador.pack(fill="x", pady=(0, 12))
        self.buscador.entry.bind("<KeyRelease>", lambda e: self.cargar())
        marco, self.tabla = crear_tabla(izquierda, [("id", "ID", 50, "center"), ("nombre", "Nombre", 220, "w"),
                                                    ("pais", "País", 130, "w"), ("costo", "Costo base", 130, "e")])
        marco.pack(fill="both", expand=True)
        self.tabla.bind("<<TreeviewSelect>>", self.seleccionar)

        derecha = panel(self, width=380)
        derecha.pack(side="right", fill="y", padx=(12, 24), pady=16)
        derecha.pack_propagate(False)
        form = tk.Frame(derecha, bg=BLANCO)
        form.pack(fill="both", expand=True, padx=22, pady=18)
        self.titulo_form = etiqueta(form, "Nuevo destino", 17, TEXTO, True)
        self.titulo_form.pack(anchor="w")
        self.f_nombre = campo_con_titulo(form, "Nombre", "pin", "teal")
        self.f_pais = campo_con_titulo(form, "País", "avion", "teal")
        self.f_desc = campo_con_titulo(form, "Descripción", "estrella", "teal")
        self.f_costo = campo_con_titulo(form, "Costo base por persona (CLP)", "dinero", "teal")
        botones = tk.Frame(form, bg=BLANCO)
        botones.pack(fill="x", pady=(24, 0))
        Boton(botones, "Nuevo", self.limpiar, "suave_gris", ancho=100).pack(side="left")
        Boton(botones, "Guardar", self.guardar, "teal", ancho=110).pack(side="left", padx=8)
        Boton(botones, "Eliminar", self.eliminar, "suave_indigo", ancho=100).pack(side="left")
        self.cargar()

    def cargar(self):
        filtro = self.buscador.get().strip().lower()
        self.tabla.delete(*self.tabla.get_children())
        for i, d in enumerate(self.app.destinos.listar()):
            if filtro and filtro not in d.nombre.lower() and filtro not in d.pais.lower():
                continue
            self.tabla.insert("", "end", values=(d.id_destino, d.nombre, d.pais, formatear_monto(d.costo_base)),
                              tags=("par",) if i % 2 else ())
        mostrar_vacio(self.tabla, "No hay destinos que coincidan." if filtro else "Aún no hay destinos registrados.")

    def seleccionar(self, _=None):
        id_destino = self.id_seleccionado(self.tabla)
        if id_destino is None:
            return
        self.actual = self.app.destinos.buscar_por_id(id_destino)
        self.titulo_form.configure(text=f"Editar destino #{id_destino}")
        self.f_nombre.set(self.actual.nombre)
        self.f_pais.set(self.actual.pais)
        self.f_desc.set(self.actual.descripcion)
        self.f_costo.set(f"{self.actual.costo_base:.0f}")

    def limpiar(self):
        self.actual = None
        self.titulo_form.configure(text="Nuevo destino")
        for campo in (self.f_nombre, self.f_pais, self.f_desc, self.f_costo):
            campo.set("")
        self.tabla.selection_remove(*self.tabla.selection())

    def guardar(self):
        def accion():
            if self.actual is None:
                destino = Destino(self.f_nombre.get(), self.f_pais.get(), self.f_desc.get(), self.f_costo.get())
                self.app.destinos.registrar(destino)
                return destino
            self.actual.nombre = self.f_nombre.get()
            self.actual.pais = self.f_pais.get()
            self.actual.descripcion = self.f_desc.get()
            self.actual.costo_base = self.f_costo.get()
            self.app.destinos.modificar(self.actual)
            return self.actual
        destino = self.vista.ejecutar(accion)
        if destino:
            self.vista.aviso("ok", "Destino guardado", f"{destino.nombre} ({destino.pais}) quedó registrado.")
            self.limpiar()
            self.cargar()

    def eliminar(self):
        if self.actual is None:
            self.vista.aviso("info", "Selecciona un destino", "Elige un destino de la tabla para eliminarlo.")
            return
        if not confirmar(self, "Eliminar destino", f"Se eliminará '{self.actual.nombre}'. "
                                                    "Esta acción no se puede deshacer.", "Eliminar", peligro=True):
            return
        nombre = self.actual.nombre
        if self.vista.ejecutar(lambda: self.app.destinos.eliminar(self.actual.id_destino)):
            self.vista.aviso("ok", "Destino eliminado", f"{nombre} fue eliminado.")
            self.limpiar()
            self.cargar()


class PestanaPaquetes(Pestana):
    def construir(self):
        self.es_admin = "crear_paquete" in self.vista.acciones
        izquierda = tk.Frame(self, bg=FONDO)
        izquierda.pack(side="left", fill="both", expand=True, padx=(24, 12), pady=16)
        if self.es_admin:
            self.encabezado(izquierda, "Paquetes turísticos", "Combina destinos; el costo se calcula automáticamente.")
        else:
            self.encabezado(izquierda, "Paquetes disponibles", "Con cupos y fecha de salida futura.")
        marco, self.tabla = crear_tabla(izquierda, [
            ("id", "ID", 44, "center"), ("nombre", "Paquete", 170, "w"), ("inicio", "Sale", 96, "center"),
            ("fin", "Regresa", 96, "center"), ("cupos", "Cupos", 70, "center"), ("costo", "Por persona", 110, "e")])
        marco.pack(fill="both", expand=True)
        self.tabla.bind("<<TreeviewSelect>>", self.seleccionar)

        self.derecha = panel(self, width=410)
        self.derecha.pack(side="right", fill="y", padx=(12, 24), pady=16)
        self.derecha.pack_propagate(False)
        self.form = tk.Frame(self.derecha, bg=BLANCO)
        self.form.pack(fill="both", expand=True, padx=22, pady=16)
        if self.es_admin:
            self._construir_editor()
        else:
            self._construir_reserva()
        self.cargar()

    # --- datos -------------------------------------------------------------- #
    def cargar(self):
        self.tabla.delete(*self.tabla.get_children())
        paquetes = self.app.paquetes.listar_todos() if self.es_admin else self.app.paquetes.listar_disponibles()
        for i, p in enumerate(paquetes):
            self.tabla.insert("", "end", tags=("par",) if i % 2 else (), values=(
                p.id_paquete, p.nombre, f"{p.fecha_inicio:%d-%m-%Y}", f"{p.fecha_fin:%d-%m-%Y}",
                f"{p.cupos_disponibles}/{p.cupos_totales}", formatear_monto(p.calcular_costo())))
        mostrar_vacio(self.tabla, "Aún no hay paquetes creados." if self.es_admin
                      else "No hay paquetes disponibles por ahora.")

    def seleccionar(self, _=None):
        id_paquete = self.id_seleccionado(self.tabla)
        if id_paquete is None:
            return
        paquete = self.app.paquetes.buscar_por_id(id_paquete)
        if self.es_admin:
            self._cargar_en_editor(paquete)
        else:
            self._mostrar_para_reservar(paquete)

    # --- administrador -------------------------------------------------------- #
    def _construir_editor(self):
        self.actual = None
        self.seleccion_destinos: list[Destino] = []
        self.titulo_form = etiqueta(self.form, "Nuevo paquete", 17, TEXTO, True)
        self.titulo_form.pack(anchor="w")
        self.f_nombre = campo_con_titulo(self.form, "Nombre del paquete", "maleta")
        fechas = tk.Frame(self.form, bg=BLANCO)
        fechas.pack(fill="x")
        fechas.columnconfigure(0, weight=1, uniform="fechas")
        fechas.columnconfigure(1, weight=1, uniform="fechas")
        col1, col2 = tk.Frame(fechas, bg=BLANCO), tk.Frame(fechas, bg=BLANCO)
        col1.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        col2.grid(row=0, column=1, sticky="ew", padx=(6, 0))
        self.f_inicio = campo_con_titulo(col1, "Fecha de salida", "calendario", marcador="AAAA-MM-DD",
                                         al_click_icono=lambda: self._elegir_fecha(self.f_inicio))
        self.f_fin = campo_con_titulo(col2, "Fecha de regreso", "calendario", marcador="AAAA-MM-DD",
                                      al_click_icono=lambda: self._elegir_fecha(self.f_fin))
        self.f_cupos = campo_con_titulo(self.form, "Cupos totales", "usuario")

        etiqueta(self.form, "Destinos del paquete", 12, GRIS_TEXTO).pack(anchor="w", pady=(10, 3))
        fila = tk.Frame(self.form, bg=BLANCO)
        fila.pack(fill="x")
        self.combo = ttk.Combobox(fila, state="readonly", style="VA.TCombobox", font=fuente(13))
        self.combo.pack(side="left", fill="x", expand=True)
        Boton(fila, "Agregar", self._agregar_destino, "suave_teal", ancho=92, alto=36).pack(side="left", padx=(8, 0))
        self.zona_chips = tk.Frame(self.form, bg=BLANCO)
        self.zona_chips.pack(fill="x", pady=(8, 0))
        self.lbl_costo = etiqueta(self.form, "", 16, TEAL_OSC, True)
        self.lbl_costo.pack(anchor="w", pady=(8, 0))
        botones = tk.Frame(self.form, bg=BLANCO)
        botones.pack(fill="x", side="bottom")
        Boton(botones, "Nuevo", self._limpiar_editor, "suave_gris", ancho=100).pack(side="left")
        Boton(botones, "Guardar", self._guardar_paquete, "indigo", ancho=120).pack(side="left", padx=8)
        Boton(botones, "Eliminar", self._eliminar_paquete, "suave_indigo", ancho=100).pack(side="left")
        self._destinos = {f"[{d.id_destino}] {d.nombre} ({d.pais})": d for d in self.app.destinos.listar()}
        self.combo["values"] = list(self._destinos)
        self._pintar_chips()

    def _elegir_fecha(self, campo):
        try:
            inicial = Validador.validar_fecha(campo.get())
        except ValueError:
            inicial = None
        CalendarioPopup(campo, lambda f: campo.set(f.isoformat()), inicial)

    def _agregar_destino(self):
        destino = self._destinos.get(self.combo.get())
        if destino is None:
            self.vista.aviso("info", "Elige un destino", "Selecciona un destino de la lista para agregarlo.")
            return
        if any(d.id_destino == destino.id_destino for d in self.seleccion_destinos):
            self.vista.aviso("error", "Destino repetido", f"{destino.nombre} ya está en el paquete.")
            return
        self.seleccion_destinos.append(destino)
        self._pintar_chips()

    def _quitar_destino(self, id_destino):
        self.seleccion_destinos = [d for d in self.seleccion_destinos if d.id_destino != id_destino]
        self._pintar_chips()

    def _pintar_chips(self):
        for hijo in self.zona_chips.winfo_children():
            hijo.destroy()
        fila = None
        for i, d in enumerate(self.seleccion_destinos):
            if i % 2 == 0:
                fila = tk.Frame(self.zona_chips, bg=BLANCO)
                fila.pack(anchor="w", pady=3)
            Chip(fila, d.nombre.replace(" ", ""), "indigo" if i % 2 == 0 else "teal",
                 al_quitar=lambda x=d.id_destino: self._quitar_destino(x)).pack(side="left", padx=(0, 8))
        total = sum(d.costo_base for d in self.seleccion_destinos)
        self.lbl_costo.configure(text=f"Costo por persona: {formatear_monto(total)}")

    def _cargar_en_editor(self, paquete):
        self.actual = paquete
        self.titulo_form.configure(text=f"Editar paquete #{paquete.id_paquete}")
        self.f_nombre.set(paquete.nombre)
        self.f_inicio.set(paquete.fecha_inicio.isoformat())
        self.f_fin.set(paquete.fecha_fin.isoformat())
        self.f_cupos.set(paquete.cupos_totales)
        self.seleccion_destinos = paquete.destinos
        self._pintar_chips()

    def _limpiar_editor(self):
        self.actual = None
        self.titulo_form.configure(text="Nuevo paquete")
        for campo in (self.f_nombre, self.f_inicio, self.f_fin, self.f_cupos):
            campo.set("")
        self.seleccion_destinos = []
        self._pintar_chips()
        self.tabla.selection_remove(*self.tabla.selection())

    def _guardar_paquete(self):
        def accion():
            inicio = Validador.validar_fecha(self.f_inicio.get(), "fecha de inicio")
            fin = Validador.validar_fecha(self.f_fin.get(), "fecha de término")
            if self.actual is None:
                paquete = PaqueteTuristico(self.f_nombre.get(), inicio, fin, self.f_cupos.get(),
                                           destinos=self.seleccion_destinos)
                self.app.paquetes.crear(paquete)
                return paquete
            paquete = self.app.paquetes.buscar_por_id(self.actual.id_paquete)
            paquete.nombre = self.f_nombre.get()
            paquete.definir_fechas(inicio, fin)
            paquete.cambiar_cupos_totales(self.f_cupos.get())
            paquete.limpiar_destinos()
            for destino in self.seleccion_destinos:
                paquete.agregar_destino(destino)
            self.app.paquetes.modificar(paquete)
            return paquete
        paquete = self.vista.ejecutar(accion)
        if paquete:
            self.vista.aviso("ok", "Paquete guardado",
                             f"{paquete.nombre}: {formatear_monto(paquete.calcular_costo())} por persona.")
            self._limpiar_editor()
            self.cargar()

    def _eliminar_paquete(self):
        if self.actual is None:
            self.vista.aviso("info", "Selecciona un paquete", "Elige un paquete de la tabla para eliminarlo.")
            return
        if not confirmar(self, "Eliminar paquete", f"Se eliminará '{self.actual.nombre}'. "
                                                    "Esta acción no se puede deshacer.", "Eliminar", peligro=True):
            return
        nombre = self.actual.nombre
        if self.vista.ejecutar(lambda: self.app.paquetes.eliminar(self.actual.id_paquete)):
            self.vista.aviso("ok", "Paquete eliminado", f"{nombre} fue eliminado.")
            self._limpiar_editor()
            self.cargar()

    # --- cliente --------------------------------------------------------------- #
    def _construir_reserva(self):
        self.paquete = None
        etiqueta(self.form, "Reservar paquete", 17, TEXTO, True).pack(anchor="w")
        self.lbl_nombre = etiqueta(self.form, "Selecciona un paquete de la tabla.", 15, INDIGO, True,
                                   wraplength=360, justify="left")
        self.lbl_nombre.pack(anchor="w", pady=(12, 2))
        self.lbl_fechas = etiqueta(self.form, "", 13, GRIS_TEXTO)
        self.lbl_fechas.pack(anchor="w")
        self.zona_chips = tk.Frame(self.form, bg=BLANCO)
        self.zona_chips.pack(fill="x", pady=(10, 0))
        self.barra = Lienzo(self.form, width=360, height=46, bg=BLANCO, highlightthickness=0)
        self.barra.pack(anchor="w", pady=(10, 0))
        self.lbl_costo = etiqueta(self.form, "", 13, TEXTO)
        self.lbl_costo.pack(anchor="w", pady=(6, 0))
        etiqueta(self.form, "Cantidad de personas", 12, GRIS_TEXTO).pack(anchor="w", pady=(14, 3))
        self.cantidad = ttk.Spinbox(self.form, from_=1, to=50, width=8, style="VA.TSpinbox", font=fuente(14),
                                    command=self._actualizar_total)
        self.cantidad.set(1)
        self.cantidad.pack(anchor="w")
        self.cantidad.bind("<KeyRelease>", lambda e: self._actualizar_total())
        self.lbl_total = etiqueta(self.form, "", 20, TEAL_OSC, True)
        self.lbl_total.pack(anchor="w", pady=(14, 0))
        Boton(self.form, "Reservar", self._reservar, "teal", ancho=362, alto=46).pack(side="bottom", anchor="w")

    def _mostrar_para_reservar(self, paquete):
        self.paquete = paquete
        self.lbl_nombre.configure(text=paquete.nombre)
        self.lbl_fechas.configure(text=f"Sale {paquete.fecha_inicio:%d-%m-%Y} · regresa {paquete.fecha_fin:%d-%m-%Y}")
        for hijo in self.zona_chips.winfo_children():
            hijo.destroy()
        fila = None
        for i, d in enumerate(paquete.destinos):
            if i % 2 == 0:
                fila = tk.Frame(self.zona_chips, bg=BLANCO)
                fila.pack(anchor="w", pady=3)
            Chip(fila, d.nombre.replace(" ", ""), "indigo" if i % 2 == 0 else "teal").pack(side="left", padx=(0, 8))
        cv = self.barra
        cv.delete("all")
        ocupados = paquete.cupos_reservados / paquete.cupos_totales
        rect_redondeado(cv, 2, 8, 358, 22, 4, fill=TEAL_SUAVE, outline=TEAL_BORDE)
        if ocupados > 0:
            rect_redondeado(cv, 2, 8, 2 + 356 * ocupados, 22, 4, fill=TEAL, outline=TEAL)
        cv.create_text(2, 38, anchor="w", fill=TEAL_OSC, font=fuente(12),
                       text=f"{paquete.cupos_disponibles} de {paquete.cupos_totales} cupos disponibles")
        self.lbl_costo.configure(text=f"Costo por persona: {formatear_monto(paquete.calcular_costo())}")
        self._actualizar_total()

    def _actualizar_total(self):
        if not self.paquete:
            return
        try:
            cantidad = Validador.validar_entero_positivo(self.cantidad.get(), "cantidad", 50)
            self.lbl_total.configure(text=f"Total: {formatear_monto(self.paquete.calcular_costo() * cantidad)}")
        except ValueError:
            self.lbl_total.configure(text="Total: —")

    def _reservar(self):
        if not self.paquete:
            self.vista.aviso("info", "Selecciona un paquete", "Elige un paquete de la tabla para reservar.")
            return

        def accion():
            cantidad = Validador.validar_entero_positivo(self.cantidad.get(), "cantidad de personas", 50)
            paquete = self.app.paquetes.buscar_por_id(self.paquete.id_paquete)  # datos frescos
            if not paquete.esta_disponible(cantidad):
                raise ValueError(f"Sin disponibilidad: quedan {paquete.cupos_disponibles} cupos.")
            total = formatear_monto(paquete.calcular_costo() * cantidad)
            if not confirmar(self, "Confirmar reserva",
                             f"{paquete.nombre} · {cantidad} persona(s)\nTotal a pagar: {total}", "Reservar"):
                return False
            return self.app.reservas.crear_reserva(self.app.usuario, paquete, cantidad)
        reserva = self.vista.ejecutar(accion)
        if reserva and reserva is not True:
            self.vista.aviso("ok", f"Reserva N° {reserva.id_reserva} confirmada",
                             f"{reserva.paquete.nombre} · {reserva.cantidad_personas} persona(s) · "
                             f"{formatear_monto(reserva.monto_total)}")
            self.cargar()
            self._mostrar_para_reservar(self.app.paquetes.buscar_por_id(reserva.paquete.id_paquete))


class PestanaReservas(Pestana):
    FILTROS = ["Todas", "Confirmadas", "Canceladas"]

    def construir(self):
        cuerpo = tk.Frame(self, bg=FONDO)
        cuerpo.pack(fill="both", expand=True, padx=24, pady=16)
        fila = tk.Frame(cuerpo, bg=FONDO)
        fila.pack(fill="x")
        textos = tk.Frame(fila, bg=FONDO)
        textos.pack(side="left")
        self.encabezado(textos, "Todas las reservas", "Vista del administrador, de la más reciente a la más antigua.")
        Segmentado(fila, self.FILTROS, lambda i: self.cargar(), "teal", ancho_seg=118, bg=FONDO).pack(
            side="right", anchor="n", pady=(6, 0))
        self.filtro = fila.winfo_children()[-1]
        marco, self.tabla = crear_tabla(cuerpo, [
            ("id", "N°", 50, "center"), ("fecha", "Fecha", 150, "center"), ("cliente", "Cliente", 170, "w"),
            ("email", "Correo", 200, "w"), ("paquete", "Paquete", 170, "w"), ("personas", "Personas", 80, "center"),
            ("monto", "Monto", 110, "e"), ("estado", "Estado", 110, "center")], alto=14)
        marco.pack(fill="both", expand=True)
        self.resumen = etiqueta(cuerpo, "", 13, TEXTO)
        self.resumen.pack(anchor="e", pady=(12, 0))
        self.cargar()

    def cargar(self):
        estado = {1: "CONFIRMADA", 2: "CANCELADA"}.get(self.filtro.activo)
        self.tabla.delete(*self.tabla.get_children())
        total, personas, filas = 0, 0, 0
        for r in self.app.reservas.listar_todas():
            if estado and r["estado"] != estado:
                continue
            filas += 1
            if r["estado"] == "CONFIRMADA":
                total += r["monto_total"]
                personas += r["cantidad_personas"]
            self.tabla.insert("", "end", tags=(r["estado"].lower(),), values=(
                r["id_reserva"], r["fecha_reserva"], r["cliente"], r["email"], r["paquete"],
                r["cantidad_personas"], formatear_monto(r["monto_total"]), r["estado"]))
        mostrar_vacio(self.tabla, "No hay reservas en esta vista.")
        self.resumen.configure(text=f"{filas} reserva(s) · {personas} pasajero(s) confirmados · "
                                    f"ventas confirmadas: {formatear_monto(total)}")


class PestanaMisReservas(Pestana):
    def construir(self):
        cuerpo = tk.Frame(self, bg=FONDO)
        cuerpo.pack(fill="both", expand=True, padx=24, pady=16)
        self.encabezado(cuerpo, "Mis reservas", "Historial de tus reservas. Puedes cancelar las de viajes futuros.")
        marco, self.tabla = crear_tabla(cuerpo, [
            ("id", "N°", 50, "center"), ("fecha", "Reservada el", 160, "center"), ("paquete", "Paquete", 220, "w"),
            ("sale", "Sale", 110, "center"), ("personas", "Personas", 90, "center"), ("monto", "Monto", 120, "e"),
            ("estado", "Estado", 120, "center")], alto=13)
        marco.pack(fill="both", expand=True)
        Boton(cuerpo, "Cancelar reserva seleccionada", self.cancelar, "suave_indigo", ancho=260, alto=40,
              bg=FONDO).pack(anchor="e", pady=(14, 0))
        self.cargar()

    def cargar(self):
        self.tabla.delete(*self.tabla.get_children())
        for r in self.app.reservas.historial_cliente(self.app.usuario.id_usuario):
            self.tabla.insert("", "end", tags=(r["estado"].lower(),), values=(
                r["id_reserva"], r["fecha_reserva"], r["paquete"], r["fecha_inicio"], r["cantidad_personas"],
                formatear_monto(r["monto_total"]), r["estado"]))
        mostrar_vacio(self.tabla, "Aún no tienes reservas. Reserva desde la pestaña Paquetes.")

    def cancelar(self):
        id_reserva = self.id_seleccionado(self.tabla)
        if id_reserva is None:
            self.vista.aviso("info", "Selecciona una reserva", "Elige una reserva de la tabla para cancelarla.")
            return
        if not confirmar(self, "Cancelar reserva", f"La reserva N° {id_reserva} quedará cancelada y se "
                                                   "liberarán sus cupos.", "Cancelar reserva", peligro=True):
            return
        if self.vista.ejecutar(lambda: self.app.reservas.cancelar(id_reserva, self.app.usuario),
                               ("Reserva cancelada", f"La reserva N° {id_reserva} fue cancelada y los cupos liberados.")):
            self.cargar()


# --------------------------------------------------------------------------- #
# Aplicación
# --------------------------------------------------------------------------- #
def crear_icono() -> tk.PhotoImage:
    """Ícono de 32x32: cuadrado índigo con un avión de papel blanco."""
    img = tk.PhotoImage(width=32, height=32)
    img.put(INDIGO, to=(0, 0, 32, 32))
    def dentro(px, py, a, b, c):
        d1 = (px - b[0]) * (a[1] - b[1]) - (a[0] - b[0]) * (py - b[1])
        d2 = (px - c[0]) * (b[1] - c[1]) - (b[0] - c[0]) * (py - c[1])
        d3 = (px - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (py - a[1])
        return not ((d1 < 0 or d2 < 0 or d3 < 0) and (d1 > 0 or d2 > 0 or d3 > 0))
    t1, t2 = ((6, 17), (26, 7), (14, 19)), ((14, 19), (26, 7), (18, 26))
    for py in range(32):
        for px in range(32):
            if dentro(px + 0.5, py + 0.5, *t1) or dentro(px + 0.5, py + 0.5, *t2):
                img.put(BLANCO, (px, py))
    return img


class AplicacionGrafica(tk.Tk):
    def __init__(self, ruta_bd: str = "viajes_aventura.db"):
        super().__init__()
        self.title("Viajes Aventura")
        ancho, alto = 1240, 780
        x = max(0, (self.winfo_screenwidth() - ancho) // 2)
        y = max(0, (self.winfo_screenheight() - alto) // 2 - 20)
        self.geometry(f"{ancho}x{alto}+{x}+{y}")
        self._icono = crear_icono()
        self.iconphoto(True, self._icono)
        self.minsize(1180, 740)
        self.configure(bg=FONDO)
        configurar_estilos(self)
        self.bd = GestorBaseDatos(ruta_bd)
        self.bd.crear_tablas()
        self.auth = ServicioAutenticacion(self.bd)
        self.destinos = GestorDestinos(self.bd)
        self.paquetes = GestorPaquetes(self.bd)
        self.reservas = GestorReservas(self.bd, self.paquetes)
        self.usuario = None
        self._vista = None
        self.protocol("WM_DELETE_WINDOW", self.salir)
        self._mostrar(VistaAcceso)

    def _mostrar(self, clase):
        if self._vista is not None:
            self._vista.destroy()
        self._vista = clase(self)
        self._vista.pack(fill="both", expand=True)

    def iniciar_sesion(self, usuario):
        self.usuario = usuario
        self._mostrar(VistaPrincipal)

    def cerrar_sesion(self):
        self.usuario = None
        self._mostrar(VistaAcceso)

    def salir(self):
        self.bd.cerrar()
        self.destroy()
