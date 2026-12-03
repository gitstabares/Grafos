"""Deterministic fixed-step simulation and validated player commands."""

from math import dist

from .entidades import (
    MAQUINAS,
    PASOS_POR_SEGUNDO,
    TROPAS,
    Ataque,
    Base,
    Convoy,
    Helicoptero,
    Soldado,
    SoldadoEnemigo,
    Traslado,
)


class Partida:
    """Coordinate the convoy, logistics, engineering, combat and economy."""

    PASO = 1 / PASOS_POR_SEGUNDO

    def __init__(self, escenario):
        """Initialize a new deployment on an unused scenario."""
        self.e = escenario
        r = escenario.reglas
        self.bases, self.soldados, self.viajes = {}, {}, []
        enemigos = []
        for tipo in MAQUINAS:
            for _ in range(escenario.cantidades.get(tipo, 0)):
                enemigos.append(
                    SoldadoEnemigo(
                        len(enemigos) + 1, tipo, MAQUINAS[tipo][0] * r.blindaje
                    )
                )
        self.convoy = Convoy(
            enemigos, escenario.terreno.entrada, sum(u.vida for u in enemigos)
        )
        self.heli = Helicoptero(r.vuelos, r.flota, r.velocidad_aerea, r.costo_vuelo)
        self.dinero = r.dinero
        self.tick = 0
        self.fase = "preparacion"
        self.ordenes = []
        self.mensaje = "Elige tus puestos en las montañas."

    @property
    def tiempo(self):
        """Return logical time in seconds."""
        return self.tick / PASOS_POR_SEGUNDO

    def presentes(self, lugar):
        """Return all personnel physically present at one site."""
        return [s for s in self.soldados.values() if s.lugar == lugar]

    def libres(self, lugar):
        """Count unreserved tower slots; headquarters has unlimited space."""
        return (
            1000000
            if lugar == "CG"
            else 3 - len(self.presentes(lugar)) - self.bases[lugar].reservas
        )

    def ordenar(self, accion, *args):
        """Validate a command, apply it atomically and journal successful orders.

        Args:
            accion: One of the explicit command names below.
            args: Identifiers, specialty or travel mode required by the command.

        Raises:
            ValueError: A rule rejected the operation.
        """
        acciones = {
            "base": self._base,
            "inicio": self._inicio,
            "comprar": self._comprar,
            "mover": self._mover,
            "reparar": self._reparar,
        }
        if (
            accion not in acciones
            or (accion in ("base", "inicio")) != (self.fase == "preparacion")
            or self.fase not in ("preparacion", "combate")
        ):
            raise ValueError("Orden fuera de fase")
        acciones[accion](*args)
        self.ordenes.append([self.tick, accion, *args])

    def _base(self, v):
        """Toggle a reachable mountain candidate during deployment."""
        if v in self.bases:
            del self.bases[v]
        elif (
            v in self.e.acceso
            and v != "CG"
            and len(self.bases) < self.e.reglas.max_bases
        ):
            self.bases[v] = Base(v)
        else:
            raise ValueError("Elige un puesto libre dentro del límite.")

    def _inicio(self):
        """Lock the deployment and start the first committed river leg."""
        if not self.bases:
            raise ValueError("Coloca al menos una base.")
        self.fase = "combate"
        self._navegar()

    def _comprar(self, tipo):
        """Recruit one unit at headquarters for the published price."""
        if tipo not in TROPAS or self.dinero < TROPAS[tipo][0]:
            raise ValueError("Créditos insuficientes o especialidad inválida.")
        self.dinero -= TROPAS[tipo][0]
        i = len(self.soldados) + 1
        self.soldados[i] = Soldado(i, tipo)
        self.mensaje = f"Soldado {i} reclutado en CG."

    def _mover(self, ids, destino, modo):
        """Reserve a destination and begin a ground trip or air operation."""
        limite = {"pie": 1, "moto": 2, "aire": 4}.get(modo, 0)
        if (
            not 1 <= len(ids) <= limite
            or len(set(ids)) != len(ids)
            or any(i not in self.soldados for i in ids)
        ):
            raise ValueError(f"Selecciona entre 1 y {limite} soldados distintos.")
        grupo = [self.soldados[i] for i in ids]
        origen = grupo[0].lugar
        if not origen or any(s.ocupado or s.lugar != origen for s in grupo):
            raise ValueError(
                "Los pasajeros deben estar disponibles en el mismo origen."
            )
        if destino == origen or destino not in {*self.bases, "CG"}:
            raise ValueError("Elige otra base o el cuartel como destino.")
        viaje = Traslado(list(ids), modo, origen, destino)
        if modo == "aire":
            if (
                self.heli.usos == 0
                or self.dinero < self.heli.costo
                or sum(v.modo == "aire" for v in self.viajes) >= self.heli.flota
            ):
                raise ValueError("Sin helicóptero, usos o créditos disponibles.")
            self._vuelo(viaje, destino)
            self.heli.usos -= 1
            self.dinero -= self.heli.costo
        else:
            if self.libres(destino) < len(ids) or not self._tramo(viaje):
                raise ValueError("Sin plazas o sin camino habilitado.")
            viaje.plazas = len(ids)
            if destino in self.bases:
                self.bases[destino].reservas += viaje.plazas
        for s in grupo:
            s.lugar = None
        self.viajes.append(viaje)
        self.mensaje = f"Traslado de {origen} a {destino} confirmado."

    def _tramo(self, v):
        """Commit the next usable ground edge or wait at the current vertex."""
        _, ruta = self.e.ge.ruta(v.actual, v.destino, lambda e: e.tiempo(v.modo))
        if len(ruta) < 2:
            return False
        v.siguiente = ruta[1]
        v.duracion = v.restante = (
            self.e.ge.vertices[v.actual].vecinos[v.siguiente].tiempo(v.modo)
        )
        return True

    def _vuelo(self, v, destino):
        """Reserve the available seats before a direct Euclidean flight."""
        v.siguiente = destino
        v.plazas = min(len(v.ids), self.libres(destino))
        if destino in self.bases:
            self.bases[destino].reservas += v.plazas
        t = self.e.terreno.sitios
        v.duracion = v.restante = (
            dist(t[v.actual]["p"], t[destino]["p"]) / self.heli.velocidad
        )

    def _descargar(self, v, n):
        """Transfer reserved passengers into one physical position."""
        if v.actual in self.bases:
            self.bases[v.actual].reservas -= n
        for i in v.ids[:n]:
            self.soldados[i].lugar = v.actual
            self.soldados[i].listo = self.tiempo + self.PASO
        del v.ids[:n]

    def _transportes(self):
        """Finish committed crossings, then choose future legs after all wear."""
        for v in list(self.viajes):
            if v.siguiente is None:
                continue
            v.restante -= self.PASO
            if v.restante > 1e-8:
                continue
            if v.modo == "moto":
                e = self.e.ge.vertices[v.actual].vecinos[v.siguiente]
                if e.vida:
                    e.vida -= 1
                    if not e.vida:
                        self.mensaje = (
                            f"Puente {e.a}/{e.b} caído. En espera de cuadrilla."
                        )
            v.actual, v.siguiente = v.siguiente, None
            if v.modo == "aire":
                self._descargar(v, v.plazas)
                if v.ids:
                    posibles = [u for u in self.bases if self.libres(u) > 0]
                    puntos = self.e.terreno.sitios
                    u = min(
                        posibles,
                        key=lambda u: (dist(puntos[u]["p"], puntos[v.actual]["p"]), u),
                        default="CG",
                    )
                    self._vuelo(v, u)
            elif v.actual == v.destino:
                self._descargar(v, v.plazas)
            if not v.ids:
                self.viajes.remove(v)
        for v in self.viajes:
            if v.siguiente is None:
                self._tramo(v)

    def _reparar(self, clave):
        """Assign available headquarters workers for a timed bridge repair."""
        e = self.e.puentes.get(clave)
        grupo = [s for s in self.presentes("CG") if not s.ocupado][
            : self.e.reglas.obreros
        ]
        if not e or e.vida or e.equipo or len(grupo) < self.e.reglas.obreros:
            raise ValueError(
                f"Necesitas un puente caído y {self.e.reglas.obreros} soldados libres en CG."
            )
        e.equipo = [s.id for s in grupo]
        e.obra = self.tiempo + self.e.reglas.reconstruccion
        for s in grupo:
            s.ocupado = True
        self.mensaje = f"Reconstrucción de {clave} en curso."

    def _ingenieria(self):
        """Release assigned workers and restore each bridge at its deadline."""
        for clave, e in self.e.puentes.items():
            if (
                not e.vida
                and not e.equipo
                and (
                    sum(not s.ocupado for s in self.presentes("CG"))
                    >= self.e.reglas.obreros
                )
            ):
                self._reparar(clave)
            if e.equipo and self.tiempo >= e.obra:
                for i in e.equipo:
                    self.soldados[i].ocupado = False
                e.vida, e.equipo, e.obra = e.maxima, [], 0
                self.mensaje = f"Puente {e.a}/{e.b} habilitado."

    def defensores(self, p):
        """Yield active tower soldiers whose effective range contains p."""
        for s in self.soldados.values():
            if s.lugar in self.bases:
                sitio = self.e.terreno.sitios[s.lugar]
                if dist(p, sitio["p"]) <= TROPAS[s.tipo][2] * (
                    1 + self.e.reglas.beta * sitio["altura"]
                ):
                    yield s

    def peso(self, e):
        """Compute time plus alpha times estimated damage at three samples."""
        a, b, largo = e
        p, q = self.e.terreno.rios[a], self.e.terreno.rios[b]
        medio = tuple((x + y) / 2 for x, y in zip(p, q))
        tasa = (
            sum(
                TROPAS[s.tipo][1] / TROPAS[s.tipo][3]
                for pos in (p, medio, q)
                for s in self.defensores(pos)
            )
            / 3
        )
        return largo / self.e.velocidad * (1 + self.e.reglas.alpha * tasa)

    def _navegar(self):
        """Choose the best onward route, avoiding immediate reversal if possible."""
        c = self.convoy
        _, ruta = self.e.gm.ruta(c.actual, self.e.terreno.salida, self.peso)
        if len(ruta) > 1 and ruta[1] == c.anterior:
            _, otra = self.e.gm.ruta(
                c.actual, self.e.terreno.salida, self.peso, c.anterior
            )
            ruta = otra or ruta
        c.ruta = ruta
        c.siguiente = ruta[1] if len(ruta) > 1 else None
        c.progreso = 0
        self.mensaje = "Convoy: " + " → ".join(ruta)

    @property
    def posicion(self):
        """Interpolate the convoy on its committed corridor."""
        c = self.convoy
        a, b = (
            self.e.terreno.rios[c.actual],
            self.e.terreno.rios[c.siguiente or c.actual],
        )
        return tuple(x + (y - x) * c.progreso for x, y in zip(a, b))

    def avanzar(self):
        """Advance one logical tick; resolve attacks before exit and timeout."""
        if self.fase != "combate":
            return
        self.tick += 1
        self._ingenieria()
        self._transportes()
        c = self.convoy
        tramo = self.e.gm.vertices[c.actual].vecinos[c.siguiente]
        c.progreso = min(1, c.progreso + self.PASO * self.e.velocidad / tramo[2])
        c.avanzar_blindaje()
        for s in self.defensores(self.posicion):
            if self.tiempo + 1e-8 < s.listo or not c.unidades:
                continue
            _, dano, _, intervalo = TROPAS[s.tipo]
            blancos = (
                list(c.unidades)
                if s.tipo == "artillero"
                else [min(c.unidades, key=lambda u: (u.vida, u.id))]
            )
            for unidad in c.recibir(blancos, dano, self.e.reglas):
                self.dinero += MAQUINAS[unidad.tipo][1]
            s.ultimo_ataque = Ataque(
                self.tiempo, self.e.terreno.sitios[s.lugar]["p"], self.posicion
            )
            s.listo = self.tiempo + intervalo
        if not c.unidades:
            self.fase = "Victoria por eliminación"
        elif c.progreso == 1 and c.siguiente == self.e.terreno.salida:
            self.fase = "Derrota: el convoy llegó a la salida"
        elif self.tick >= 3000:
            self.fase = "Victoria por resistencia"
        elif c.progreso == 1:
            c.anterior, c.actual = c.actual, c.siguiente
            c.recorrido.append(c.actual)
            self._navegar()
