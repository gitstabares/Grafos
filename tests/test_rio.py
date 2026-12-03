"""Executable regression cases for the two networks, logistics and SDL controls."""

import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from grafos.archivo import cargar, guardar
from grafos.escenario import Escenario, Reglas
from grafos.grafo import Grafo
from grafos.partida import Partida
from grafos.terreno import Terreno


def combate(*sitios, **reglas):
    """Create a reproducible running match with a chosen tower deployment."""
    p = Partida(Escenario(Terreno(132, version=1), Reglas(**reglas)))
    for v in sitios or ("A2",):
        p.ordenar("base", v)
    p.ordenar("inicio")
    return p


def pasos(p, n):
    """Advance the fixed simulation clock by n steps."""
    for _ in range(n):
        p.avanzar()


class Redes(TestCase):
    """Check independent algorithms and alignment between terrain and graphs."""

    def test_algoritmos(self):
        g = Grafo()
        for v in "ABCDE":
            g.agregar(v, v)
        for a, b, p in [("A", "B", 2), ("A", "C", 8), ("B", "C", 1), ("C", "D", 3)]:
            g.conectar(a, b, p)
        self.assertEqual(g.ruta("A", "D", int), (6, ["A", "B", "C", "D"]))
        self.assertEqual(g.ruta("A", "D", int, "B"), (11, ["A", "C", "D"]))
        self.assertEqual(g.ruta("A", "E", int)[1], [])
        self.assertEqual(g.arbol("A", int)[1], {"A": 0, "B": 2, "C": 3, "D": 6})

    def test_geografia(self):
        for seed in range(20):
            t = Terreno(seed)
            e = Escenario(t)
            self.assertEqual(len(e.acceso), len(t.sitios))
            for a, b in t.caminos:
                self.assertEqual(
                    bool(e.ge.vertices[a].vecinos[b].maxima),
                    t.sitios[a]["monte"] != t.sitios[b]["monte"],
                )
            for d in t.sitios.values():
                x, y = d["p"]
                poly = t.montes[d["monte"]]
                for (ax, ay), (bx, by) in zip(poly, poly[1:] + poly[:1]):
                    self.assertGreater((bx - ax) * (y - ay) - (by - ay) * (x - ax), 0)
            self.assertLessEqual(len(e.propuesta), 5)
            self.assertEqual(e.propuesta, e.recomendar())
            self.assertTrue(set(e.gm.vertices).isdisjoint(e.ge.vertices))

    def test_escenarios(self):
        for nombre in ("estuario", "delta"):
            p, v = cargar(Path(__file__).parents[1] / "scenarios" / f"{nombre}.json")
            self.assertEqual(p.fase, "preparacion")
            self.assertEqual(v, 1)
        d = json.loads(json.dumps(p.e.exportar()))
        d["terreno"]["entrada"] = "inexistente"
        with self.assertRaises(ValueError):
            Escenario.importar(d)

    def test_preparacion(self):
        p = Partida(Escenario(Terreno(1), Reglas(max_bases=2)))
        with self.assertRaises(ValueError):
            p.ordenar("inicio")
        for v in ("CG", p.e.terreno.entrada):
            with self.assertRaises(ValueError):
                p.ordenar("base", v)
        for v in ("A2", "B1"):
            p.ordenar("base", v)
        with self.assertRaises(ValueError):
            p.ordenar("base", "C1")
        p.ordenar("inicio")
        with self.assertRaises(ValueError):
            p.ordenar("base", "A2")


class Simulacion(TestCase):
    """Exercise validated commands, competing reservations and combat outcomes."""

    def test_reloj_y_llegada(self):
        p = combate()
        pasos(p, 3000)
        self.assertIn("Derrota", p.fase)
        self.assertTrue(284 <= p.tiempo < 285)
        t = p.tick
        pasos(p, 50)
        self.assertEqual(p.tick, t)
        p = combate(duracion_ruta=500)
        pasos(p, 3001)
        self.assertEqual((p.fase, p.tick), ("Victoria por resistencia", 3000))

    def test_cruces_simultaneos_y_reparacion(self):
        p = combate("B1", resistencia=1)
        for _ in range(5):
            p.ordenar("comprar", "infanteria")
        p.ordenar("mover", [1, 2], "B1", "moto")
        p.ordenar("mover", [3], "B1", "moto")
        with self.assertRaises(ValueError):
            p.ordenar("mover", [4], "B1", "pie")
        puente = p.e.puentes["A2/B1"]
        while p.viajes:
            p.avanzar()
        self.assertEqual(puente.vida, 0)
        self.assertEqual(len(p.presentes("B1")), 3)
        self.assertIsNone(puente.tiempo("pie"))
        p.ordenar("reparar", "A2/B1")
        self.assertEqual(puente.equipo, [4, 5])
        pasos(p, 121)
        self.assertEqual((puente.vida, puente.equipo), (1, []))
        self.assertEqual(p.bases["B1"].reservas, 0)

    def test_a_pie_y_reintento(self):
        p = combate("B1")
        p.ordenar("comprar", "tirador")
        p.ordenar("mover", [1], "B1", "pie")
        for e in p.e.puentes.values():
            e.vida = 0
        pasos(p, 150)
        self.assertEqual(p.viajes[0].actual, "A2")
        self.assertIsNone(p.viajes[0].siguiente)
        puente = p.e.puentes["A2/B1"]
        puente.vida = 3
        pasos(p, 300)
        self.assertEqual(p.soldados[1].lugar, "B1")
        self.assertEqual(puente.vida, 3)

    def test_vuelos_excedentes_y_reservas(self):
        p = combate("A2", "B1")
        for _ in range(8):
            p.ordenar("comprar", "infanteria")
        p.ordenar("mover", [1, 2, 3, 4], "A2", "aire")
        p.ordenar("mover", [5, 6, 7, 8], "A2", "aire")
        self.assertEqual(p.libres("A2"), 0)
        self.assertEqual((p.heli.usos, p.dinero), (2, 820))
        pasos(p, 400)
        self.assertEqual([len(p.presentes(v)) for v in ("CG", "A2", "B1")], [2, 3, 3])
        self.assertEqual(p.heli.usos, 2)

    def test_compra_atomica(self):
        p = combate(dinero=100)
        p.ordenar("comprar", "infanteria")
        with self.assertRaises(ValueError):
            p.ordenar("comprar", "tirador")
        with self.assertRaises(ValueError):
            p.ordenar("mover", [1], "A2", "aire")
        self.assertEqual((p.dinero, len(p.presentes("CG")), p.heli.usos), (0, 1, 4))

    def test_blancos_recompensa_y_precedencia(self):
        p = combate(blindaje=1, exposicion=0, impactos_area=1500)
        p.ordenar("comprar", "tirador")
        p.soldados[1].lugar = "A2"
        primera = next(u for u in p.convoy.unidades if u.tipo == "robot")
        with patch.object(p, "defensores", return_value=[p.soldados[1]]):
            p.avanzar()
            self.assertNotIn(primera, p.convoy.unidades)
            self.assertEqual(p.dinero, 1550)
            p.avanzar()
            self.assertEqual(p.dinero, 1550)
        p.ordenar("comprar", "artillero")
        for u in p.convoy.unidades:
            u.vida = 80
        p.convoy.actual, p.convoy.siguiente = p.e.ruta_inicial[-2:]
        p.convoy.progreso = 1
        p.tick = 2999
        p.soldados[2].lugar = "A2"
        with patch.object(p, "defensores", return_value=[p.soldados[2]]):
            p.avanzar()
        self.assertEqual(p.fase, "Victoria por eliminación")

    def test_peligro_y_corredor_comprometido(self):
        p = combate()
        e = p.e.gm.vertices[p.convoy.actual].vecinos[p.convoy.siguiente]
        t = p.peso(e)
        p.ordenar("comprar", "artillero")
        ruta = list(p.convoy.ruta)
        with patch.object(p, "defensores", return_value=[p.soldados[1]]):
            self.assertAlmostEqual(p.peso(e), t * (1 + p.e.reglas.alpha * 20))
            p.avanzar()
        self.assertEqual(p.convoy.ruta, ruta)

    def test_checkpoint_en_vuelo(self):
        p = combate("B1")
        p.ordenar("comprar", "tirador")
        p.ordenar("mover", [1], "B1", "aire")
        pasos(p, 5)
        with TemporaryDirectory() as d:
            f = Path(d) / "partida.json"
            guardar(f, p, 0.5)
            q, v = cargar(f)
        self.assertEqual(v, 0.5)
        for _ in range(500):
            self.assertEqual(
                (q.convoy, q.soldados, q.viajes, q.dinero),
                (p.convoy, p.soldados, p.viajes, p.dinero),
            )
            p.avanzar()
            q.avanzar()


class Interfaz(TestCase):
    """Exercise the SDL presentation and real event path without a monitor."""

    def test_menu_partida_y_opciones(self):
        os.environ.update(SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
        import pygame

        from grafos.main import GameManager

        with patch.object(
            pygame.display, "get_desktop_sizes", return_value=[(1100, 680)]
        ):
            g = GameManager()
        self.addCleanup(pygame.quit)
        g.dibujar()

        def clic(pos):
            """Send a click through the normal SDL event handler."""
            r = g.viewport
            xy = (round(r.x + pos[0] * r.w / 1100), round(r.y + pos[1] * r.h / 680))
            g.frame(0, [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=xy)])

        clic((70, 373))
        self.assertEqual(g.vista, "opciones")
        for i in range(5):
            g.ajustar(i, 1)
        g.ajustar(4, 1)
        self.assertEqual(g.modo, 2)
        g.ajustar(4, 1)
        g.dibujar()
        clic((140, 580))
        clic((110, 428))
        self.assertEqual(g.vista, "ayuda")
        clic((120, 575))
        clic((120, 260))
        p = g.partida
        clic((19, 77))
        self.assertFalse(p.bases)
        clic(g.mapa.puntos["A2"])
        self.assertIn("A2", p.bases)
        clic((900, 425))
        clic((900, 155))
        clic((830, 340))
        clic(g.mapa.puntos["A2"])
        clic((830, 408))
        self.assertEqual(len(p.viajes), 1)
        for x, ticks in ((810, 0), (885, 5), (950, 10), (1035, 20)):
            clic((x, 590))
            antes = p.tick
            g.frame(1, [])
            self.assertEqual(p.tick - antes, ticks)
        clic((405, 600))
        clic((160, 550))
        self.assertIs(g.partida, p)
        self.assertEqual(g.vista, "juego")
        g.frame(0, [pygame.event.Event(pygame.QUIT)])
        self.assertFalse(g.activo)
