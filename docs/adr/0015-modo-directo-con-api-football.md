# ADR 0015: modo directo con API-Football

Estado: Aceptado (2026-12-26). Amplía el [ADR 0003](0003-reglas-del-observador.md) (reglas del Observador) y el [ADR 0002](0002-modelo-gold.md) (tablas de Gold) sin editarlos.

## Contexto
Hasta ahora TacticFox solo trabaja con partidos terminados: el replay reproduce un partido de StatsBomb como si fuera en directo. La fase 3 del Capstone era usarlo **durante un partido real**. Los datos de eventos con coordenadas en directo (StatsBomb, Opta, Wyscout) son de pago y caros. API-Football da en su plan gratuito resultados, eventos, alineaciones y estadísticas en directo de más de 950 competiciones, con un límite de 100 peticiones al día y sin coordenadas.

El sistema ya está preparado: `pizarra/replay/fuente.py` define el puerto `FuenteEventos` para que «el replay se pueda cambiar por una fuente en directo sin tocar a quien consume los eventos», y el Observador procesa evento a evento.

## Decisión

### Fuente y presupuesto
- **API-Football v3**, `GET https://v3.football.api-sports.io/fixtures?id=<fixture>` con la cabecera `x-apisports-key`. Una petición trae marcador, estado, eventos, alineaciones y estadísticas.
- Se pregunta **cada 80 s** durante el juego (mínimo configurable: 60 s), cada 5 min en el descanso, y se para al llegar a un estado final (`FT`, `AET`, `PEN`). Un partido son unas 80–90 peticiones: **cabe uno al día en el plan gratuito**.
- Contador diario en disco; al llegar a `API_FOOTBALL_MAX_DIA` (por defecto 95) el proceso se para y lo dice. Nunca se pasa del límite.
- La clave va en `.env` como `API_FOOTBALL_KEY`. Sin clave, el modo directo no arranca y lo explica; el resto del sistema no cambia.

### Proceso
`scripts/directo.py --fixture <id>` (o `--buscar "<equipo>"`, que gasta 1 petición en `fixtures?live=all`). Es un proceso aparte, no un DAG de Airflow: Airflow trabaja por lotes y aquí hace falta un bucle de segundos.

### Grabación (Bronze, Silver y Gold)
Cada respuesta se guarda en crudo en `data/directo/<fixture>/<n>.json` (Bronze). **Grabar es la decisión clave:** un directo grabado se puede volver a ver con el replay y evaluar después, y toda cifra sigue rastreándose hasta Gold.

- **Mismo camino que un partido subido.** Un adaptador nuevo, `pizarra/ingesta/adaptadores/api_football.py`, convierte la respuesta a eventos y alineaciones **con forma de StatsBomb**, como hace el de Wyscout (ADR 0014). De ahí en adelante se usa lo que ya existe: `silver_de_eventos`, el pickle de Silver que lee el replay y `gold.cargar_partido(..., origen='directo')`, que borra y vuelve a insertar el partido en una transacción. En cada lectura se reconvierte la respuesta entera: es idempotente y no hay que llevar la cuenta de qué evento es nuevo.
- **Partido:** id `2_100_000_000 + fixture` (por encima de los subidos del ADR 0014 y por debajo de 2³¹−1). `ORIGEN_DIRECTO = "directo"` en `gold/modelo.py`.
- **Equipos y jugadores:** ids de API-Football desplazados `1_600_000_000`, como hace el 0014 con Wyscout.
- **Eventos** (en forma de StatsBomb):

| API-Football (`type` / `detail`) | Evento con forma de StatsBomb |
| --- | --- |
| `Goal` / `Normal Goal` | `Shot` con `shot.outcome = Goal` |
| `Goal` / `Penalty` | `Shot` con `shot.type = Penalty`, `shot.outcome = Goal` |
| `Goal` / `Missed Penalty` | `Shot` con `shot.type = Penalty`, `shot.outcome = Missed` (la API no distingue parado de fuera; el esquema de Silver admite el valor nuevo) |
| `Goal` / `Own Goal` | `Own Goal For` (equipo beneficiado) + `Own Goal Against` |
| `Card` / `Red Card`, `Second Yellow card` | `Bad Behaviour` con `bad_behaviour.card = Red Card` / `Second Yellow` |
| `Card` / `Yellow Card` | `Bad Behaviour` con `bad_behaviour.card = Yellow Card` |
| `subst` | `Substitution` (quién sale y quién entra se comprueba con la respuesta grabada) |
| alineación con `formation` | `Starting XI` con `tactics.formation` (`4-2-3-1` → `4231`) |

  Sin coordenadas: posición y xG quedan nulos; **no se inventan**. El id del evento es determinista (`af-<fixture>-<hash>` de minuto, tipo, detalle, equipo y jugador). El minuto es `elapsed + extra`; la parte sale del estado y del minuto (hasta 45+ la 1, hasta 90+ la 2, luego 3 y 4).
- **Estadísticas:** tabla nueva `gold.estadistica_directo` (`partido_id`, `seleccion_id`, `instante`, `minuto`, `clave`, `valor`), una fila por estadística y lectura: tiros, tiros a puerta, posesión, córners, faltas, tarjetas. Esta sí se acumula: cada lectura añade filas.
- **Estado:** tabla nueva `gold.partido_directo` (`partido_id`, `fixture_id`, `estado`, `minuto`, `actualizado`).

### Observador en directo
- Siguen funcionando tal cual: gol, autogol, penalti, expulsión y sistema inicial.
- No pueden saltar sin coordenadas ni tiros sueltos: ocasión clara, racha de tiros por evento, cambio de dominio y amenaza sostenida.
- Reglas nuevas sobre las estadísticas (`Observador.procesar_estadisticas(instantanea)`), con umbrales en constantes y su test:
  - `racha_tiros_directo`: los mismos umbrales que `racha_tiros` (`TIROS_RACHA` tiros en `SEGUNDOS_RACHA`), contando la subida del total de tiros entre lecturas;
  - `asedio_directo`: un equipo suma al menos 3 córners y 2 tiros a puerta en 10 minutos.
- API-Football no avisa de los cambios de sistema durante el partido: el Observador en directo no los detecta, y se dice así.

### API, app y avisos
- `GET /api/directo` (partidos en directo y grabados) y `GET /api/directo/{partido_id}/flujo` (SSE). El flujo lo da `FuenteDirecto(FuenteEventos)`, que relee el Silver del partido cada pocos segundos, entrega los eventos que aún no ha entregado y termina con el estado final. Un directo ya terminado se ve con el replay de siempre.
- Página «En directo» en la app, que reutiliza el marcador, la línea de alertas y el chat del replay, y esconde lo que necesita coordenadas.
- Las explicaciones del Analista llegan después de la alerta, como en el replay; el modelo local tarda.
- Avisos opcionales por Telegram (`TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` en `.env`): el texto sale de la plantilla de la alerta y, si existe, de la explicación verificada por el Crítico.

### Vocabulario
En un partido de clubes, el equipo se sigue guardando en `gold.seleccion` y llamándose `seleccion` en el código: no se crea un sinónimo. Solo la página «En directo» lo rotula «Equipo».

### Licencia
Los datos de API-Football no se publican en la demo estática. El vídeo enseña un partido grabado desde el entorno local.

## Consecuencias
+ TacticFox funciona en un partido real y avisa en el momento.
+ Un directo grabado se vuelve a ver y se evalúa: aciertos frente a goles, expulsiones y penaltis de la respuesta final, y **retraso del aviso** (cuánto tarda la alerta desde que ocurre la jugada).
+ El resto del sistema no cambia: el directo entra por `FuenteEventos` y por Gold.
- Sin coordenadas no hay xT, red de pases, mapa de tiros ni las reglas del Observador que dependen de ellos.
- Un partido al día en el plan gratuito; para más, el plan Pro de un mes.
- Depende de un tercero: si la API cambia de formato o no cubre una liga, el directo de esa liga no funciona.
