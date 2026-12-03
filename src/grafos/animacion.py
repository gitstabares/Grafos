"""Presentation of combat strikes and movement on the shared map projection."""

from math import atan2, degrees

import pygame as pg


class Animador:
    """Cache animation frames and draw units from read-only simulation state."""

    def __init__(self, carpeta, atlas):
        """Slice each horizontal strip into aligned 64-pixel animation cells."""
        self.atlas = atlas
        self.secuencias = {}
        self.cache = {}
        for archivo in carpeta.glob("*.png"):
            hoja = pg.image.load(archivo).convert_alpha()
            self.secuencias[archivo.stem] = [
                hoja.subsurface((x, 0, 64, 64)) for x in range(0, hoja.get_width(), 64)
            ]

    def cuadro(self, tipo, estado, fase, tam, izquierda=False):
        """Return a scaled and oriented frame from a cyclic normalized phase.

        Args:
            tipo: Unit specialty or convoy type.
            estado: Animation name (idle, run or ataque).
            fase: Fractional cycle position; integer cycles wrap.
            tam: Destination cell size in pixels.
            izquierda: Whether to face left.

        Returns:
            A cached Pygame surface.
        """
        nombre = f"{tipo}_{estado}"
        serie = self.secuencias[nombre]
        indice = min(int((fase % 1) * len(serie)), len(serie) - 1)
        clave = nombre, indice, tam, izquierda
        if clave not in self.cache:
            frame = pg.transform.scale(serie[indice], (tam, tam))
            self.cache[clave] = pg.transform.flip(frame, izquierda, False)
        return self.cache[clave]

    @staticmethod
    def colocar(canvas, imagen, centro, borde=False):
        """Blit a sprite with a high-contrast selection frame if requested."""
        rect = imagen.get_rect(center=centro)
        canvas.blit(imagen, rect)
        if borde:
            box = imagen.get_bounding_rect().move(rect.topleft).inflate(4, 4)
            pg.draw.rect(canvas, "#202021", box.inflate(2, 2), 3, border_radius=3)
            pg.draw.rect(canvas, "#ffdf76", box, 2, border_radius=3)

    def guarnicion(self, canvas, tropas, centro, reloj, seleccion, letra):
        """Draw individuals in towers and count large HQ groups by specialty."""
        grupos = [[s] for s in tropas]
        if len(tropas) > 3:
            grupos = [
                [s for s in tropas if s.tipo == k]
                for k in dict.fromkeys(s.tipo for s in tropas)
            ]
        for i, grupo in enumerate(grupos):
            unidad = next((s for s in grupo if s.id in seleccion), grupo[0])
            ataque = unidad.ultimo_ataque
            edad = reloj - ataque.tiempo if ataque else 1
            activo = 0 <= edad < 0.75
            fase = edad / 0.75 if activo else reloj * 0.9 + unidad.id * 0.17
            frame = self.cuadro(
                unidad.tipo,
                "ataque" if activo else "idle",
                fase,
                32,
                activo and ataque.blanco[0] < ataque.origen[0],
            )
            xy = (centro[0] + (i - (len(grupos) - 1) / 2) * 23, centro[1] - 24)
            self.colocar(canvas, frame, xy, unidad.id in seleccion)
            if len(grupo) > 1:
                canvas.blit(
                    letra.render(str(len(grupo)), True, "white", "#20362c"),
                    (xy[0] + 6, xy[1] + 4),
                )

    def traslado(self, canvas, viaje, soldados, puntos, reloj, fraccion):
        """Interpolate one committed leg and composite its actual passengers."""
        a = pg.Vector2(puntos[viaje.actual])
        b = pg.Vector2(puntos[viaje.siguiente]) if viaje.siguiente else a
        progreso = (
            min(1, max(0, 1 - (viaje.restante - fraccion) / viaje.duracion))
            if viaje.siguiente
            else 0
        )
        centro = a.lerp(b, progreso)
        izquierda = b.x < a.x
        montado = viaje.modo != "pie"
        if montado:
            dragon = viaje.modo == "aire"
            centro.y -= 10 if dragon else 0
            img = self.atlas.icono(
                "dragon" if dragon else "burro", 49 if dragon else 36
            )
            self.colocar(canvas, pg.transform.flip(img, izquierda, False), centro)
        for i, identidad in enumerate(viaje.ids):
            s = soldados[identidad]
            estado = "run" if not montado and viaje.siguiente else "idle"
            img = self.cuadro(
                s.tipo, estado, reloj * 1.5 + i * 0.13, 20 if montado else 30, izquierda
            )
            pos = centro + ((i - (len(viaje.ids) - 1) / 2) * 8, -12 if montado else 0)
            self.colocar(canvas, img, pos)

    def flechas(self, canvas, soldados, proyectar, reloj):
        """Animate one Arrow asset for each recent confirmed archer shot."""
        for s in soldados:
            ataque = s.ultimo_ataque
            if s.tipo != "tirador" or ataque is None:
                continue
            avance = (reloj - ataque.tiempo - 0.20) / 0.46
            if not 0 <= avance <= 1:
                continue
            a = pg.Vector2(proyectar(ataque.origen)) + (0, -24)
            b = pg.Vector2(proyectar(ataque.blanco))
            angulo = degrees(atan2(a.y - b.y, b.x - a.x))
            flecha = pg.transform.rotate(self.atlas.icono("Arrow", 28), angulo)
            self.colocar(canvas, flecha, a.lerp(b, avance))
