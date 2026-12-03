# Río Bastión

Juego de estrategia en tiempo real para un jugador, basado en *La derrota del dictador General P. Tardo*. El convoy navega por los ríos que separan las montañas. Desde el cuartel general (CG) puedes enviar tropas a las bases de altura para interceptarlo. Ganas si destruyes el convoy o si ninguna máquina alcanza la salida en cinco minutos de simulación.

## Ejecutar

Con Python 3.13 y [uv](https://docs.astral.sh/uv/), desde la raíz del repositorio:

```sh
uv sync
uv run grafos
```

También puedes instalar el proyecto en un entorno virtual de Python 3.13 con `python -m pip install .` y ejecutar `grafos`. La ventana arranca con la resolución nativa que comunica SDL mediante `pygame.display.get_desktop_sizes()`. El selector de archivos usa Tk cuando está disponible y permite introducir la ruta en el propio juego como alternativa.

## Jugar una partida

1. Elige **Nueva partida** para generar una cuenca, o **Cargar JSON** para abrir un escenario o continuar un guardado. En **Opciones** puedes ajustar los tres controles de volumen, la resolución y el modo de ventana. **Cómo jugar** abre el tutorial.
2. Durante la preparación pulsa las casas de las montañas para colocar o retirar entre una y cinco bases. El CG es fijo. Puedes aplicar la distribución recomendada y modificarla. Activa **Árbol y vigilancia** para ver el árbol en dorado y los tramos vigilados en turquesa. Pulsa **Iniciar defensa** cuando estés listo.
3. Compra soldados en el CG. Selecciona uno o varios por su número, pulsa una base como destino y elige **A pie**, **Burro** o **Dragón**. Para recoger soldados de otra base, púlsala y elige **Usar destino como origen** antes de seleccionar los pasajeros y su nuevo destino. Cada base admite tres soldados entre presentes y plazas reservadas.
4. Los soldados atacan automáticamente al llegar. Las barras sobre los puentes indican su resistencia. Pulsa una barra para consultar su valor y solicitar una reparación. Mantén personal libre en el CG para las obras. Los iconos sobre cada base indican la especialidad y el número de efectivos presentes.
5. Usa **Pausa**, **0.5×**, **1×** o **2×** para regular el reloj. Espacio alterna entre pausa y 1×. Puedes guardar en JSON durante la preparación o el combate. Volver al menú suspende el reloj y **Continuar partida** retoma la sesión.

## Mecánicas y responsabilidades

| Mecánica | Entidades y reglas |
|---|---|
| Geografía procedural | `Terreno` genera las confluencias, cauces y polígonos montañosos con una semilla. Los puestos son puntos interiores de cada polígono. `Mapa` dibuja terrazas y vegetación sobre esas mismas coordenadas. |
| Dos redes superpuestas | `Escenario` construye el grafo elevado (GE) de las tropas y el fluvial (GM) del convoy. `Grafo` conserva por vértice sus datos y un diccionario de vecinos. Los dos sentidos de cada conexión comparten el mismo objeto. |
| Preparación | `Grafo.arbol` aplica Prim al componente del CG con el tiempo a pie. Desempata por identificadores de los extremos. `Escenario.recomendar` prioriza la longitud de río recién cubierta dividida por `1 + distancia_en_árbol / referencia`. En empate gana la menor distancia y luego el identificador. El radio de vigilancia se mide hasta el punto medio del corredor. |
| Transporte terrestre | `Partida`, `Base`, `Soldado` y `Traslado` validan disponibilidad, ruta y plazas antes de partir. Dijkstra usa tiempos del medio elegido. A pie viaja una persona y en burro hasta dos. Ambos medios son gratuitos. Los viajeros no atacan. |
| Puentes | Los caminos de una misma montaña son permanentes. Entre montañas se cruza por un `Puente`. Cada burro que termina un cruce consume un punto de los tres iniciales. Los cruces ya comenzados terminan. En el siguiente vértice se busca otra ruta o se espera la reapertura. |
| Reconstrucción | `Partida` asigna dos soldados libres del CG al puente caído y los retiene durante 12 segundos. Se puede ordenar la obra desde su barra. Si se deja pendiente, la cuadrilla se asigna automáticamente en cuanto hay personal. Se recupera la resistencia máxima. |
| Transporte aéreo | `Helicoptero` gestiona dos operaciones simultáneas y cuatro usos totales. Cada operación cuesta 90 créditos y lleva hasta cuatro soldados a velocidad constante. El excedente vuela a la torre con plazas más próxima al punto de descarga, desempatando por identificador, y vuelve al CG si se agotan las plazas. Los tramos adicionales pertenecen al mismo vuelo. |
| Combate y economía | `Soldado` ataca desde una base con alcance multiplicado por `1 + beta × altura`. Infantería y francotirador eligen al enemigo de menor vida y desempatan por ID. El artillero alcanza a toda la formación. Cada `SoldadoEnemigo` tiene vida y recompensa individuales. El presupuesto inicial es de 1800 créditos. |
| Convoy reactivo | `Convoy` compromete un corredor por decisión. `Partida` estima el daño por segundo en inicio, mitad y final. Dijkstra minimiza el tiempo más `alpha × daño potencial`. Al llegar a una intersección evita el retroceso inmediato cuando hay otra ruta. |
| Reloj y desenlace | `GameManager` traduce el tiempo real a pasos de 0,1 s para `Partida`. El recorrido más rápido sin defensa dura unos 284 s a 1×. Si coinciden eventos se resuelven primero los ataques, después la llegada y por último el límite de 300 s. |
| Interfaz y persistencia | `GameManager`, `Mapa` y `Atlas` controlan menús, sonido, escala, selección y capas. `archivo` reconstruye el dominio desde un escenario o un historial de órdenes. La simulación y sus algoritmos se pueden ejecutar sin importar Pygame. |

| Especialidad | Compra | Daño | Alcance base | Intervalo |
|---|---:|---:|---:|---:|
| Infantería | 100 | 10 | 5 | 1 s |
| Francotirador | 300 | 50 | 20 | 2 s |
| Artillero | 500 | 100 | 15 | 5 s |

| Enemigo | Vida | Recompensa |
|---|---:|---:|
| Tanque | 600 | 150 |
| Camión | 300 | 100 |
| Robot | 150 | 50 |

## Escenarios y guardados JSON

Abre [Estuario](scenarios/estuario.json) para jugar con seis montañas y 21 máquinas, o [Delta](scenarios/delta.json) para jugar con doce montañas y 30 máquinas. Cada archivo contiene la versión, el terreno (semilla, dimensiones, GE, GM, CG, entrada y salida), la tabla de unidades, las cantidades del convoy y los parámetros de las reglas. Las coordenadas se expresan en unidades de mundo y los tiempos en segundos lógicos. La geometría guardada se valida contra la semilla para que el dibujo y las rutas coincidan.

Un guardado contiene el escenario completo, el paso de reloj, la velocidad y las órdenes aceptadas con su instante. Al cargarlo se reproducen las órdenes hasta ese paso, incluidos viajes, reservas, obras y daños. Los ajustes de sonido y pantalla pertenecen a la sesión. Para cambiar el límite predeterminado de bases de las partidas nuevas, edita `MAX_BASES` en [entidades.py](src/grafos/entidades.py). Los escenarios guardados conservan su propio `reglas.max_bases`.

## Animación, selección y sonido

El CG ocupa el puesto de montaña más cercano al centro del mapa. Los escenarios nuevos y los dos ejemplos usan el formato 2. Al abrir un JSON de versión 1 se conserva la distribución original para que las órdenes guardadas sigan refiriéndose a las mismas bases y puentes.

En las edificaciones se reproduce **Idle**. Cada ataque confirmado inicia **Attack** o **Shoot**, según la especialidad. El arquero lanza una flecha visible hacia la posición atacada. El daño se aplica en el instante lógico del ataque. A pie se reproduce **Run** mientras se recorre un tramo y **Idle** al quedar detenido. El burro representa la moto y el dragón representa el helicóptero. Los pasajeros se dibujan sobre la montura hasta que desembarcan, incluso en los tramos de redistribución. La columna alterna personajes vivos de cada tipo y sigue el cauce incluso al doblar una esquina.

El borde dorado identifica el destino, las tropas seleccionadas y la barra del puente elegido. En preparación también distingue las bases colocadas. Un aro turquesa señala el origen activo. La barra inferior muestra los puntos de vida actuales del convoy sobre su total inicial, incluidos los daños parciales a una máquina.

El menú, las opciones y el tutorial reproducen [Medieval 5](https://opengameart.org/content/medieval-5), de Tozan. La preparación y la partida reproducen [War Theme](https://opengameart.org/content/war-theme), de Spring Spring. Ambas pistas se repiten y respetan el volumen maestro y musical. Para cambiarlas, sustituye `src/grafos/assets/menu.ogg` y `batalla.ogg` por archivos Ogg Vorbis. Las hojas de Tiny Swords se distribuyen en tiras horizontales con celdas de 128 × 128 y de 256 × 256 para el lancero. El burro y el dragón son PNG transparentes de 64 × 64. Véanse los [créditos](src/grafos/assets/CREDITOS.txt).

## Arquitectura y bibliotecas

| Capa | Módulos | Responsabilidad |
|---|---|---|
| Geografía y planificación | `terreno`, `grafo`, `escenario` | Generación reproducible, datos de adyacencia, algoritmos y validación de escenarios. |
| Simulación | `entidades`, `partida` | Reloj fijo, órdenes, logística y combate. Cada ataque registra instante, origen y blanco. Cada viaje conserva la duración y el tiempo restante del tramo actual. |
| Persistencia | `archivo` | Lectura y guardado atómico de JSON, reconstrucción de viajes, ataques y reservas mediante reproducción determinista. |
| Presentación | `main`, `mapa`, `animacion` | `GameManager` procesa eventos y audio. `Mapa` proyecta el terreno y `Animador` selecciona, orienta y reutiliza fotogramas. El tiempo fraccionario entre pasos suaviza los desplazamientos. La pausa congela las animaciones tácticas. |

**Pygame es la única dependencia externa de ejecución.** La biblioteca estándar aporta `dataclasses` para las entidades, `heapq` e `itertools` para las colas de prioridad, `math` para distancias y orientación, `random` y `secrets` para las semillas, `functools` para asociar acciones a controles, y `json`, `pathlib` y `tempfile` para persistencia y recursos. `tkinter` proporciona el selector de archivos cuando está disponible. Las pruebas usan `unittest` y `unittest.mock`.

## Equilibrio, escala y marcha del convoy

| Cambio | Responsabilidad en el código |
|---|---|
| Vida y daño | `Reglas`, en el módulo `escenario`, guarda los parámetros de cada partida. `Partida` inicializa las máquinas con su vida base multiplicada por `blindaje` (3). `Convoy.recibir` distribuye cada descarga, descuenta vida y devuelve las bajas. `Partida` paga las recompensas una sola vez. |
| Escala del cuerpo | Las tiras de Tiny Swords mantienen el mismo centro y la misma escala en todos los estados de cada personaje. `Animador.cuadro` obtiene el ancho de celda de la propia hoja y escala el cuerpo con el arquero como referencia. El lienzo mayor del lancero conserva la lanza extendida. La misma regla se usa al esperar, atacar, caminar y viajar montado. |
| Longitud y movimiento | Las partidas nuevas empiezan con 6 tanques, 6 camiones y 9 robots. `Convoy.recorrido` registra las intersecciones ya cruzadas. `Animador.columna` muestra hasta siete supervivientes, espaciados 2,7 unidades a lo largo de ese recorrido. Los personajes aparecen por la entrada, giran siguiendo a la cabeza y usan **Run** con fases individuales. La posición táctica para el cálculo del combate sigue siendo la de la formación. |

El artillero conserva su ataque de área. El daño total de una descarga equivale como máximo a dos impactos completos (`impactos_area`) y se distribuye entre los blancos vivos. El blindaje admite daño a una tasa de vida máxima dividida por `exposicion` (300 segundos). Empieza con cinco segundos de margen y acumula hasta un minuto durante los intervalos de poco fuego. Si se supera ese margen, penetra el 10 % del exceso, redondeado hacia abajo. Concentrar tropas y mantener cubierto el siguiente tramo sigue acelerando la eliminación. Los archivos anteriores sin estos parámetros se reproducen con su equilibrio original.

**Calibración a velocidad 1×.** La prueba `test_cincuenta_mapas` juega las semillas 0–49 en mapas de seis montañas mediante órdenes normales. Despliega seis arqueros, gasta las recompensas en refuerzos y reevalúa los traslados cada diez segundos. Obtuvo 10 victorias por eliminación con una mediana de **4:28**, 16 por resistencia y 24 llegadas enemigas. En una segunda pasada, un artillero aislado en el primer puesto dejó supervivientes en los 50 mapas. El resultado depende del terreno y de las órdenes del jugador.

## Pruebas

```sh
uv run python -m compileall -q src tests
uv run python -m unittest discover -s tests -v
```

La suite comprueba rutas mínimas, despliegue, geometría, cruces simultáneos, reparaciones, plazas, redistribución aérea, combate, desenlaces y guardado en vuelo. La prueba de interfaz envía eventos de ratón a Pygame con los controladores de vídeo y audio de prueba de SDL.
