"""Procedural watershed shared by map presentation and navigation."""

from math import dist
from random import Random


class Terreno:
    """Build mountain polygons bounded by the same segments used by the convoy."""

    def __init__(self, semilla, columnas=3, filas=2, version=2):
        """Generate a jittered planar grid with mountain sites inside each face."""
        if type(semilla) is not int or not (2 <= columnas <= 5 and 2 <= filas <= 4):
            raise ValueError("Dimensiones o semilla inválidas")
        if version not in (1, 2):
            raise ValueError("Versión de escenario desconocida")
        self.version = version
        self.semilla = semilla
        self.columnas, self.filas = columnas, filas
        azar = Random(semilla)
        self.rios, self.tramos, self.montes, self.sitios = {}, [], {}, {}
        for y in range(filas + 1):
            for x in range(columnas + 1):
                px = (
                    4
                    + (x + (azar.uniform(-0.23, 0.23) if 0 < x < columnas else 0))
                    * 112
                    / columnas
                )
                py = (
                    4
                    + (y + (azar.uniform(-0.24, 0.24) if 0 < y < filas else 0))
                    * 72
                    / filas
                )
                nodo = self.nudo(x, y)
                self.rios[nodo] = (round(px, 3), round(py, 3))
                if x:
                    self.tramos.append((self.nudo(x - 1, y), nodo))
                if y:
                    self.tramos.append((self.nudo(x, y - 1), nodo))
        self.entrada, self.salida = self.nudo(0, 0), self.nudo(columnas, filas)
        self.caminos = []
        for y in range(filas):
            for x in range(columnas):
                i = y * columnas + x
                poligono = [
                    self.rios[self.nudo(a, b)]
                    for a, b in ((x, y), (x + 1, y), (x + 1, y + 1), (x, y + 1))
                ]
                self.montes[i] = poligono
                for j, t in enumerate((0.32, 0.69)):
                    sitio = self.sitio(i, j)
                    q = azar.uniform(0.36, 0.64)
                    pesos = [(1 - t) * (1 - q), t * (1 - q), t * q, (1 - t) * q]
                    punto = tuple(
                        round(sum(p[k] * w for p, w in zip(poligono, pesos)), 3)
                        for k in (0, 1)
                    )
                    self.sitios[sitio] = {
                        "p": punto,
                        "monte": i,
                        "altura": azar.randint(4, 10),
                        "radio": 24,
                    }
                self.caminos.append((self.sitio(i, 0), self.sitio(i, 1)))
                if x:
                    self.caminos.append((self.sitio(i - 1, 1), self.sitio(i, 0)))
                if y:
                    self.caminos.append((self.sitio(i - columnas, 1), self.sitio(i, 0)))

        if version == 2:
            central = min(
                self.sitios, key=lambda v: (dist(self.sitios[v]["p"], (60, 40)), v)
            )
            if central != "CG":
                nombres = {"CG": "A1", central: "CG"}
                self.sitios = {
                    nombres.get(v, v): datos for v, datos in self.sitios.items()
                }
                self.caminos = [
                    (nombres.get(a, a), nombres.get(b, b)) for a, b in self.caminos
                ]

    @staticmethod
    def nudo(x, y):
        """Name a river junction by grid coordinates."""
        return f"R{x}-{y}"

    @staticmethod
    def sitio(i, j):
        """Name two deployment sites per mountain, including headquarters."""
        return "CG" if i == j == 0 else f"{chr(65 + i)}{j + 1}"

    def exportar(self):
        """Describe both generated graphs in JSON-compatible scenario data."""
        return {
            "semilla": self.semilla,
            "columnas": self.columnas,
            "filas": self.filas,
            "entrada": self.entrada,
            "salida": self.salida,
            "cuartel": "CG",
            "gm": {
                "vertices": self.rios,
                "aristas": [
                    [a, b, dist(self.rios[a], self.rios[b])] for a, b in self.tramos
                ],
            },
            "ge": {
                "vertices": self.sitios,
                "aristas": [
                    [a, b, self.sitios[a]["monte"] != self.sitios[b]["monte"]]
                    for a, b in self.caminos
                ],
            },
        }
