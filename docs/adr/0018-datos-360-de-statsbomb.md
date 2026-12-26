# ADR 0018: datos 360 de StatsBomb (posiciones de todos los jugadores)

Estado: Aceptado (2026-12-26). Amplía el [ADR 0002](0002-modelo-gold.md) sin editarlo.

## Contexto
StatsBomb Open Data publica, para la Euro 2024, los datos **360** de cada partido: en cada evento, la posición de todos los jugadores que se ven en la imagen de la tele (`freeze_frame`) y el área que abarca la cámara (`visible_area`). TacticFox no los usa: la pizarra solo enseña al jugador que hace la acción. Con ellos se ve el partido «como en una pizarra de verdad» y se pueden calcular métricas que con eventos sueltos no se pueden: cuántos rivales supera un pase, cuánta presión tiene quien recibe.

Formato de `three-sixty/<match_id>.json`: una lista con `event_uuid`, `visible_area` (polígono `[x1, y1, x2, y2, …]`) y `freeze_frame` (lista de `{teammate, actor, keeper, location: [x, y]}`). **Los jugadores no tienen identidad**, salvo el `actor`, que es quien hace el evento.

## Decisión

### Datos
- Bronze: `statsbombpy` (`sb.frames(match_id=…)`) o el JSON del repositorio abierto, en `data/bronze/360/<partido>.json`.
- Gold, dos tablas nuevas:
  - `gold.foto_360` (`evento_id`, `orden`, `companero`, `actor`, `portero`, `x`, `y`): una fila por jugador visible y evento. Clave primaria (`evento_id`, `orden`).
  - `gold.area_visible_360` (`evento_id`, `poligono` como JSON).
- Los partidos sin 360 (subidos, directo) no tienen filas. Todo lo que dependa de 360 dice «sin datos 360», no un cero.

### Métricas (`pizarra/metricas/presion.py`, con docstring y test)
- **Rivales superados por pase** (*packing*): rivales que había entre el balón y la portería rival al dar el pase y ya no hay al recibirlo. Solo pases completados con 360 en el origen y en el destino.
- **Presión al recibir**: rivales a menos de 5 m de quien recibe el balón.
- **Altura de la línea defensiva**: `x` media de los cuatro defensas visibles más retrasados del equipo sin balón, por tramo.

Los resultados se guardan en Gold como el resto de métricas, y el Analista los consulta con herramientas nuevas. El Crítico los comprueba igual que cualquier otra cifra.

### App
- En el replay y en «abrir en el minuto», la pizarra pinta la foto 360 del evento actual: compañeros, rivales, porteros y el área visible sombreada. Interruptor «Vista 360».
- En Jugador, «rivales superados por pase» y «presión al recibir», con su ⓘ.

### Demo estática
Los datos 360 son abiertos y se pueden publicar citando a StatsBomb. Para no inflar la demo, solo se exportan las fotos de los momentos clave y de los eventos con alerta.

## Consecuencias
+ La pizarra deja de ser un punto con flecha y enseña la estructura de los dos equipos.
+ Métricas nuevas que eventos sueltos no permiten, y más preguntas posibles para el Analista.
- Volumen: unos 2–3 millones de filas para 51 partidos; hacen falta índices por `evento_id` y cargas por lotes.
- Los jugadores de la foto no tienen nombre: no se puede decir quién presiona, solo cuántos.
- La foto solo cubre lo que enseña la cámara; un rival fuera de plano no cuenta. Las métricas lo dicen en su docstring.
