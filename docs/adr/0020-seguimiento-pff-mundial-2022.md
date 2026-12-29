# ADR 0020: seguimiento (tracking) de PFF FC para el Mundial 2022

Estado: Aceptado (2026-12-29). Amplía el [ADR 0016](0016-varios-torneos.md) y el [ADR 0018](0018-datos-360-de-statsbomb.md) sin editarlos.

## Contexto
Alberto quiere ver a los 22 jugadores moviéndose todo el partido, para analizar cómo presiona y se coloca cada selección con balón y sin él. StatsBomb Open Data no tiene seguimiento: sus fotos 360 son instantáneas de los jugadores que salen en cámara, sin nombre, y solo en cada evento.

PFF FC publica gratis el seguimiento de todo el Mundial 2022 (hay que pedir acceso en su web y descargarlo): un `{game_id}.jsonl.bz2` por partido, a 29,97 fotogramas por segundo, con los 22 jugadores (dorsal, `x`, `y` en metros, origen en el centro del campo, `y` hacia arriba) y el balón. Además trae `metadata` (fecha, local, visitante, `homeTeamStartLeft`) y `rosters` (dorsal y nombre de cada jugador). StatsBomb Open Data tiene los eventos de ese Mundial (competición 43, temporada 106).

## Decisión
- **Alcance**: las 16 eliminatorias del Mundial 2022 (octavos a final). Si funciona, se añade el resto.
- **Bronze**: los ficheros de PFF tal como vienen, en `data/pff/` (no se suben al repositorio; cada uno los pide a PFF). Los eventos, de StatsBomb, como el resto de torneos.
- **Muestreo**: 5 fotogramas por segundo (uno de cada 6). La app interpola entre ellos.
- **Coordenadas**: las de StatsBomb (120 × 80), cada selección en las suyas (ataca hacia x = 120), como las fotos 360. El balón, en las del local.
- **Tiempo**: `periodGameClockTime` de PFF, en segundos de juego acumulados, que es el `minuto * 60 + segundo` de StatsBomb. Así el replay de eventos y el seguimiento van con el mismo reloj.
- **Gold**, dos tablas nuevas:
  - `gold.seguimiento` (`partido_id`, `periodo`, `t`, `balon_x`, `balon_y`, `local`, `visitante`): un fotograma por fila. `local` y `visitante` son listas JSON de `[dorsal, x, y]`. Unas 28 000 filas por partido.
  - `gold.seguimiento_jugador` (`partido_id`, `seleccion_id`, `dorsal`, `nombre`, `portero`, `jugador_id`): quién es cada dorsal (de `rosters`). `jugador_id` es el de StatsBomb si el dorsal cuadra con su alineación, o nulo.
- **Cruce con StatsBomb**: el partido de PFF es el de StatsBomb con la misma fecha y las mismas selecciones.
- **Métricas** (`pizarra/metricas/seguimiento.py`, con docstring y test), en cada fotograma: largo y ancho del bloque de cada selección, altura de su línea defensiva, y cuántos rivales hay a menos de 5 m de quien lleva el balón.
- **App**: en El campo, una vista con los 22 y el balón moviéndose al ritmo del replay, con el nombre al pasar el ratón, y el bloque de cada selección encima.

## Consecuencias
+ Se ve el partido entero, con todos los jugadores y sus nombres, no solo lo que hace el balón.
+ La presión y la forma de cada equipo se miden en cada momento, no solo en los eventos.
- Es seguimiento desde la imagen de la tele: un jugador fuera de plano sale «estimado» por PFF. Se usa tal cual.
- Los datos no se pueden regenerar desde el repositorio: hace falta pedirlos a PFF. Sin ellos, esos partidos funcionan como cualquier otro, sin la vista.
- Volumen: unas 450 000 filas para 16 partidos.
