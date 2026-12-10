# Backlog del 10 al 13 de diciembre de 2026

Tareas para el equipo de agentes durante la semana de vacaciones. Cada una es un encargo completo (dónde, qué sabemos, qué no, cuándo acaba) y también existe como *issue* en GitHub.

**Cómo se usa:** se lanza una ola entera; cuando sus PR están revisados y fusionados en `pre-deploy`, se lanza la siguiente. Una tarea que depende de otra **no empieza** si esa otra no está en `pre-deploy`.

| Tarea | Ola | Depende de | Qué |
| --- | --- | --- | --- |
| T01 | 1 | — | Fixtures de test con la final de la Euro 2024 |
| T02 | 1 | — | Capa Bronze: descarga idempotente de StatsBomb |
| T03 | 1 | — | Modelo Gold: tablas y ADR 0002 |
| T04 | 2 | T01 | Capa Silver: aplanar eventos y validar con Pandera |
| T05 | 2 | T01, T03 | Carga en Gold desde Silver |
| T06 | 3 | T02, T04, T05 | DAG de Airflow: Bronze → Silver → Gold |
| T07 | 4 | T04 | Métrica: onces y formaciones |
| T08 | 4 | T04 | Métrica: dominio por tramos de 15 minutos |
| T09 | 4 | T04 | Métrica: presión (PPDA y altura de recuperación) |
| T10 | 4 | T04 | Métrica: red de pases y posiciones medias |

## Ola 1 · independientes, se pueden lanzar a la vez

### T01 · Fixtures de test con la final de la Euro 2024

**Dónde:** `tests/fixtures/` y un script `scripts/generar_fixtures.py`.

**Qué sabemos:**
- La final es `match_id` 3943043 (Spain 2-1 England, competición 55, temporada 282).
- `statsbombpy`: `sb.events(match_id=..., fmt='dict')` y `sb.lineups(match_id=..., fmt='dict')` devuelven el JSON crudo.
- La final tiene 3304 eventos: 915 `Pass`, 25 `Shot` (16 de España, 9 de Inglaterra).

**Qué no:**
- No guardes más partidos que la final: los fixtures se suben al repo y deben pesar poco.
- No modifiques el JSON: es la copia exacta de StatsBomb (Bronze).

**Cuándo acaba:**
- `scripts/generar_fixtures.py` descarga y guarda `tests/fixtures/eventos_3943043.json`, `alineaciones_3943043.json` y `partidos_55_282.json` (la lista de los 51 partidos).
- Un test `tests/test_fixtures.py` comprueba que existen y que los conteos de arriba cuadran.
- `pytest -q` en verde.

### T02 · Capa Bronze: descarga idempotente de StatsBomb

**Dónde:** `pizarra/ingesta/bronze.py` (+ `pizarra/ingesta/__init__.py`) y `tests/test_bronze.py`.

**Qué sabemos:**
- Bronze guarda el JSON **tal cual** en `data/bronze/<tipo>/<id>.json`, con `tipo` = `partidos`, `eventos`, `alineaciones` y `frames360`.
- `sb.events(..., fmt='dict')`, `sb.lineups(..., fmt='dict')`, `sb.frames(match_id=..., fmt='dict')` para 360. La Euro 2024 es competición 55, temporada 282.
- La carpeta base se recibe como parámetro (en Airflow será `/opt/airflow/data`).

**Qué no:**
- Sin transformar nada: eso es Silver.
- Los tests no llaman a la red: mockea `statsbombpy` (`unittest.mock`).

**Cuándo acaba:**
- Funciones `descargar_partidos(base, comp, temporada)`, `descargar_partido(base, match_id)` que bajan eventos, alineaciones y 360, y **no vuelven a descargar** lo que ya existe (idempotente).
- `python -m pizarra.ingesta.bronze --limite 2 --base data` descarga 2 partidos.
- Tests de idempotencia y de rutas en verde.

### T03 · Modelo Gold: tablas y ADR 0002

**Dónde:** `pizarra/gold/modelo.py` (SQLAlchemy Core: `MetaData` + `Table`), `pizarra/gold/__init__.py`, `tests/test_modelo.py` y `docs/adr/0002-modelo-gold.md`.

**Qué sabemos:**
- Tablas mínimas: `seleccion`, `jugador`, `partido`, `evento` (con `x`, `y`, `fin_x`, `fin_y`, `fin_z`, `xg`, `resultado`), `alineacion` (once inicial y formación) y `cambio_tactico`.
- Todas en el esquema `gold` de PostgreSQL; en los tests se crean en SQLite en memoria (sin esquema).
- Claves: `evento.id` es el UUID de StatsBomb; `partido.id` es `match_id`.

**Qué no:**
- No crees tablas de métricas todavía (bloque 2).
- No toques `sql/`: esos ficheros solo se ejecutan al crear el contenedor.

**Cuándo acaba:**
- `crear_tablas(engine)` crea todo y es idempotente.
- ADR 0002 explica el modelo (contexto, decisión, consecuencias), con el formato del ADR 0001.
- Test que crea las tablas en SQLite y comprueba columnas y claves. `pytest -q` en verde.

## Ola 2 · necesitan la ola 1 en pre-deploy

### T04 · Capa Silver: aplanar eventos y validar con Pandera

**Antes de empezar:** comprueba con `git log pre-deploy` que T01 ya está fusionado. Si no, para y avisa.

**Dónde:** `pizarra/ingesta/silver.py`, `pizarra/ingesta/esquemas.py` y `tests/test_silver.py`.

**Qué sabemos:**
- Columnas de lista a aplanar: `location` → `x`, `y`; `pass_end_location`, `carry_end_location` → `fin_x`, `fin_y`; `shot_end_location` → `fin_x`, `fin_y`, `fin_z`.
- Eventos sin posición (`Starting XI`, `Half Start`, `Half End`, `Tactical Shift`…) tienen `location` nulo: es correcto.
- El tipo `Ball Receipt*` lleva asterisco: guarda el original y añade `tipo` normalizado sin asterisco.
- El minuto no se reinicia en la 2.ª parte (empieza en 45).
- `tactics` de `Starting XI` y `Tactical Shift` → DataFrames aparte `alineacion` y `cambio_tactico` (formación y jugadores con posición).

**Qué no:**
- No escribas en base de datos: eso es T05.
- No calcules métricas.

**Cuándo acaba:**
- `eventos_silver(json_eventos)` devuelve un DataFrame validado con un esquema Pandera: `x` entre 0 y 120, `y` entre 0 y 80, `minute` ≥ 0, `x`/`y` obligatorios salvo en los tipos sin posición.
- Con el fixture de la final: 3304 filas, 25 tiros, 915 pases, un evento `Starting XI` por selección (formación 4-2-3-1 y 11 jugadores en ambas) y sin errores de Pandera.
- `pytest -q` en verde.

### T05 · Carga en Gold desde Silver

**Antes de empezar:** comprueba con `git log pre-deploy` que T01, T03 ya está fusionado. Si no, para y avisa.

**Dónde:** `pizarra/ingesta/gold.py` y `tests/test_carga_gold.py`.

**Qué sabemos:**
- Usa las tablas de `pizarra/gold/modelo.py` (T03).
- La carga es **por partido** e idempotente: borrar las filas de ese `partido_id` e insertarlas de nuevo, en una transacción.
- La URL de conexión llega como parámetro (en Airflow, la conexión `pizarra_db`).

**Qué no:**
- Si T04 aún no está en `main`, construye los DataFrames de entrada en el propio test a partir del fixture; no dupliques la lógica de Silver en el código de producción.
- Sin tocar el esquema de tablas: si hace falta un cambio, explícalo en el PR.

**Cuándo acaba:**
- `cargar_partido(engine, partido_df, eventos_df, alineacion_df, cambio_tactico_df)`.
- Test en SQLite: cargar dos veces el mismo partido deja el mismo número de filas (idempotente).
- `pytest -q` en verde.

## Ola 3 · el DAG, necesita la ola 2

### T06 · DAG de Airflow: Bronze → Silver → Gold

**Antes de empezar:** comprueba con `git log pre-deploy` que T02, T04, T05 ya está fusionado. Si no, para y avisa.

**Dónde:** `dags/pizarra_ingesta.py` y `tests/test_dag.py`.

**Qué sabemos:**
- Airflow 2.10 (imagen `apache/airflow:2.10.5-python3.11`). El paquete `pizarra` está montado en `/opt/airflow/pizarra`, y los datos en `/opt/airflow/data`.
- La conexión a PostgreSQL es `pizarra_db` (variable `AIRFLOW_CONN_PIZARRA_DB`).
- TaskFlow API (`@dag`, `@task`) con *dynamic task mapping* sobre los `match_id`.

**Qué no:**
- Sin `schedule` periódico: se lanza a mano (`schedule=None`).
- Sin credenciales en el código.

**Cuándo acaba:**
- Tareas: `crear_tablas` → `listar_partidos` → por partido `bronze` → `silver` → `gold` → `comprobar_calidad` (51 partidos en Gold, cada uno con eventos y 2 onces).
- `tests/test_dag.py` carga el `DagBag` y comprueba que no hay errores de importación (se salta solo si Airflow no está instalado).
- En el PR, el comando para probarlo: `docker compose exec airflow airflow dags list-import-errors`.

## Ola 4 · métricas (bloque 2), necesitan T04 en pre-deploy

### T07 · Métrica: onces y formaciones

**Antes de empezar:** comprueba con `git log pre-deploy` que T04 ya está fusionado. Si no, para y avisa.

**Dónde:** `pizarra/metricas/formaciones.py` (+ `__init__.py`) y `tests/test_formaciones.py`.

**Qué sabemos:**
- Parte de los DataFrames `alineacion` y `cambio_tactico` de Silver (T04).
- StatsBomb da la formación como número (`4231`): preséntala como `4-2-3-1`.

**Qué no:**
- Sin LLM: es código puro y determinista.

**Cuándo acaba:**
- `formacion_inicial(alineacion, equipo)` y `cambios_de_sistema(cambio_tactico, equipo)` (minuto y formación nueva).
- Test con la final: las dos selecciones tienen formación inicial y 11 titulares cada una.
- `pytest -q` en verde.

### T08 · Métrica: dominio por tramos de 15 minutos

**Antes de empezar:** comprueba con `git log pre-deploy` que T04 ya está fusionado. Si no, para y avisa.

**Dónde:** `pizarra/metricas/dominio.py` y `tests/test_dominio.py`.

**Qué sabemos:**
- Tramos: 0-15, 15-30, 30-45+, 45-60, 60-75, 75-90+ (el descuento se suma al último tramo de cada parte; usa `period`).
- Por tramo y equipo: pases completados, tiros, xG y **field tilt** (% de pases completados en el último tercio rival, `x` ≥ 80, sobre el total de ambos equipos).
- Coordenadas StatsBomb: cada equipo ataca hacia `x` = 120.

**Qué no:**
- Nada de posesión por tiempo con reloj: basta con pases.

**Cuándo acaba:**
- `dominio_por_tramos(eventos)` devuelve un DataFrame con una fila por tramo y equipo.
- Test con la final: España suma más field tilt total que Inglaterra; los tiros por tramo suman 16 y 9.
- `pytest -q` en verde.

### T09 · Métrica: presión (PPDA y altura de recuperación)

**Antes de empezar:** comprueba con `git log pre-deploy` que T04 ya está fusionado. Si no, para y avisa.

**Dónde:** `pizarra/metricas/presion.py` y `tests/test_presion.py`.

**Qué sabemos:**
- **PPDA** de un equipo = pases del rival en su 60 % de campo (`x` ≤ 72 en coordenadas del rival) ÷ acciones defensivas del equipo en esa zona (`x` ≥ 48 en las suyas): `Duel` de tipo *Tackle*, `Interception`, `Foul Committed` y `Ball Recovery`. Cuanto **más bajo**, más presiona.
- **Altura media de recuperación**: media de `x` de los `Ball Recovery` del equipo.

**Qué no:**
- No uses los eventos `Pressure` en el PPDA (no forman parte de la definición clásica); sí puedes devolver su conteo aparte.

**Cuándo acaba:**
- `ppda(eventos, equipo)` y `altura_recuperacion(eventos, equipo)`, documentadas con la definición.
- Test con la final: valores positivos y finitos, y España con un PPDA más bajo que Inglaterra.
- `pytest -q` en verde.

### T10 · Métrica: red de pases y posiciones medias

**Antes de empezar:** comprueba con `git log pre-deploy` que T04 ya está fusionado. Si no, para y avisa.

**Dónde:** `pizarra/metricas/red_pases.py` y `tests/test_red_pases.py`.

**Qué sabemos:**
- Solo hasta la **primera sustitución** del equipo (evento `Substitution`), como es habitual.
- Pases completados = `Pass` sin `pass_outcome`.
- Posición media de cada jugador = media de `x`, `y` de sus pases completados.

**Qué no:**
- Sin dibujar: solo los datos (el dibujo es de la pizarra, bloque 6).

**Cuándo acaba:**
- `red_de_pases(eventos, equipo)` devuelve dos DataFrames: `nodos` (jugador, x, y, pases) y `aristas` (de, a, pases).
- Test con la final: entre 10 y 11 nodos por equipo y todas las aristas entre jugadores de `nodos`.
- `pytest -q` en verde.


**Reglas comunes (de AGENTS.md):** tests sin red ni base de datos real (usa `tests/fixtures/` y SQLite en memoria); nombres del dominio en español; una rama por tarea y PR en borrador; no tocar `.env` ni `data/`.
