# ADR 0002: Modelo de la capa Gold

Estado: Aceptado (2026-12-25; propuesto el 2026-12-10).

## Contexto
Gold es la única fuente de las cifras que muestra el sistema: la leen el servidor MCP (con un
usuario de solo lectura) y el Crítico. Se carga partido a partido desde Silver. El paquete
`pizarra` se ejecuta también en Airflow 2.10, que usa SQLAlchemy 1.4, y los tests usan SQLite.

## Decisión
Seis tablas en el esquema `gold`, definidas con SQLAlchemy Core en `pizarra/gold/modelo.py`:

| Tabla | Una fila por | Clave primaria |
| --- | --- | --- |
| `seleccion` | selección | `id` (`team_id`) |
| `jugador` | jugador | `id` (`player_id`) |
| `partido` | partido | `id` (`match_id`) |
| `evento` | evento | `id` (UUID de StatsBomb, como texto) |
| `alineacion` | titular y partido (con la formación) | `partido_id`, `jugador_id` |
| `cambio_tactico` | jugador y evento `Tactical Shift` | `evento_id`, `jugador_id` |

- Se reutilizan los identificadores de StatsBomb: no hay claves propias.
- `evento` es una sola tabla ancha; las columnas que no aplican a un tipo quedan nulas.
  `resultado` es el *outcome* del evento (en un pase, nulo significa completado).
- Además de las coordenadas, `xg` y `resultado`, guarda `subtipo` (para distinguir los
  *Tackle* del PPDA) y `receptor_id` (para la red de pases).
- `formacion` se guarda como número (`4231`); darle formato es cosa de las métricas.
- `crear_tablas(engine)` crea lo que falte. `preparar_engine(engine)` quita el esquema en
  SQLite; el código que lea o escriba debe pasar por ella para funcionar en los tests.
- Sin tablas de métricas hasta el bloque 2.

## Consecuencias
+ Cada cifra se puede rastrear hasta filas concretas con ids de StatsBomb.
+ Todo cuelga de `partido_id`: la carga puede borrar e insertar un partido (en
  `cambio_tactico` antes que en `evento` al borrar, y después al insertar).
- `seleccion` y `jugador` se comparten entre partidos: la carga no debe borrarlas, solo
  insertar las que falten.
- `formacion` se repite en cada fila de `alineacion` y `cambio_tactico`.
- `jugador.seleccion_id` supone una sola selección por jugador: vale para un torneo.
- `crear_tablas` no migra tablas existentes: un cambio de columnas obliga a recrearlas y
  recargar desde Bronze.
- El esquema lo crea `sql/01_init.sql`, y las tablas debe crearlas el usuario propietario
  para que `pizarra_lector` reciba el permiso de lectura (`sql/02_lector.sh`).
- SQLite no comprueba las claves ajenas por defecto: los tests no detectan un mal orden de
  carga.
