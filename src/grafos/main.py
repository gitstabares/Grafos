"""SDL entry point and Spanish command interface for the river campaign."""

from functools import partial
from math import dist
from secrets import choice, randbits

import pygame as pg

from .archivo import cargar, guardar
from .entidades import TROPAS
from .escenario import Escenario
from .mapa import ASSETS, Atlas, Mapa
from .partida import Partida
from .terreno import Terreno

ETIQUETAS = {
    "infanteria": "Infantería",
    "tirador": "Francotirador",
    "artillero": "Artillero",
}
MODOS = ("Ventana", "Sin bordes", "Pantalla completa")


class GameManager:
    """Own menu navigation, native display, sound settings and the logical clock."""

    def __init__(self):
        """Start at native resolution and initialize the presentation resources."""
        pg.init()
        nativa = pg.display.get_desktop_sizes()[0]
        self.resoluciones = list(
            dict.fromkeys((nativa, (1280, 720), (1600, 900), (1920, 1080)))
        )
        self.res = 0
        self.modo = 0
        self.pantalla()
        pg.display.set_caption("Río Bastión | Defensa del corredor")
        self.canvas = pg.Surface((1100, 680))
        self.atlas = Atlas()
        self.fuentes = {
            n: pg.font.Font(str(ASSETS / "display.ttf"), n)
            for n in (10, 12, 14, 18, 26, 40)
        }
        self.vol = [0.8, 0.45, 0.65]
        self.efecto = None
        self.pista = None
        if pg.mixer.get_init():
            self.efecto = pg.mixer.Sound(ASSETS / "order.ogg")
            self.mezclar()
        self.vista = "menu"
        self.activo = True
        self.botones = []
        self.partida = None
        self.mapa = Mapa(Terreno(1701), self.atlas)
        self.aviso = ""
        self.reloj = pg.time.Clock()

    def pantalla(self):
        """Apply selected native SDL display flags and resolution."""
        self.ventana = pg.display.set_mode(
            self.resoluciones[self.res], (0, pg.NOFRAME, pg.FULLSCREEN)[self.modo]
        )

    def mezclar(self):
        """Apply master gain independently to the music and effects channels."""
        if self.efecto:
            pg.mixer.music.set_volume(self.vol[0] * self.vol[1])
            self.efecto.set_volume(self.vol[0] * self.vol[2])

    def abrir(self, p, velocidad=1):
        """Install a fully constructed match and reset transient input state."""
        self.partida = p
        self.mapa = Mapa(p.e.terreno, self.atlas)
        self.velocidad = velocidad
        self.resto = 0
        self.vista = "juego"
        self.origen = "CG"
        self.destino = None
        self.ids = []
        self.pagina = 0
        self.capas = True
        self.puente = None
        self.aviso = ""

    def nueva(self):
        """Generate a fresh map and wait for the player's deployment."""
        self.abrir(
            Partida(Escenario(Terreno(randbits(32), choice((3, 4)), choice((2, 3)))))
        )

    def archivo(self, escritura):
        """Open a native picker, with editable path fallback on minimal desktops."""
        ruta = ""
        try:
            import tkinter as tk
            from tkinter import filedialog

            root = tk.Tk()
            try:
                root.withdraw()
                fn = (
                    filedialog.asksaveasfilename
                    if escritura
                    else filedialog.askopenfilename
                )
                ruta = fn(
                    parent=root,
                    title="Guardar partida"
                    if escritura
                    else "Cargar partida o escenario",
                    defaultextension=".json",
                    filetypes=[("Partidas JSON", "*.json")],
                )
            finally:
                root.destroy()
        except (ImportError, RuntimeError, pg.error, OSError):
            ruta = None
        except Exception as exc:
            if type(exc).__name__ != "TclError":
                raise
            ruta = None
        if ruta is None:
            self.vista = "archivo"
            self.escritura = escritura
            self.ruta = "partida.json" if escritura else ""
            pg.key.start_text_input()
        elif ruta:
            self.procesar(ruta, escritura)
        self.reloj.tick()

    def procesar(self, ruta, escritura):
        """Commit a save or replace the game only after full validation."""
        if escritura:
            guardar(ruta, self.partida, self.velocidad)
            self.vista = "juego"
            self.aviso = "Partida guardada."
        else:
            self.abrir(*cargar(ruta))

    def texto(self, valor, x, y, tam=14, color="#eae5cc"):
        """Blit a font loaded from disk."""
        img = self.fuentes[tam].render(str(valor), True, color)
        ancho = self.canvas.get_width() - x - 12
        if img.get_width() > ancho:
            img = pg.transform.smoothscale(img, (ancho, img.get_height()))
        self.canvas.blit(img, (x, y))

    def boton(self, label, x, y, w, fn, h=33, activo=True, elegido=False):
        """Register one visible, enabled control and draw its label."""
        rect = pg.Rect(x, y, w, h)
        pg.draw.rect(
            self.canvas,
            "#356959" if elegido else "#263f39" if activo else "#26302c",
            rect,
            border_radius=5,
        )
        pg.draw.rect(
            self.canvas, "#dbb96a" if elegido else "#496456", rect, 1, border_radius=5
        )
        f = self.fuentes[12]
        img = f.render(label, True, "#fbf2d8" if activo else "#879388")
        if img.get_width() > w - 8:
            img = pg.transform.smoothscale(img, (w - 8, img.get_height()))
        self.canvas.blit(img, img.get_rect(center=rect.center))
        if activo:
            self.botones.append((rect, fn))

    def ir(self, nombre):
        """Change screens and clear old interaction feedback."""
        self.vista = nombre
        self.aviso = ""

    def menu(self):
        """Render the title screen with a preview of a watershed."""
        self.canvas.blit(pg.transform.scale(self.mapa.fondo, (710, 680)), (390, 0))
        pg.draw.rect(self.canvas, "#142f2a", (0, 0, 408, 680))
        self.texto("RÍO BASTIÓN", 30, 105, 40, "#f4d994")
        self.texto("Defensa del corredor", 33, 168, 18)
        for i, (label, fn) in enumerate(
            (
                ("Nueva partida", self.nueva),
                ("Cargar JSON", partial(self.archivo, False)),
                ("Opciones", partial(self.ir, "opciones")),
                ("Cómo jugar", partial(self.ir, "ayuda")),
                ("Salir", self.salir),
            )
        ):
            self.boton(label, 32, 245 + i * 55, 338, fn, 42, elegido=i == 0)

        if self.partida is not None:
            self.boton("Continuar partida", 32, 530, 338, partial(self.ir, "juego"), 42)

    def salir(self):
        """Finish the outer event loop."""
        self.activo = False

    def ajustar(self, i, d):
        """Change one volume, resolution or presentation mode."""
        if i < 3:
            self.vol[i] = min(1, max(0, round(self.vol[i] + d * 0.1, 1)))
            self.mezclar()
        else:
            anterior = (self.res, self.modo)
            if i == 3:
                self.res = (self.res + d) % len(self.resoluciones)
            else:
                self.modo = (self.modo + d) % len(MODOS)
            try:
                self.pantalla()
            except pg.error:
                self.res, self.modo = anterior
                self.pantalla()
                self.aviso = "Modo incompatible con este monitor."

    def opciones(self):
        """Draw live mixer and display options."""
        self.texto("Opciones", 100, 58, 40)
        valores = [f"{round(v * 100)} %" for v in self.vol] + [
            " × ".join(map(str, self.resoluciones[self.res])),
            MODOS[self.modo],
        ]
        for i, (label, v) in enumerate(
            zip(
                (
                    "Volumen maestro",
                    "Música",
                    "Efectos",
                    "Resolución",
                    "Modo de pantalla",
                ),
                valores,
            )
        ):
            y = 162 + i * 72
            self.texto(label, 110, y, 18)
            self.boton("−", 550, y - 5, 50, partial(self.ajustar, i, -1))
            self.texto(v, 625, y, 14)
            self.boton("+", 875, y - 5, 50, partial(self.ajustar, i, 1))
        self.boton("Volver", 100, 570, 200, partial(self.ir, "menu"))

    def orden(self, accion, *args):
        """Send a human command to the domain and show its outcome."""
        self.partida.ordenar(accion, *args)
        self.aviso = self.partida.mensaje
        if accion == "mover":
            self.ids = []

    def seleccionar(self, v):
        """Select deployment sites or choose the reinforcement destination."""
        if self.partida.fase == "preparacion":
            self.orden("base", v)
        elif v == "CG" or v in self.partida.bases:
            self.destino = v
            self.aviso = f"Destino elegido: {v}."

    def cambiar_origen(self):
        """Use the highlighted base as source for individual soldier selection."""
        if self.destino:
            self.origen = self.destino
            self.ids = []
            self.pagina = 0

    def alternar(self, i):
        """Toggle one available passenger in the current roster."""
        if i in self.ids:
            self.ids.remove(i)
        elif len(self.ids) < 4:
            self.ids.append(i)

    def sugerir(self):
        """Apply the deterministic coverage plan during preparation."""
        for v in list(self.partida.bases):
            self.orden("base", v)
        for v in self.partida.e.propuesta:
            self.orden("base", v)

    def juego(self):
        """Draw one tactical map, command panel, funds and time controls."""
        p = self.partida
        prep = p.fase == "preparacion"
        self.texto("RÍO BASTIÓN", 18, 16, 26, "#f1d89d")
        self.texto(f"{p.dinero} créditos", 420, 22, 18)
        self.texto(
            f"{int(p.tiempo) // 60:02}:{int(p.tiempo) % 60:02} / 05:00", 792, 22, 18
        )
        self.mapa.dibujar(
            self.canvas,
            p,
            self.fuentes[10],
            self.destino,
            self.capas,
            self.ids,
            self.origen,
            self.puente,
            max(0, self.resto),
        )
        self.boton(
            "Árbol y vigilancia",
            18,
            586,
            185,
            lambda: setattr(self, "capas", not self.capas),
            elegido=self.capas,
        )
        self.boton("Guardar JSON", 215, 586, 145, partial(self.archivo, True))
        self.boton("Menú", 372, 586, 100, partial(self.ir, "menu"))
        self.texto("Preparación" if prep else "Órdenes", 790, 76, 26)
        if prep:
            self.texto("Pulsa una casa para poner o", 790, 131)
            self.texto("retirar una base defensiva.", 790, 154)
            self.texto(f"Bases: {len(p.bases)} / {p.e.reglas.max_bases}", 790, 204, 18)
            cub = set().union(*(p.e.vigilancia[v] for v in p.bases))
            pct = sum(p.e.longitudes[i] for i in cub) / sum(p.e.longitudes)
            self.texto(f"Río vigilado: {pct:.0%}", 790, 240)
            self.texto("Oro: árbol mínimo de acceso", 790, 288, 12)
            self.texto("Turquesa: cauces vigilados", 790, 311, 12)
            self.boton("Usar bases recomendadas", 790, 360, 290, self.sugerir)
            self.boton(
                "Iniciar defensa",
                790,
                410,
                290,
                partial(self.orden, "inicio"),
                45,
                bool(p.bases),
                True,
            )
        elif p.fase != "combate":
            self.texto(p.fase.split(":")[0], 790, 165, 18, "#f4d48c")
            if ":" in p.fase:
                self.texto(p.fase.split(": ")[1], 790, 197, 14)
            self.boton("Nueva partida", 790, 245, 285, self.nueva)
        else:
            self.texto(f"Convoy: {len(p.convoy.unidades)} máquinas", 790, 115)
            if self.destino in p.bases:
                self.texto(
                    f"{self.destino}: {p.libres(self.destino)} plazas libres · {p.bases[self.destino].reservas} reservadas",
                    18,
                    620,
                    12,
                )
            for i, k in enumerate(TROPAS):
                self.boton(
                    f"{ETIQUETAS[k]}  {TROPAS[k][0]}",
                    790,
                    143 + 31 * i,
                    290,
                    partial(self.orden, "comprar", k),
                    27,
                )
            self.texto(
                f"Origen: {self.origen}   Destino: {self.destino or '—'}", 790, 245, 12
            )
            self.boton(
                "Usar destino como origen",
                790,
                268,
                290,
                self.cambiar_origen,
                27,
                bool(self.destino),
            )
            personal = p.presentes(self.origen)
            pages = max(1, (len(personal) + 5) // 6)
            self.pagina %= pages
            self.texto("Selecciona pasajeros", 790, 309, 12)
            self.boton(
                f"{self.pagina + 1}/{pages} ›",
                1002,
                298,
                78,
                lambda: setattr(self, "pagina", (self.pagina + 1) % pages),
                26,
            )
            for i, s in enumerate(personal[self.pagina * 6 : self.pagina * 6 + 6]):
                self.boton(
                    f"{s.id} {ETIQUETAS[s.tipo][:5]}",
                    790 + i % 3 * 98,
                    330 + i // 3 * 27,
                    93,
                    partial(self.alternar, s.id),
                    24,
                    not s.ocupado,
                    s.id in self.ids,
                )
            for i, (k, n) in enumerate(
                (("pie", "A pie"), ("moto", "Burro"), ("aire", "Dragón"))
            ):
                self.boton(
                    n,
                    790 + i * 98,
                    391,
                    93,
                    partial(self.orden, "mover", list(self.ids), self.destino, k),
                    32,
                    bool(self.ids and self.destino),
                )
            self.texto(f"Vuelos: {p.heli.usos} · {p.heli.costo} créditos", 790, 432, 12)
            self.texto(f"Puente: {self.puente or 'pulsa su barra'}", 790, 458, 12)
            self.boton(
                "Reconstruir puente",
                790,
                483,
                290,
                partial(self.orden, "reparar", self.puente),
                32,
                bool(self.puente),
            )
            self.boton(
                "Consultar ruta del convoy",
                790,
                525,
                290,
                lambda: setattr(
                    self, "aviso", "Ruta comprometida: " + " → ".join(p.convoy.ruta)
                ),
            )
            for i, (v, n) in enumerate(
                ((0, "Pausa"), (0.5, "0.5×"), (1, "1×"), (2, "2×"))
            ):
                self.boton(
                    n,
                    790 + i * 74,
                    580,
                    69,
                    lambda v=v: setattr(self, "velocidad", v),
                    32,
                    elegido=self.velocidad == v,
                )
        vida, maxima = p.convoy.vida, p.convoy.vida_maxima
        self.texto(f"Vida del convoy   {vida} / {maxima}", 500, 620, 12)
        pg.draw.rect(self.canvas, "#542e35", (500, 640, 268, 10))
        pg.draw.rect(self.canvas, "#e67a68", (500, 640, round(268 * vida / maxima), 10))
        pg.draw.rect(self.canvas, "#efe6c9", (500, 640, 268, 10), 1)
        self.texto((self.aviso or p.mensaje)[:110], 18, 658, 12, "#f1d89d")

    def clic(self, xy):
        """Hit-test rendered controls or the nearest physical map feature."""
        for rect, fn in self.botones:
            if rect.collidepoint(xy):
                if self.efecto:
                    self.efecto.play()
                fn()
                return
        if self.vista != "juego" or not self.mapa.rect.collidepoint(xy):
            return
        if self.partida.fase == "combate":
            for clave, e in self.partida.e.puentes.items():
                a, b = self.mapa.puntos[e.a], self.mapa.puntos[e.b]
                if dist(xy, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 - 6)) <= 12:
                    self.puente = clave
                    self.aviso = f"{clave}: {e.vida}/{e.maxima} de resistencia."
                    return
        v = min(self.mapa.puntos, key=lambda v: dist(xy, self.mapa.puntos[v]))
        if dist(xy, self.mapa.puntos[v]) <= 20:
            self.seleccionar(v)

    def dibujar(self):
        """Present one logical canvas with aspect-preserving letterboxing."""
        partida_visible = self.vista == "juego" or (
            self.vista == "archivo" and self.escritura
        )
        pista = "batalla" if partida_visible else "menu"
        if self.efecto and self.pista != pista:
            pg.mixer.music.load(ASSETS / f"{pista}.ogg")
            self.mezclar()
            pg.mixer.music.play(-1)
            self.pista = pista
        self.canvas.fill("#152b26")
        self.botones = []
        if self.vista == "menu":
            self.menu()
        elif self.vista == "juego":
            self.juego()
        elif self.vista == "opciones":
            self.opciones()
        elif self.vista == "archivo":
            self.texto("Ruta del archivo JSON", 75, 125, 26)
            self.texto(self.ruta[-90:] or "Escribe la ruta y pulsa Intro", 75, 245)
            self.boton(
                "Aceptar",
                75,
                310,
                180,
                partial(self.procesar, self.ruta, self.escritura),
            )
            self.boton(
                "Cancelar",
                270,
                310,
                180,
                partial(self.ir, "juego" if self.escritura else "menu"),
            )
        else:
            self.texto("Cómo defender el río", 70, 65, 40)
            for i, t in enumerate(
                (
                    "Coloca de una a cinco bases en los puestos de montaña y pulsa Iniciar defensa.",
                    "Compra soldados en CG. Marca los pasajeros, pulsa una base y elige el transporte.",
                    "Para mover tropas entre bases, elige su origen en el mapa y pulsa Usar destino como origen.",
                    "El burro lleva dos soldados y desgasta puentes. Toca una barra caída para reconstruir.",
                    "Mantén dos soldados libres en CG para las obras. El dragón lleva hasta cuatro pasajeros.",
                    "Las bases disparan automáticamente. El convoy busca la salida y evita el daño previsto.",
                    "Elimina todas las máquinas o resiste cinco minutos. Puedes guardar incluso durante un vuelo.",
                )
            ):
                self.texto(t, 70, 168 + 50 * i, 14)
            self.boton("Volver", 70, 565, 200, partial(self.ir, "menu"))
        if self.vista != "juego" and self.aviso:
            self.texto(self.aviso[:100], 25, 640, 12)
        self.viewport = self.canvas.get_rect().fit(self.ventana.get_rect())
        self.ventana.fill("black")
        self.ventana.blit(
            pg.transform.scale(self.canvas, self.viewport.size), self.viewport
        )
        pg.display.flip()

    def frame(self, dt, eventos):
        """Process input and advance fixed simulation ticks at the selected speed."""
        for ev in eventos:
            try:
                if ev.type == pg.QUIT:
                    self.salir()
                elif ev.type == pg.MOUSEBUTTONDOWN and ev.button == 1:
                    r = self.viewport
                    self.clic(
                        ((ev.pos[0] - r.x) * 1100 / r.w, (ev.pos[1] - r.y) * 680 / r.h)
                    )
                elif self.vista == "archivo" and ev.type == pg.TEXTINPUT:
                    self.ruta += ev.text
                elif self.vista == "archivo" and ev.type == pg.KEYDOWN:
                    if ev.key == pg.K_RETURN:
                        self.procesar(self.ruta, self.escritura)
                    elif ev.key == pg.K_BACKSPACE:
                        self.ruta = self.ruta[:-1]
                elif (
                    self.vista == "juego"
                    and ev.type == pg.KEYDOWN
                    and ev.key == pg.K_SPACE
                ):
                    self.velocidad = 0 if self.velocidad else 1
            except (
                ValueError,
                KeyError,
                TypeError,
                OSError,
                IndexError,
                AttributeError,
            ) as exc:
                self.aviso = f"Orden rechazada: {exc}"
        if self.vista == "juego" and self.partida.fase == "combate":
            self.resto += dt * self.velocidad
            while self.resto + 1e-9 >= Partida.PASO and self.partida.fase == "combate":
                self.resto -= Partida.PASO
                self.partida.avanzar()
        elif self.vista == "juego" and self.partida.fase != "preparacion":
            self.resto = min(0.8, self.resto + dt * self.velocidad)
        self.dibujar()

    def ejecutar(self):
        """Run the real-time SDL application until exit."""
        self.dibujar()
        while self.activo:
            self.frame(self.reloj.tick(60) / 1000, pg.event.get())
        pg.quit()


def main():
    """Launch the interactive game."""
    GameManager().ejecutar()
