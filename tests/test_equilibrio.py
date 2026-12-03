"""Play actual deployment and transport orders against the default armour."""

from math import dist
from statistics import median
from unittest import TestCase

from grafos.escenario import Escenario
from grafos.partida import Partida
from grafos.terreno import Terreno


def jugar(semilla, aislado=False):
    """Defend the initial route, reinforcing occupied sectors every ten seconds."""
    e = Escenario(Terreno(semilla))
    p = Partida(e)
    sitios = e.terreno.sitios

    def distancia(v, punto):
        """Measure distance from a mountain post to a river position."""
        return dist(sitios[v]["p"], punto)

    candidatos = [v for v in sitios if v != "CG"]
    for nodo in e.ruta_inicial:
        objetivo = e.terreno.rios[nodo]
        puesto = min(candidatos, key=lambda v: distancia(v, objetivo))
        if puesto not in p.bases and len(p.bases) < e.reglas.max_bases:
            p.ordenar("base", puesto)
    p.ordenar("inicio")
    bases = list(p.bases)
    for i in range(1 if aislado else 6):
        p.ordenar("comprar", "artillero" if aislado else "tirador")
        destino = bases[i % len(bases)]
        if p.libres(destino):
            p.ordenar("mover", [i + 1], destino, "moto")
    while p.fase == "combate":
        if not aislado and p.tick % 100 == 0:
            reforzar(p, distancia)
        p.avanzar()
    return p


def reforzar(p, distancia):
    """Spend earned credits and transfer soldiers toward the committed leg."""

    def ruta(origen, destino):
        """Check that a motorcycle can reach the destination."""
        return p.e.ge.ruta(origen, destino, lambda ar: ar.tiempo("moto"))[1]

    if p.dinero >= 300:
        for v in sorted(p.bases, key=lambda v: distancia(v, p.posicion)):
            if p.libres(v) and ruta("CG", v):
                p.ordenar("comprar", "tirador")
                p.ordenar("mover", [max(p.soldados)], v, "moto")
                break
    meta = p.e.terreno.rios[p.convoy.siguiente]
    objetivo = tuple(0.55 * a + 0.45 * b for a, b in zip(p.posicion, meta))
    orden = sorted(p.bases, key=lambda v: distancia(v, objetivo))
    for v in orden:
        if p.libres(v):
            for u in reversed(orden):
                grupo = [s.id for s in p.presentes(u) if not s.ocupado]
                if (
                    grupo
                    and distancia(u, objetivo) >= max(28, distancia(v, objetivo) + 9)
                    and ruta(u, v)
                ):
                    p.ordenar("mover", grupo[: min(2, p.libres(v))], v, "moto")
                    break


class Equilibrio(TestCase):
    def test_cincuenta_mapas(self):
        tiempos = []
        for semilla in range(50):
            p = jugar(semilla)
            if not p.convoy.vida:
                tiempos.append(p.tiempo)
            self.assertGreater(jugar(semilla, aislado=True).convoy.vida, 0)
        self.assertGreaterEqual(len(tiempos), 10)
        self.assertTrue(260 <= median(tiempos) <= 280)

    def test_escenarios_anteriores(self):
        e = Escenario(Terreno(10))
        datos = e.exportar()
        for clave in ("blindaje", "exposicion", "impactos_area"):
            del datos["reglas"][clave]
        p = Partida(Escenario.importar(datos))
        self.assertEqual(p.convoy.vida_maxima, 2250)
        blancos = list(p.convoy.unidades)
        p.convoy.recibir(blancos, 100, p.e.reglas)
        self.assertEqual(p.convoy.vida, 600)
