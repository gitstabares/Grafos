"""Regression tests for animation data, feedback and terrain compatibility."""

import os
from math import dist
from unittest import TestCase
from unittest.mock import patch

from grafos.escenario import Escenario
from grafos.partida import Partida
from grafos.terreno import Terreno


class Cuartel(TestCase):
    def test_centro_y_version_anterior(self):
        for seed in range(15):
            t = Terreno(seed)
            self.assertEqual(
                dist(t.sitios["CG"]["p"], (60, 40)),
                min(dist(v["p"], (60, 40)) for v in t.sitios.values()),
            )
            antiguo = Escenario(Terreno(seed, version=1))
            copia = Escenario.importar(antiguo.exportar())
            self.assertEqual(copia.terreno.sitios, antiguo.terreno.sitios)
            self.assertEqual(copia.terreno.sitios["CG"]["monte"], 0)


class Presentacion(TestCase):
    def setUp(self):
        os.environ.update(SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
        import pygame
        from grafos.main import GameManager

        self.g = GameManager()
        self.addCleanup(pygame.quit)
        self.g.dibujar()
        self.p = Partida(Escenario(Terreno(32)))
        self.g.abrir(self.p)
        self.destino = next(v for v in self.p.e.ge.vertices if v != "CG")
        self.p.ordenar("base", self.destino)
        self.p.ordenar("inicio")
        self.anim = self.g.atlas.animador

    def test_musica_hojas_y_pausa(self):
        self.assertEqual(self.g.pista, "menu")
        self.g.dibujar()
        self.assertEqual(self.g.pista, "batalla")
        self.g.ir("menu")
        self.g.dibujar()
        self.assertEqual(self.g.pista, "menu")
        for tipo in ("dragon", "burro", "Arrow"):
            self.assertEqual(self.g.atlas.originales[tipo].get_size(), (64, 64))
        for serie in self.anim.secuencias.values():
            self.assertGreater(len(serie), 1)
            self.assertTrue(
                all(
                    f.get_width() == f.get_height() and f.get_height() in (128, 256)
                    for f in serie
                )
            )
        self.g.ir("juego")
        self.g.velocidad = 0
        self.g.frame(0.65, [])
        self.assertEqual(self.p.tick, 0)

    def test_caminar_y_montar(self):
        for i, modo in enumerate(("pie", "moto", "aire"), 1):
            self.p.ordenar("comprar", "infanteria")
            self.p.ordenar("mover", [i], self.destino, modo)
            v = self.p.viajes[-1]
            args = (self.g.canvas, v, self.p.soldados, self.g.mapa.puntos)
            with patch.object(self.anim, "colocar") as dibuja:
                self.anim.traslado(*args, 0, 0)
                primero = dibuja.call_args_list[0].args[2]
                self.assertEqual(dibuja.call_count, 1 if modo == "pie" else 2)
                if modo != "pie":
                    self.assertLess(dibuja.call_args.args[2].y, primero.y)
                original = v.restante
                v.restante /= 2
                self.anim.traslado(*args, 1, 0)
                self.assertNotEqual(primero, dibuja.call_args.args[2])
                v.restante = original

    def test_impacto_flecha_y_seleccion(self):
        self.p.ordenar("comprar", "tirador")
        s = self.p.soldados[1]
        s.lugar = self.destino
        p = self.p
        vida = p.convoy.vida
        with patch.object(p, "defensores", return_value=[s]):
            p.avanzar()
        self.assertEqual(p.convoy.vida, vida - 50)
        with patch.object(self.anim, "colocar") as dibuja:
            for edad in (0.25, 0.5):
                self.anim.flechas(
                    self.g.canvas, [s], self.g.mapa.proyectar, p.tiempo + edad
                )
            primero, segundo = [call.args[2] for call in dibuja.call_args_list]
            meta = self.g.mapa.proyectar(s.ultimo_ataque.blanco)
            self.assertLess(segundo.distance_to(meta), primero.distance_to(meta))
        with (
            patch.object(self.anim, "cuadro", wraps=self.anim.cuadro) as frame,
            patch.object(self.anim, "colocar") as blit,
        ):
            self.anim.guarnicion(
                self.g.canvas, [s], (60, 60), p.tiempo, [1], self.g.fuentes[10]
            )
            self.assertEqual(frame.call_args.args[1], "ataque")
            self.assertTrue(blit.call_args.args[-1])
            self.anim.guarnicion(
                self.g.canvas, [s], (60, 60), p.tiempo + 1, [], self.g.fuentes[10]
            )
            self.assertEqual(frame.call_args.args[1], "idle")

    def test_lancero_y_columna_en_una_curva(self):
        """Keep the lancer body readable and march around a river junction."""
        import pygame

        arquero = self.anim.cuadro("tirador", "idle", 0, 32).get_bounding_rect()
        lancero = self.anim.cuadro("artillero", "idle", 0, 32)
        cuerpo = lancero.subsurface(
            lancero.get_rect().inflate(
                -lancero.get_width() // 2, -lancero.get_height() // 2
            )
        ).get_bounding_rect()
        self.assertGreaterEqual(cuerpo.width, 0.70 * arquero.width)
        p = self.p
        c = p.convoy
        c.recorrido = ["R0-0", "R1-0"]
        c.actual, c.siguiente = "R1-0", "R1-1"
        c.progreso = 0.15
        with (
            patch.object(self.anim, "colocar") as dibuja,
            patch.object(self.anim, "cuadro", wraps=self.anim.cuadro) as cuadros,
        ):
            self.anim.columna(self.g.canvas, p, self.g.mapa.proyectar, 4, 0.03)
        puntos = [call.args[2] for call in dibuja.call_args_list]
        self.assertEqual(len(set(puntos)), 7)
        self.assertLess(puntos[-1][0], puntos[0][0])
        self.assertLess(puntos[-1][1], puntos[0][1])
        self.assertTrue(all(call.args[1] == "run" for call in cuadros.call_args_list))
