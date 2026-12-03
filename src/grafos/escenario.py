"""Scenario configuration, the two navigation graphs and deployment planning."""

from dataclasses import asdict, dataclass
from math import dist, isfinite

from .entidades import MAQUINAS, MAX_BASES, TROPAS, Puente
from .grafo import Grafo
from .terreno import Terreno


@dataclass
class Reglas:
    """Configure resources, clock, navigation and tower surveillance."""

    max_bases: int = MAX_BASES
    dinero: int = 1800
    blindaje: int = 3
    exposicion: int = 300
    impactos_area: int = 2
    alpha: float = 0.045
    beta: float = 0.04
    referencia: float = 15
    duracion_ruta: float = 284
    resistencia: int = 3
    obreros: int = 2
    reconstruccion: float = 12
    vuelos: int = 4
    flota: int = 2
    costo_vuelo: int = 90
    velocidad_aerea: float = 6

    def validar(self):
        """Reject invalid configuration before creating mutable game state."""
        for k, v in asdict(self).items():
            if type(v) not in (int, float) or not isfinite(v) or v < 0:
                raise ValueError(f"Parámetro inválido: {k}")
            if (
                k
                not in (
                    "dinero",
                    "alpha",
                    "beta",
                    "costo_vuelo",
                    "vuelos",
                    "exposicion",
                )
                and v == 0
            ):
                raise ValueError(f"{k} debe ser positivo")
        for k in (
            "max_bases",
            "dinero",
            "resistencia",
            "blindaje",
            "exposicion",
            "impactos_area",
            "obreros",
            "vuelos",
            "flota",
            "costo_vuelo",
        ):
            if type(getattr(self, k)) is not int:
                raise ValueError(f"{k} debe ser entero")


class Escenario:
    """Build independent river and mountain networks in shared world units."""

    def __init__(self, terreno, reglas=None, cantidades=None):
        """Calibrate the fastest unopposed river path in logical seconds."""
        self.terreno = terreno
        self.reglas = reglas or Reglas()
        self.reglas.validar()
        self.cantidades = dict(
            cantidades
            if cantidades is not None
            else {"tanque": 6, "camion": 6, "robot": 9}
        )
        if (
            not self.cantidades
            or set(self.cantidades) - MAQUINAS.keys()
            or not all(
                type(n) is int and 0 <= n <= 500 for n in self.cantidades.values()
            )
            or not sum(self.cantidades.values())
        ):
            raise ValueError("Convoy inválido")
        self.gm, self.ge = Grafo(), Grafo()
        for v, p in terreno.rios.items():
            self.gm.agregar(v, p)
        for a, b in terreno.tramos:
            self.gm.conectar(a, b, (a, b, dist(terreno.rios[a], terreno.rios[b])))
        largo, self.ruta_inicial = self.gm.ruta(
            terreno.entrada, terreno.salida, lambda e: e[2]
        )
        self.velocidad = largo / self.reglas.duracion_ruta
        for v, d in terreno.sitios.items():
            self.ge.agregar(v, d)
        self.puentes = {}
        for a, b in terreno.caminos:
            da, db = terreno.sitios[a], terreno.sitios[b]
            largo = dist(da["p"], db["p"])
            vida = self.reglas.resistencia if da["monte"] != db["monte"] else 0
            camino = Puente(a, b, largo / 2, largo / 5, vida, vida)
            self.ge.conectar(a, b, camino)
            if vida:
                self.puentes[f"{a}/{b}"] = camino
        self.arbol, self.acceso = self.ge.arbol("CG", lambda e: e.pie)
        self.vigilancia = {}
        for v, d in terreno.sitios.items():
            self.vigilancia[v] = {
                i
                for i, (a, b) in enumerate(terreno.tramos)
                if dist(
                    d["p"],
                    tuple(
                        (x + y) / 2 for x, y in zip(terreno.rios[a], terreno.rios[b])
                    ),
                )
                <= d["radio"]
            }
        self.longitudes = [self.gm.vertices[a].vecinos[b][2] for a, b in terreno.tramos]
        self.propuesta = self.recomendar()

    def recomendar(self):
        """Choose positive marginal coverage with tree cost and lexical ties."""
        elegidas, cubiertos = [], set()
        while len(elegidas) < self.reglas.max_bases:
            opciones = []
            for v in self.acceso.keys() - {"CG"} - set(elegidas):
                nuevos = self.vigilancia[v] - cubiertos
                suma = sum(self.longitudes[i] for i in sorted(nuevos))
                if suma:
                    opciones.append(
                        (
                            -suma / (1 + self.acceso[v] / self.reglas.referencia),
                            self.acceso[v],
                            v,
                        )
                    )
            if not opciones:
                break
            v = min(opciones)[2]
            elegidas.append(v)
            cubiertos.update(self.vigilancia[v])
        return elegidas

    def exportar(self):
        """Serialize both networks, the generation seed and balance parameters."""
        return {
            "version": self.terreno.version,
            "terreno": self.terreno.exportar(),
            "reglas": asdict(self.reglas),
            "convoy": self.cantidades,
            "unidades": {k: list(v) for k, v in TROPAS.items()},
        }

    @classmethod
    def importar(cls, datos):
        """Load a versioned scenario and reject inconsistent geography."""
        import json

        t = datos["terreno"]
        terreno = Terreno(t["semilla"], t["columnas"], t["filas"], datos["version"])
        if datos.get("unidades") != {k: list(v) for k, v in TROPAS.items()}:
            raise ValueError(
                "Las especialidades deben respetar las reglas del escenario."
            )
        if json.loads(json.dumps(terreno.exportar())) != json.loads(json.dumps(t)):
            raise ValueError("El terreno y los grafos no coinciden con la semilla.")
        reglas = {
            "blindaje": 1,
            "exposicion": 0,
            "impactos_area": 1500,
            **datos["reglas"],
        }
        return cls(terreno, Reglas(**reglas), datos["convoy"])
