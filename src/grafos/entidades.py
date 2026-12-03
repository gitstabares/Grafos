"""Units and mutable entities in the river campaign."""

from dataclasses import dataclass, field

TROPAS = {
    "infanteria": (100, 10, 5, 1),
    "tirador": (300, 50, 20, 2),
    "artillero": (500, 100, 15, 5),
}
MAQUINAS = {"tanque": (200, 150), "camion": (100, 100), "robot": (50, 50)}
MAX_BASES = 5


@dataclass(frozen=True)
class Ataque:
    """Record the instant and world coordinates of an actual combat strike."""

    tiempo: float
    origen: tuple
    blanco: tuple


@dataclass
class Soldado:
    """Represent a defender at a vertex, in transit or assigned to a repair."""

    id: int
    tipo: str
    lugar: str | None = "CG"
    listo: float = 0
    ocupado: bool = False
    ultimo_ataque: Ataque | None = None


@dataclass
class SoldadoEnemigo:
    """Represent independent resistance and a single bounty in the convoy."""

    id: int
    tipo: str
    vida: int


@dataclass
class Base:
    """Track a fixed tower and its confirmed incoming reservations."""

    lugar: str
    reservas: int = 0


@dataclass
class Puente:
    """Retain an identity, durability and optional reconstruction deadline."""

    a: str
    b: str
    pie: float
    moto: float
    maxima: int
    vida: int
    obra: float = 0
    equipo: list = field(default_factory=list)

    def tiempo(self, medio):
        """Return enabled travel time or None when closed to new traffic."""
        if self.maxima and not self.vida:
            return None
        return self.pie if medio == "pie" else self.moto


@dataclass
class Traslado:
    """Own passengers and the currently committed ground or air leg."""

    ids: list
    modo: str
    actual: str
    destino: str
    siguiente: str | None = None
    restante: float = 0
    plazas: int = 0
    duracion: float = 0


@dataclass
class Helicoptero:
    """Track the shared aircraft fleet and remaining paid operations."""

    usos: int
    flota: int
    velocidad: float
    costo: int


@dataclass
class Convoy:
    """Store the formation's shared river leg and individual machines."""

    unidades: list
    actual: str
    vida_maxima: int
    anterior: str | None = None
    siguiente: str | None = None
    progreso: float = 0
    ruta: list = field(default_factory=list)

    @property
    def vida(self):
        """Return the hit points remaining across the surviving formation."""
        return sum(u.vida for u in self.unidades)
