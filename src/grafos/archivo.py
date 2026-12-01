"""Portable, deterministic JSON checkpoints without executable serialization."""

import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from .escenario import Escenario
from .partida import Partida


def guardar(path, partida, velocidad):
    """Atomically save the initial scenario and all accepted timestamped orders."""
    datos = {
        "escenario": partida.e.exportar(),
        "tick": partida.tick,
        "ordenes": partida.ordenes,
        "velocidad": velocidad,
    }
    path = Path(path)
    with NamedTemporaryFile(
        "w", encoding="utf8", dir=path.parent, delete=False
    ) as archivo:
        json.dump(datos, archivo, ensure_ascii=False, allow_nan=False)
    Path(archivo.name).replace(path)


def cargar(path):
    """Rebuild a validated scenario or replay a checkpoint up to its exact tick."""
    datos = json.loads(Path(path).read_text(encoding="utf8"))
    p = Partida(Escenario.importar(datos.get("escenario", datos)))
    tick, velocidad = datos.get("tick", 0), datos.get("velocidad", 1)
    if (
        type(tick) is not int
        or not 0 <= tick <= 3000
        or velocidad not in (0, 0.5, 1, 2)
    ):
        raise ValueError("Reloj inválido")

    def hasta(fin):
        """Advance the private candidate without mutating a currently open match."""
        if type(fin) is not int or not p.tick <= fin <= tick:
            raise ValueError("Orden fuera del reloj")
        while p.tick < fin:
            if p.fase != "combate":
                raise ValueError("Tiempo incompatible con la fase")
            p.avanzar()

    for instante, accion, *args in datos.get("ordenes", []):
        hasta(instante)
        p.ordenar(accion, *args)
    hasta(tick)
    return p, velocidad
