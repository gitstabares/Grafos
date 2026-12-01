"""Independent weighted graph with stable undirected relationships."""

from dataclasses import dataclass, field
from heapq import heappop, heappush
from itertools import count
from math import inf


@dataclass
class Vertice:
    """Store a vertex payload and the edges to each neighbor."""

    datos: object
    vecinos: dict = field(default_factory=dict)


class Grafo:
    """Undirected adjacency dictionary with caller-defined edge costs."""

    def __init__(self):
        """Start with no vertices or edges."""
        self.vertices = {}

    def agregar(self, clave, datos):
        """Insert one uniquely identified vertex."""
        if clave in self.vertices:
            raise ValueError("Vértice duplicado")
        self.vertices[clave] = Vertice(datos)

    def conectar(self, a, b, datos):
        """Share one edge record between both endpoints."""
        if a == b or b in self.vertices[a].vecinos:
            raise ValueError("Conexión inválida")
        self.vertices[a].vecinos[b] = self.vertices[b].vecinos[a] = datos

    def ruta(self, inicio, fin, peso, evitar=None):
        """Find the least-cost route using Dijkstra.

        Args:
            inicio: Origin key.
            fin: Destination key.
            peso: Edge cost function; None excludes an edge.
            evitar: Neighbor to exclude on the first step.

        Returns:
            A cost and ordered vertex list, or infinity and an empty list.
        """
        orden = count()
        cola = [(0, next(orden), inicio)]
        costos = {inicio: 0}
        padre = {}
        while cola:
            costo, _, u = heappop(cola)
            if costo != costos[u]:
                continue
            if u == fin:
                ruta = [u]
                while u in padre:
                    u = padre[u]
                    ruta.append(u)
                return costo, ruta[::-1]
            for v, arista in self.vertices[u].vecinos.items():
                if u == inicio and v == evitar:
                    continue
                valor = peso(arista)
                if valor is None:
                    continue
                if valor < 0:
                    raise ValueError("Peso negativo")
                if costo + valor < costos.get(v, inf):
                    costos[v] = costo + valor
                    padre[v] = u
                    heappush(cola, (costos[v], next(orden), v))
        return inf, []

    def arbol(self, raiz, peso):
        """Return Prim edges and accumulated root distances in the reachable tree."""
        pendientes = []
        orden = count()
        distancias = {raiz: 0}
        aristas = []
        actual = raiz
        while True:
            for v, arista in self.vertices[actual].vecinos.items():
                valor = peso(arista)
                if v not in distancias and valor is not None:
                    heappush(
                        pendientes, (valor, str(actual), str(v), next(orden), actual, v)
                    )
            while pendientes:
                valor, _, _, _, u, v = heappop(pendientes)
                if v not in distancias:
                    break
            else:
                return aristas, distancias
            distancias[v] = distancias[u] + valor
            aristas.append((u, v))
            actual = v
