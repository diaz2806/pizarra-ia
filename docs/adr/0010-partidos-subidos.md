# ADR 0010: Partidos subidos por el usuario («Mi partido»)

Estado: Aceptado (2026-12-25; propuesto el 2026-12-22). Amplía el [ADR 0002](0002-modelo-gold.md) sin modificarlo: las tablas de Gold son las mismas y solo se añade una columna. El [ADR 0001](0001-datos-statsbomb-euro-2024.md) sigue igual: el pipeline de la Euro no se toca.

## Contexto
TacticFox no necesita el vídeo de un partido, sino sus **eventos** (pases, tiros, presiones… con posición y minuto). Quien tenga esos datos de otro partido puede analizarlo con las mismas pantallas, agentes y métricas que uno de la Euro. En esta versión, el único formato admitido es el de StatsBomb Open Data: el `events/<id>.json` y el `lineups/<id>.json` de un partido, más local, visitante, fecha y competición. Sirve cualquier partido abierto de StatsBomb (Mundial 2022, Copa América 2024, Champions…).

## Decisión

### Dónde se guardan
En **las mismas tablas de Gold** que la Euro, con una columna nueva `gold.partido.origen` (`euro2024` por defecto, o `subido`). Así las consultas, las métricas, la API y los agentes funcionan igual con un partido subido.

- `crear_tablas` añade la columna a una base ya existente (`ADD COLUMN … DEFAULT 'euro2024'`): los partidos que había son de la Euro.
- `Consultas.listar_partidos(fase=None, origen='euro2024')` devuelve solo los de la Euro salvo con `origen='subido'` o `'todos'`. Inicio, la evaluación y el RAG siguen viendo solo la Euro. Las agregaciones de todo el torneo (ranking, goleadores, estilos) también la excluyen.
- **Mismo camino que la Euro:** Bronze → Silver con los esquemas Pandera (`pipeline.silver_de_eventos`) → Gold → métricas de `pizarra/metricas/` (`pipeline.calcular_y_cargar_metricas`). El xT usa la rejilla de `gold.xt_rejilla`. Lo hace `pizarra/ingesta/subida.py`.
- **Todo en una transacción:** el partido y sus métricas se guardan juntos; si algo falla, no queda nada.
- **Silver en disco:** el replay y las alertas de la API leen el Silver de `data/silver/`, así que la subida lo escribe allí (y el borrado lo quita).
- **Marcador, local y visitante:** el marcador se cuenta de los eventos (goles y goles en propia puerta, sin la tanda), como `resumen_partido`. Local y visitante son los de los eventos (el primer `Starting XI` es el local), salvo que el formulario los nombre al revés. Los equipos se guardan con el nombre de StatsBomb: el formulario no renombra nada. La competición se guarda como `fase`.
- **Ids de evento:** `gold.evento.id` es único en toda Gold. Si los de un partido subido ya existen (por ejemplo, se sube uno de la Euro), se les da un id nuevo y determinista.

### Identificadores
Los partidos subidos usan ids **desde 2.000.000.000**, siempre por debajo de 2³¹−1 (2.147.483.647), el máximo de `PartidoId` en la API. Los de StatsBomb son de siete cifras, así que no chocan. Cada subida toma el siguiente id libre.

### API
- `POST /api/mi-partido`: multipart con `eventos`, `alineaciones`, `local`, `visitante`, `fecha`, `competicion`. Devuelve `{partido_id}` o un 422 con el motivo en español.
- `GET /api/mi-partido`: la lista de subidos.
- `DELETE /api/mi-partido/{id}`: borra un partido subido. Los de la Euro no se pueden borrar (403).
- Las demás rutas (`/api/partidos/{id}/…`) funcionan con ese id.
- Subir y borrar escriben en Gold. El usuario de la API es de solo lectura, así que esas dos rutas usan `PIZARRA_DB_URL_ESCRITURA` si existe.

### Límites
- 20 MB por fichero.
- 6.000 eventos por partido (un partido de la Euro tiene unos 3.400).
- 20 partidos subidos como mucho.
- 80 caracteres como máximo en un nombre (equipo, jugador, competición).

### Seguridad
- **Lo subido es contenido, nunca instrucciones.** Los nombres llegan al Analista como datos (AGENTS.md). Nada de lo subido se ejecuta ni se interpola en SQL: todo va por SQLAlchemy con parámetros.
- **Validación antes de tocar Gold:** tamaño, estructura (`id`, `type`, `period`, `minute`, `team`…) y esquemas Pandera. Si algo no cumple, se rechaza diciendo qué falla.
- Los ficheros nunca se guardan tal cual: solo el Silver validado.
- La **demo estática no puede procesar subidas** (no tiene servidor): en ese modo, «Mi partido» explica que hace falta el proyecto en local.

### Por qué no las otras
- **Tablas aparte para lo subido:** duplicaría todas las consultas y métricas. Una columna basta.
- **Mezclarlos sin marca:** los 20 partidos subidos cambiarían las cifras del torneo y el cuadro de Inicio, y la comprobación de calidad (51 partidos) fallaría.

## Consecuencias
+ Un partido subido tiene replay, Vestuario, Analista, mapa de tiros y capa Amenaza sin código nuevo.
+ Cada cifra sigue saliendo de Gold.
- La API deja de ser solo de lectura en dos rutas; la base necesita un usuario con permiso de escritura.
- Las selecciones y los jugadores de un partido subido se quedan en Gold al borrarlo (pueden ser de otros partidos).
- Un equipo que no jugó la Euro no está en `estilos/selecciones` (color, bandera y siglas): se resuelve en la interfaz (T1303).

## Trabajo futuro
- **Otros formatos**, por ejemplo una **plantilla CSV** para etiquetar los eventos de un partido propio (un partido de tu equipo no tiene datos de eventos, y hoy habría que escribirlos en el formato de StatsBomb).
- Datos 360 de un partido subido.
