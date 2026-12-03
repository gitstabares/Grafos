"""Pixel art terrain compositor and map overlay, independent of navigation."""

from pathlib import Path
from random import Random

import pygame as pg

from .entidades import MAQUINAS, TROPAS

ASSETS = Path(__file__).with_name("assets")


class Atlas:
    """Cache scaled, static cutouts imported from Tiny Swords."""

    def __init__(self):
        """Read the supplied artwork after SDL display initialization."""
        self.originales = {
            p.stem: pg.image.load(p).convert_alpha() for p in ASSETS.glob("*.png")
        }
        self.cache = {}

    def icono(self, nombre, alto):
        """Return an aspect-preserving nearest-neighbor scaled icon."""
        k = nombre, alto
        if k not in self.cache:
            s = self.originales[nombre]
            self.cache[k] = pg.transform.scale(
                s, (max(1, round(alto * s.get_width() / s.get_height())), alto)
            )
        return self.cache[k]


class Mapa:
    """Render a watershed at a common scale and retain reversible hit targets."""

    def __init__(self, t, atlas):
        """Bake stepped cliff terraces, currents and seed-dependent vegetation."""
        self.t, self.atlas = t, atlas
        self.fondo = pg.Surface((600, 400))
        self.fondo.fill("#327c96")
        rng = Random(t.semilla)
        for _ in range(2700):
            x, y = rng.randrange(600), rng.randrange(400)
            pg.draw.line(
                self.fondo,
                rng.choice(("#438da5", "#38849c")),
                (x, y),
                (x + rng.randrange(2, 9), y),
            )
        for poly in t.montes.values():
            cx, cy = [sum(p[i] for p in poly) / 4 for i in (0, 1)]
            for f, dy, color in (
                (0.95, 1, "#7bc6ba"),
                (0.89, 1, "#d8c485"),
                (0.86, 0.8, "#765c49"),
                (0.84, 0, "#99795a"),
                (0.82, -0.8, "#507040"),
                (0.77, -1, "#92ae50"),
                (0.62, -1.3, "#759844"),
            ):
                pts = [
                    (
                        round((cx + (x - cx) * f) * 5),
                        round((cy + (y - cy) * f + dy) * 5),
                    )
                    for x, y in poly
                ]
                pg.draw.polygon(self.fondo, color, pts)
            for _ in range(75):
                u, v = rng.uniform(0.14, 0.86), rng.uniform(0.14, 0.86)
                w = ((1 - u) * (1 - v), u * (1 - v), u * v, (1 - u) * v)
                px, py = [
                    round(5 * sum(a * p[i] for a, p in zip(w, poly))) for i in (0, 1)
                ]
                if rng.random() < 0.19:
                    img = atlas.icono(
                        rng.choice(("arbol", "palma", "roca")), rng.randint(10, 21)
                    )
                    self.fondo.blit(img, img.get_rect(midbottom=(px, py)))
                else:
                    pg.draw.line(self.fondo, "#a4bc5a", (px, py), (px + 2, py))
        self.rect = pg.Rect(18, 76, 750, 500)
        self.puntos = {v: self.proyectar(d["p"]) for v, d in t.sitios.items()}

    def proyectar(self, p):
        """Project world coordinates into the logical display."""
        return (
            round(self.rect.x + p[0] * self.rect.w / 120),
            round(self.rect.y + p[1] * self.rect.h / 80),
        )

    def dibujar(self, s, p, letra, seleccion, capas):
        """Draw bridges, health, tower occupants, river vertices and the formation."""
        s.blit(pg.transform.scale(self.fondo, self.rect.size), self.rect)
        t = self.t
        arbol = {frozenset(ab) for ab in p.e.arbol}
        vistos = set().union(*(p.e.vigilancia[v] for v in p.bases))
        for i, (a, b) in enumerate(t.tramos):
            if capas and i in vistos:
                pg.draw.line(
                    s,
                    "#a1e4d9",
                    self.proyectar(t.rios[a]),
                    self.proyectar(t.rios[b]),
                    2,
                )
        for a, b in t.caminos:
            pa, pb = self.puntos[a], self.puntos[b]
            e = p.e.ge.vertices[a].vecinos[b]
            pg.draw.line(
                s,
                "#5b543b" if e.vida or not e.maxima else "#8b4544",
                pa,
                pb,
                5 if e.maxima else 2,
            )
            if e.vida or not e.maxima:
                pg.draw.line(
                    s,
                    "#dac17b" if capas and frozenset((a, b)) in arbol else "#afa17a",
                    pa,
                    pb,
                    2,
                )
            if e.maxima:
                x, y = round((pa[0] + pb[0]) / 2), round((pa[1] + pb[1]) / 2) - 8
                pg.draw.rect(s, "#242e2b", (x - 12, y, 24, 5))
                pg.draw.rect(
                    s, "#99d986", (x - 11, y + 1, round(22 * e.vida / e.maxima), 3)
                )
        for v, pos in t.rios.items():
            xy = self.proyectar(pos)
            img = self.atlas.icono("boya", 13)
            s.blit(img, img.get_rect(center=xy))
            if v in (t.entrada, t.salida):
                label = "ENTRADA" if v == t.entrada else "SALIDA"
                txt = letra.render(label, True, "white", "#254452")
                s.blit(txt, txt.get_rect(midtop=(xy[0], xy[1] + 8)).clamp(self.rect))
        for v, xy in self.puntos.items():
            usado = v == "CG" or v in p.bases
            img = self.atlas.icono(
                "cuartel" if v == "CG" else "base" if usado else "puesto",
                32 if usado else 20,
            )
            if v == seleccion:
                pg.draw.circle(s, "#ffd57f", xy, 20, 2)
            s.blit(img, img.get_rect(center=xy))
            txt = letra.render(v, True, "white", "#304435")
            s.blit(txt, txt.get_rect(midtop=(xy[0], xy[1] + 14)))
            tropa = p.presentes(v)
            if tropa:
                x = xy[0] - 18
                for k in TROPAS:
                    n = sum(u.tipo == k for u in tropa)
                    if n:
                        s.blit(self.atlas.icono(k, 16), (x, xy[1] - 29))
                        s.blit(
                            letra.render(str(n), True, "white", "#20362c"),
                            (x + 12, xy[1] - 27),
                        )
                        x += 24
        if p.fase != "preparacion":
            x, y = self.proyectar(p.posicion)
            vivos = [k for k in MAQUINAS if any(u.tipo == k for u in p.convoy.unidades)]
            for i, k in enumerate(vivos):
                img = self.atlas.icono(k, 22)
                s.blit(
                    img, img.get_rect(center=(x + 14 * (i - (len(vivos) - 1) / 2), y))
                )
