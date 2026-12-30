<p align="center">
  <img src="docs/diseno/marca/tacticfox-logo.png" alt="Logo de TacticFox: un zorro con prismáticos" width="240">
</p>

<h1 align="center">TacticFox</h1>

<p align="center">
  <a href=".github/workflows/ci.yml"><img src="https://github.com/diaz2806/pizarra-ia/actions/workflows/ci.yml/badge.svg" alt="Estado del CI"></a>
</p>

> El repositorio se llama `pizarra-ia` y el paquete Python, `pizarra`.

Analista táctico de fútbol formado por varios agentes de IA. Estudia los 51 partidos de la
Euro 2024, explica con datos cómo jugó cada selección y, al reproducir un partido, avisa por
sí solo de lo relevante. Cada afirmación se apoya en un dato verificable.

> Capstone Project del curso «Desarrollador 10x con IA» (IIA). En construcción.

Más a fondo: [arquitectura](docs/arquitectura.md), [API](docs/api.md),
[accesibilidad](docs/accesibilidad.md), [rendimiento](docs/rendimiento.md), [cobertura de tests](docs/cobertura.md), [evaluación de diciembre](docs/evaluacion-diciembre.md)
y [formato de «Mi partido»](docs/formato-mi-partido.md).

## Pruébalo en 2 minutos

Sin Docker, sin base de datos y sin modelo: la app arranca con sus datos de ejemplo (los 51
partidos, con replay, alertas y respuestas de mentira). Hace falta solo Node 22:

```bash
npm --prefix app ci
npm --prefix app run dev
```

Abre http://localhost:5173. Es el modo por defecto: la app usa los datos de ejemplo mientras no
definas `VITE_API_URL` (ni `VITE_MODO=estatico`, que es el de la demo publicada). Prueba la
final (`/partido/3943043`), pulsa «Reproducir» y mira el Vestuario.

<p align="center">
  <img src="docs/img/partido-replay.webp" alt="Replay de la final con el balón recorriendo el campo y el Vestuario de alertas" width="100%">
  <br><em>La final, en pleno replay: el balón recorre el campo y el Vestuario recoge las alertas del Observador.</em>
</p>

| | |
| --- | --- |
| <img src="docs/img/partido-gol.webp" alt="El gol: la jugada dibujada en el campo y el marcador girando"><br><em>El gol: la jugada se dibuja, la red tiembla y el marcador gira.</em> | <img src="docs/img/capa-amenaza.webp" alt="Capa Amenaza: zonas desde donde una selección generó xT"><br><em>Capa «Amenaza»: desde dónde generó peligro cada selección (xT por zonas).</em> |
| <img src="docs/img/modo-television.webp" alt="Modo televisión con el marcador y una alerta como rótulo"><br><em>Modo televisión: marcador y alertas como rótulos, para pantalla grande.</em> | <img src="docs/img/euro-en-datos.webp" alt="La Euro en datos: ranking de selecciones y goleadores"><br><em>«La Euro en datos»: las 24 selecciones y los goleadores, goles frente a xG.</em> |
| <img src="docs/img/comparar-jugadores.webp" alt="Comparación de dos jugadores del mismo partido"><br><em>Comparar dos jugadores del mismo partido.</em> | <img src="docs/img/informe.webp" alt="Informe visual del partido"><br><em>Informe del partido: cifras clave, momentos y jugadores destacados.</em> |
| <img src="docs/img/como-funciona.webp" alt="Página Cómo funciona con los diagramas de la arquitectura"><br><em>«Cómo funciona»: la arquitectura contada en cuatro diagramas.</em> | <img src="docs/img/inicio.webp" alt="Inicio con la final destacada y el cuadro de eliminatorias"><br><em>Inicio: la final destacada y el camino del campeón.</em> |

Lo último:

| | |
| --- | --- |
| <img src="docs/img/compartir-respuesta.webp" alt="Imagen para compartir una respuesta verificada, con su pregunta, el sello del Crítico y la fuente" width="320"><br><em>Compartir una respuesta: imagen de 1080 × 1350 con la pregunta, el sello del Crítico y la fuente.</em> | <img src="docs/img/jugador-mapa-calor.webp" alt="Página de jugador con el mapa de calor de sus acciones"><br><em>Página de jugador: mapa de calor de sus acciones, con el filtro por tipo.</em> |
| <img src="docs/img/mi-partido-comprobacion.webp" alt="Mi partido con la lista de métricas que se podrán analizar con los ficheros elegidos"><br><em>«Mi partido»: antes de subir, qué métricas se podrán calcular con tus ficheros.</em> | <img src="docs/img/dato-torneo.webp" alt="Franja de Inicio con el dato del torneo: el máximo goleador"><br><em>Inicio: el dato del torneo, con su fuente.</em> |

<p align="center">
  <img src="docs/img/movil-partido.webp" alt="Partido en el móvil" width="260">
  &nbsp;&nbsp;
  <img src="docs/img/movil-inicio.webp" alt="Inicio en el móvil" width="260">
  <br><em>En el móvil, con pestañas abajo.</em>
</p>

> Capturas con los datos de ejemplo (`npm --prefix app run captura`); se regeneran con la app.

## Qué es

Un partido genera unos 3.300 eventos. Las estadísticas habituales no explican el porqué y un
chatbot genérico inventa cifras que no se pueden comprobar. TacticFox calcula las métricas
en código y usa agentes solo para interpretarlas, con un Crítico que marca toda cifra sin
respaldo en los datos.

## Arquitectura

```mermaid
flowchart LR
    SB[StatsBomb Open Data<br/>Euro 2024] --> B[Bronze<br/>JSON crudo en data/bronze]
    B --> S[Silver<br/>aplanado y validado con Pandera]
    S --> G[(Gold<br/>PostgreSQL, esquema gold<br/>+ métricas)]
    AF{{Airflow<br/>DAG pizarra_ingesta}} -. orquesta .-> B
    G --> C[pizarra/consultas.py<br/>solo lectura]
    C --> H[pizarra/herramientas.py<br/>catálogo único]
    H --> MCP[Servidor MCP<br/>pizarra-mcp]
    H --> AN[Analista<br/>LLM con herramientas]
    S --> OB[Observador<br/>reglas, sin LLM]
    OB --> AN
    AN --> CR[Crítico<br/>comprueba cada cifra]
    CR --> API[API FastAPI<br/>replay por SSE]
    API --> APP[App React<br/>pizarra 2D, informes, chat]
```

- **Pipeline Medallón** (`dags/pizarra_ingesta.py`): Bronze → Silver → Gold. Las métricas se
  calculan en el DAG y se guardan en Gold.
- **Métricas en Python puro** (`pizarra/metricas/`), cada una con su test. Un LLM nunca
  calcula una cifra: solo interpreta las que devuelve el código.
- **Agentes**: el Observador (reglas) genera alertas; el Analista (LLM) las explica y responde
  preguntas con las herramientas sobre Gold; el Crítico comprueba cada cifra contra Gold.
- Las decisiones de arquitectura están en [`docs/adr/`](docs/adr/): datos de StatsBomb (0001),
  modelo Gold (0002), reglas del Observador (0003), LLM local con Ollama (0004), API y
  frontend (0005), xT entrenado con Wyscout (0006), RAG con pgvector (0007), la alerta
  `amenaza_sostenida` (0008), la demo estática (0009), partidos subidos (0010), ámbito y
  unidad de las cifras en el Crítico (0011 y 0012), tiempo de espera del LLM (0013) y
  «Mi partido» con Wyscout, comprobación previa y rangos de ids (0014, que sustituye esos
  puntos del 0010), modo directo con API-Football (0015), varios torneos (0016), xG
  propio (0017) y datos 360 (0018).

## Arrancar paso a paso

Con todo ya montado y la base de datos cargada, el día a día es un comando en Windows:
`powershell -ExecutionPolicy Bypass -File scripts\arrancar.ps1` ([guía de arranque](docs/arranque.md)).
Lo de abajo es la primera vez.

Requisitos: Docker, Python 3.11+ y, para la app, Node 22.

1. Variables de entorno (cambia las contraseñas):

   ```bash
   cp .env.example .env
   ```

2. Base de datos y Airflow:

   ```bash
   docker compose up -d
   ```

   Airflow queda en http://localhost:8080 (o en el puerto de `AIRFLOW_PORT`). El usuario es
   `admin` y la contraseña la imprime en el log al arrancar:
   `docker compose logs airflow | grep -i password`.

3. Entorno de Python:

   ```bash
   python -m venv .venv && source .venv/bin/activate   # en Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   ```

4. Opcional, para el xT entrenado (ver [ADR 0006](docs/adr/0006-xt-entrenado-con-wyscout.md)):
   descarga de figshare los eventos de Wyscout 2017/18
   ([events.zip](https://figshare.com/articles/Events/7770599)) y descomprímelos en
   `data/wyscout/` (`events_England.json`, `events_France.json`, `events_Germany.json`,
   `events_Italy.json` y `events_Spain.json`). Sin ellos, el xT se ajusta con cada partido.

5. Cargar los datos: en Airflow, activa y lanza el DAG `pizarra_ingesta` (no tiene
   programación; se ejecuta a mano). Comprueba que no hay errores de importación con
   `docker compose exec airflow airflow dags list-import-errors`.

6. Define la conexión de solo lectura (ver [Servidor MCP](#servidor-mcp-pizarra-mcp)) y elige
   el modelo (ver [Analista](#analista)):

   ```bash
   export PIZARRA_DB_URL="postgresql+psycopg://pizarra_lector:<LECTOR_PASSWORD>@localhost:5432/pizarra"
   ```

   Para subir partidos en «Mi partido», la API necesita además una conexión con permiso de
   escritura (el usuario de lectura solo tiene SELECT):

   ```bash
   export PIZARRA_DB_URL_ESCRITURA="postgresql+psycopg://pizarra:<POSTGRES_PASSWORD>@localhost:5432/pizarra"
   ```

7. Arranca la API (ver [API](#api)) y la app (ver [App](#app)).

Para explorar los datos sin el pipeline: `jupyter lab notebooks/00_exploracion.ipynb`.

## Estructura

| Carpeta | Qué contiene | Bloque |
|---|---|---|
| `dags/` | Pipeline de Airflow (Bronze, Silver, Gold) | 1 |
| `pizarra/metricas/` | Métricas tácticas en Python puro, con tests | 2 |
| `pizarra/mcp/` | Servidor MCP `pizarra-mcp` sobre Gold (solo lectura) | 3 |
| `pizarra/agentes/` | Observador, Analista y Crítico | 4–5 |
| `app/` | Pizarra 2D, informes y chat | 6 |
| `tests/` | Tests y set de regresión | 2–7 |
| `docs/adr/` | Decisiones de arquitectura | todo |

## App

La interfaz está en `app/` (React + Vite + TypeScript) y necesita Node 22:

```bash
cd app
npm ci
npm run dev        # http://localhost:5173
```

Sin más configuración usa datos de ejemplo. Los comandos, la conexión con la API y las
capturas están en [`app/README.md`](app/README.md).

- **Marcador con tanda:** si un partido se decidió por penaltis, el marcador enseña aparte
  los goles de la tanda (`penaltis_local` y `penaltis_visitante` de `GET /api/partidos/{id}`),
  que no suman al resultado ni a ninguna métrica.
- **Foco al navegar:** al cambiar de página, el foco va al título (`useFocoEnTitulo`, en
  `App.tsx`), para que un lector de pantalla y el teclado empiecen por ahí. Se desactiva con
  el primer clic o tecla.
- **Informe en PDF:** en el informe, «Descargar PDF» abre el diálogo de impresión del
  navegador (`window.print()`): la final sale en 2 hojas A4 (`docs/revision-visual.md`).
- **Rendimiento:** en móvil con la CPU ×4, Inicio, Partido y Jugador cargan con un LCP de
  640 a 732 ms (umbral 2,5 s) y un CLS de 0,027 como máximo (umbral 0,1); el balón del replay
  va a 60 fps a ×30. Cifras y cómo medirlas (`npm --prefix app run rendimiento`) en
  [`docs/rendimiento.md`](docs/rendimiento.md).

### Los 22 en movimiento (Mundial 2022)

En las eliminatorias del Mundial 2022 hay **seguimiento de PFF FC** ([ADR 0020](docs/adr/0020-seguimiento-pff-mundial-2022.md)): los 22 jugadores y el balón, cinco veces por segundo, con su nombre. En esos partidos, *El campo* los mueve al ritmo del replay y añade:

- **Presión**: un anillo en quien lleva el balón y una línea a cada rival a menos de 5 m.
- **Líneas**: defensa, medio y ataque de cada selección, unidos y en movimiento.
- **Espacios**: cada trozo del campo, del color de la selección que tiene un jugador más cerca.
- **Estelas**: el recorrido de cada jugador en los últimos 2 segundos.
- **Colocación** (en lugar de la red de pases): la posición media de cada jugador con balón y sin él en cada tramo, con su dibujo («4-4-2»).
- **Presiones del partido**: los momentos con 3 o más rivales encima, si recuperaron, y un clic para ir a cada uno.
- **Lo que corrieron**: kilómetros, velocidad punta y sprints de cada jugador.
- **Por dónde anduvo**: en la página de cada jugador, su mapa de calor de todo el partido y lo que corrió.
- En **Inicio**, el último gol de la final se ve con los 22 en movimiento, en bucle.

Los datos se piden gratis a PFF FC (Gradient Sports) y se cargan con `scripts/cargar_mundial.py`; no se publican en la demo.

## Demo

La demo es una web estática en GitHub Pages: https://diaz2806.github.io/pizarra-ia/ (tras
publicarla y activar Pages, ver abajo). Es la app con datos precalculados de la Euro 2024,
sin servidor ni modelo.

- **Qué se ve:** partidos, métricas, red de pases, tiros, fichas de jugador, informes de
  partido y de selección, replay con sus alertas y explicaciones, y las preguntas propuestas
  con su respuesta verificada.
- **Qué no:** las preguntas libres. Solo responde a las propuestas que tienen respuesta
  guardada; con el proyecto en local puedes preguntar lo que quieras.

Para regenerarla (con Gold cargada, el modelo elegido y `PIZARRA_DB_URL` definida), en
PowerShell:

```powershell
./scripts/publicar_demo.ps1                      # todos los partidos de Gold
./scripts/publicar_demo.ps1 -Partidos 3943043    # solo algunos
```

Precalienta las respuestas, exporta la API a `app/public/demo/` (fuera de git), compila la
app con `VITE_MODO=estatico` y `VITE_BASE=/pizarra-ia/`, y publica `app/dist` en la rama
`gh-pages` (solo esa rama). La primera vez, activa Pages a mano: *Ajustes → Pages →
Deploy from a branch → `gh-pages`*. Hay que regenerarla cuando cambien los datos. Las
razones están en el [ADR 0009](docs/adr/0009-demo-estatica.md).

## Analiza tu propio partido

La página **Mi partido** (`/mi-partido`) analiza un partido que no es de la Euro 2024: lo
subes y tiene replay, alertas, métricas e informe como los demás. Hace falta la API en local
(ADR [0010](docs/adr/0010-partidos-subidos.md)); la demo estática no procesa subidas y lo explica
en la propia página.

- **Qué ficheros:** en formato **StatsBomb**, los dos de ese partido: `events/<id>.json` (los
  eventos) y `lineups/<id>.json` (las alineaciones). En formato **Wyscout**, tres: eventos,
  partido y jugadores. Wyscout no trae xG, así que sus tiros salen «sin xG». Además, los
  nombres del local y el visitante, la fecha y, si quieres, la competición.
- **Antes de subir:** al elegir los ficheros, la página dice qué formato ha detectado y qué
  métricas se podrán calcular y cuáles no (`POST /api/mi-partido/comprobar`, que no guarda nada).
- **De dónde sacarlos:** de [StatsBomb Open Data](https://github.com/statsbomb/open-data)
  en GitHub, carpeta `data/events/` y `data/lineups/`. El id del partido sale de
  `data/matches/<competición>/<temporada>.json`. Por ejemplo, un partido del Mundial 2022.
  Hay que citar a StatsBomb.
- **Límites:** 20 MB por fichero, 6000 eventos por partido, 20 partidos subidos a la vez y 80
  caracteres en cada nombre (equipo, jugador o competición). Si algo no cumple, la subida
  se rechaza con el motivo y no queda nada a medias.
- **Equipos que no son de la Euro:** un club o una selección que no jugó la Euro 2024 se ve
  con un escudo genérico, unas siglas sacadas de su nombre y un color por defecto distinto
  para cada lado. Los partidos subidos llevan la franja «Partido subido por ti».
- **Qué campos hacen falta y para qué:** [`docs/formato-mi-partido.md`](docs/formato-mi-partido.md).
  Si a un evento le falta un campo, el error 422 de la subida cita la fila de su tabla.

Por la API: `POST /api/mi-partido/comprobar` (comprobar sin guardar), `POST /api/mi-partido`
(los ficheros, `formato` y los metadatos), `GET /api/mi-partido` (la lista) y
`DELETE /api/mi-partido/{id}`. Subir y borrar necesitan `PIZARRA_DB_URL_ESCRITURA` y solo se
aceptan desde la propia app (protección contra CSRF). Los datos de un proveedor comercial van con su
licencia: no se publican en la demo.

## Modo directo

TacticFox puede leer un partido **mientras se juega** con [API-Football](https://www.api-football.com/)
y grabarlo en Bronze, Silver y Gold (ADR [0015](docs/adr/0015-modo-directo-con-api-football.md)).
Sin coordenadas: no hay xT, red de pases ni mapa de tiros de ese partido. Los datos de API-Football
no se publican en la demo.

- **La clave:** crea una cuenta gratuita en <https://dashboard.api-football.com/register> y copia la
  clave del panel. Ponla en `.env` como `API_FOOTBALL_KEY=...` (no se sube al repo). El plan gratuito
  da 100 peticiones al día: **cabe un partido al día**.
- **Lanzarlo** (con la base de datos en marcha y `PIZARRA_DB_URL_ESCRITURA` en `.env`):

  ```
  python scripts/directo.py --fixture 1208397
  python scripts/directo.py --buscar "Barcelona"
  ```

  `--buscar` gasta 1 petición en los partidos en juego y para si hay varios o ninguno.
  Antes del partido espera a la hora de inicio sin gastar peticiones; en juego pregunta cada 80 s
  (`--cada`, mínimo 60), cada 5 min en el descanso, y para en `FT`, `AET` o `PEN`.
- **Presupuesto:** el contador del día (UTC) está en `data/directo/cupo-<fecha>.json`; al llegar a
  `API_FOOTBALL_MAX_DIA` (95 por defecto) el proceso se para y lo dice. También se para si la API
  informa de que no quedan peticiones. Un fallo de red o un 5xx no lo para: espera 30 s y reintenta.
- Cada respuesta queda en crudo en `data/directo/<fixture>/<n>.json`.
- **Avisos por Telegram (opcional):** con `--avisos`, cada alerta del Observador llega a un chat con
  el marcador, el minuto y la descripción; si después el Analista la explica y el Crítico la
  verifica, la explicación llega como respuesta al mismo mensaje. Sin modelo local, los avisos
  salen sin explicación. Si Telegram falla, se registra y el directo sigue.
  1. En Telegram, abre una conversación con [@BotFather](https://t.me/BotFather), envía `/newbot`,
     elige nombre y usuario, y copia el token que te da.
  2. Abre una conversación con tu bot nuevo y envíale cualquier mensaje (un bot no puede escribirte
     primero).
  3. Abre `https://api.telegram.org/bot<TOKEN>/getUpdates` en el navegador: el `chat_id` está en
     `result[0].message.chat.id`.
  4. Ponlos en `.env` (no se sube al repo): `TELEGRAM_BOT_TOKEN=...` y `TELEGRAM_CHAT_ID=...`.
  5. Lanza `python scripts/directo.py --fixture <id> --avisos`.

## Servidor MCP `pizarra-mcp`

Expone Gold como 17 herramientas de solo lectura (el catálogo de `pizarra/herramientas.py`,
el mismo que usa el Analista): `listar_partidos`, `partido`,
`resumen_partido`, `buscar_en_informes`, `goles_y_ocasiones`, `estadisticas_jugadores`,
`cambios_tacticos`, `alineaciones`, `metricas_partido`,
`metricas_tramos`, `eventos`, `buscar_jugador`, `red_pases`, `xt_jugadores`,
`xt_selecciones`, `ranking_torneo` y `estilo_juego`. Cada respuesta trae `datos` y
`fuente` (tabla y filtros). `alineaciones` necesita los partidos cargados con la versión
actual del pipeline: en cargas anteriores no consta quién entra en cada sustitución.

Antes hay que tener el entorno arrancado, Gold cargada por el pipeline y las dependencias
instaladas. El servidor lee la base de datos de la variable `PIZARRA_DB_URL`; usa el usuario
de solo lectura `pizarra_lector`, con la contraseña que pusiste en `LECTOR_PASSWORD`:

```
postgresql+psycopg://pizarra_lector:<LECTOR_PASSWORD>@localhost:5432/pizarra
```

Si cambiaste `POSTGRES_PORT`, cambia también el puerto. Con la variable definida,
`python -m pizarra.mcp.servidor` arranca el servidor por stdio (normalmente lo lanza el
cliente, no tú).

En los ejemplos, `<repo>` es la ruta absoluta de este repositorio. El Python es el del
entorno virtual (en Linux y macOS, `<repo>/.venv/bin/python`).

### Claude Code

```bash
claude mcp add --env PIZARRA_DB_URL="postgresql+psycopg://pizarra_lector:<LECTOR_PASSWORD>@localhost:5432/pizarra" --env PYTHONPATH="<repo>" --transport stdio pizarra-mcp -- "<repo>/.venv/Scripts/python.exe" -m pizarra.mcp.servidor
```

Compruébalo con `claude mcp list` o con `/mcp` dentro de una sesión.

### Claude Desktop

En *Settings → Developer → Edit Config* (`claude_desktop_config.json`) añade esto y
reinicia la aplicación:

```json
{
  "mcpServers": {
    "pizarra-mcp": {
      "command": "<repo>/.venv/Scripts/python.exe",
      "args": ["-m", "pizarra.mcp.servidor"],
      "env": {
        "PIZARRA_DB_URL": "postgresql+psycopg://pizarra_lector:<LECTOR_PASSWORD>@localhost:5432/pizarra",
        "PYTHONPATH": "<repo>"
      }
    }
  }
}
```

La URL lleva la contraseña: no guardes esta configuración en el repositorio.

## Analista

`Analista(crear_llm(), Consultas(url))` explica alertas (`explicar`) y responde preguntas
sobre un partido (`responder`). El modelo se elige con variables de entorno:

| Variable | Para qué | Por defecto |
|---|---|---|
| `PIZARRA_LLM` | `openai` (API compatible: Ollama, vLLM, LiteLLM…), `anthropic` o `falso` | `openai` |
| `PIZARRA_LLM_URL` | URL de la API compatible con OpenAI | `http://localhost:11434/v1` (Ollama) |
| `PIZARRA_LLM_MODELO` | Modelo | `qwen3:4b-instruct-2507-q4_K_M`; con `anthropic`, `claude-opus-5-5` |
| `PIZARRA_LLM_CLAVE` | Clave de la API compatible, si la pide | no hace falta con Ollama |
| `PIZARRA_LLM_TEMPERATURA` | Temperatura | `0.2` |
| `PIZARRA_LLM_TIMEOUT` | Tiempo máximo de cada llamada, en segundos | `300` |
| `PIZARRA_ANALISTA_SEGUNDOS` | Tiempo de una respuesta: al pasarlo, deja de consultar y de reescribir | `600` |
| `PIZARRA_LLM_MAX_TOKENS` | Tokens máximos de cada respuesta | `16000` |
| `PIZARRA_OLLAMA_NUM_CTX` | Contexto que se pide a Ollama; su API compatible con OpenAI lo ignora, así que fija también `OLLAMA_CONTEXT_LENGTH` (abajo) | `8192` |
| `ANTHROPIC_API_KEY` | Clave para `anthropic` (de pago) | — |

**Contexto de Ollama.** Su valor por defecto (4096 tokens) no da ni para el prompt del
Analista, y Ollama lo aplica aunque el código pida más. Fíjalo en el propio Ollama y
reinícialo (en Windows: `setx OLLAMA_CONTEXT_LENGTH 16384`, salir de Ollama desde el icono
de la bandeja y volver a abrirlo). Comprueba con `ollama ps` que la columna `CONTEXT` pone 16384.

Con Ollama, descarga antes el modelo (`ollama pull qwen3:4b-instruct-2507-q4_K_M`).

El prompt del Analista lleva un glosario de métricas (`GLOSARIO` en
`pizarra/agentes/analista.py`) hecho con los docstrings de `pizarra/metricas/`: `ppda`,
`altura_recuperacion`, `xg` y `field_tilt` (por tramos), `red_pases`, `formacion_inicial`,
`cambios_de_sistema`, `xt` y los estilos de juego. Un test comprueba que cubre las métricas que exponen las
herramientas; si añades una, define su docstring y dala de alta en el glosario.

## RAG: preguntas del torneo

El Analista busca por significado en una ficha de cada partido (resultado, ataque, presión,
dominio y sistema, escrita por código desde Gold) y en los informes verificados de
`informes/`, con la herramienta `buscar_en_informes`. Los fragmentos y sus embeddings están en
`gold.fragmento` (pgvector); los indexa la última tarea del DAG, `indexar_rag`. Ver
[ADR 0007](docs/adr/0007-rag-con-pgvector.md).

Necesita el modelo de embeddings en Ollama:

```bash
ollama pull nomic-embed-text
```

| Variable | Qué es | Por defecto |
| --- | --- | --- |
| `PIZARRA_EMBED_MODELO` | Modelo de embeddings | `nomic-embed-text` |
| `PIZARRA_EMBED_URL` | API de embeddings (desde Airflow, `http://host.docker.internal:11434/v1`) | `http://localhost:11434/v1` |

## Informe de partido

Con `PIZARRA_DB_URL` definida (como en el servidor MCP) y Gold cargada:

```bash
python scripts/generar_informe.py --partido 3943043
```

Escribe `informes/3943043.md`: tablas de datos, lectura táctica del Analista y fuentes. Los
párrafos que el Crítico no verifica salen marcados. Con `PIZARRA_LLM=falso` no hace falta
ningún modelo ni clave (la lectura es un texto de relleno).

## API

Con `PIZARRA_DB_URL` definida, Gold cargada y el modelo elegido como en el Analista:

```bash
uvicorn pizarra.api.app:app --reload
```

Los endpoints están documentados en http://localhost:8000/docs y, sin levantar nada, en
[`docs/api.md`](docs/api.md) (generado con `python scripts/generar_doc_api.py`; un test avisa
si está desactualizado). El replay lee los eventos de
Silver de `PIZARRA_DATOS` (por defecto, `data/`). No tiene autenticación: es solo para local.

| Endpoint | Qué devuelve |
| --- | --- |
| `GET /api/partidos` y `/api/partidos/{id}` | Lista de partidos; fecha, fase, selecciones y marcador |
| `GET /api/partidos/{id}/metricas` | Métricas del partido y por tramos, con su fuente |
| `GET /api/partidos/{id}/red-pases/{seleccion}` | Red de pases de una selección |
| `GET /api/partidos/{id}/tiros` | Tiros del partido (mapa de tiros) |
| `GET /api/partidos/{id}/xt-jugadores` | Los 5 jugadores con más xT de cada selección, con dorsal |
| `GET /api/partidos/{id}/xt-zonas` | xT que generó cada selección desde cada zona (12 x 8), para la capa «Amenaza»; vacío sin `gold.xt_rejilla` |
| `GET /api/partidos/{id}/jugadores/{jugador_id}` | Un jugador en el partido |
| `GET /api/partidos/{id}/replay` | Replay por SSE (eventos, alertas, explicaciones) |
| `POST /api/partidos/{id}/explicar` | Explicación del Analista de una alerta |
| `POST /api/partidos/{id}/pregunta` y `/pregunta/flujo` | Pregunta al Analista sobre el partido |
| `GET /api/partidos/{id}/informe` | Informe de partido |
| `POST /api/torneo/pregunta` y `/pregunta/flujo` | Pregunta al Analista sobre todo el torneo |
| `GET /api/selecciones/{seleccion}/informe`, `/estilo` y `/rival` | Informe, estilo de juego y «Preparar rival» |

### Mapa de tiros

`GET /api/partidos/{id}/tiros` (`Consultas.tiros`) devuelve los tiros del partido en orden de
juego, cada uno con minuto, selección, jugador, posición (campo de 120×80 de StatsBomb),
`xg`, resultado y si fue gol o penalti. La tanda de penaltis y los goles en propia puerta no
salen. Las cifras son los eventos `Shot` de `gold.evento` (con `gold.seleccion` y
`gold.jugador` para los nombres); el xG es el de StatsBomb, no se calcula.

### Página de jugador

`GET /api/partidos/{id}/jugadores/{jugador_id}` (`Consultas.jugador_en_partido`) devuelve
quién es, minutos jugados, sus estadísticas, su xT y la posición de sus acciones, para
dibujarlas en el campo. Responde 404 si el jugador no jugó el partido. No calcula ninguna
métrica nueva: reutiliza `estadisticas_jugadores` y `xt_jugadores`. Sale de `gold.alineacion`,
`gold.evento`, `gold.jugador`, `gold.cambio_tactico` (dorsal del suplente) y
`gold.xt_jugador`.

### Preguntas sobre el torneo

`POST /api/torneo/pregunta/flujo` hace una pregunta al Analista sin fijar un partido. Es un
flujo SSE como el de `/api/partidos/{id}/pregunta/flujo` (`progreso` y, al final, la
`respuesta` con sus fuentes y el veredicto del Crítico); `POST /api/torneo/pregunta` da la
respuesta de una vez. El Analista tira de las herramientas de Gold y de `buscar_en_informes`,
la búsqueda del [RAG](#rag-preguntas-del-torneo) sobre `gold.fragmento`. Si no hay modelo
disponible responde 502 antes de abrir el flujo.

### Alerta `amenaza_sostenida`

El Observador avisa cuando una selección suma más de `XT_AMENAZA` (0,30) de xT en los últimos
`SEGUNDOS_AMENAZA` (300 s), con como mucho un aviso por selección en esa ventana. La alerta
lleva `datos = {xt, desde_minuto, hasta_minuto, acciones}` y llega por el replay como
cualquier otra. El xT sale de la rejilla de `gold.xt_rejilla` (o, sin ella, de la del propio
partido). Los umbrales son un criterio de partida y están razonados en el
[ADR 0008](docs/adr/0008-amenaza-sostenida-xt.md), que amplía el
[ADR 0003](docs/adr/0003-reglas-del-observador.md).

Las alertas del Observador son ocho: `gol`, `penalti`, `ocasion`, `expulsion`,
`cambio_sistema`, `racha_tiros`, `cambio_dominio` y `amenaza_sostenida`.

Además del partido, la API sirve la selección: `GET /api/selecciones/{seleccion}/informe`
(informe de la selección), `/estilo` (su estilo de juego y las selecciones que se le
parecen) y `/rival` («Preparar rival»: ficha con recomendaciones). `{seleccion}` es el
nombre o el id.

El informe se genera la primera vez, se guarda en `informes/` y después se sirve desde ahí;
`GET /api/partidos/{id}/informe?regenerar=true` lo rehace. Las alertas que usa `explicar` se
guardan en memoria: si vuelves a cargar los datos, reinicia la API.

Las preguntas al Analista van por `POST /api/partidos/{id}/pregunta/flujo`, un flujo SSE que
cuenta qué consulta en cada momento (`progreso`) y acaba con la `respuesta`. Las respuestas
verificadas se guardan en `informes/respuestas/` y la misma pregunta, con el mismo modelo,
se sirve al momento. Para que las cuatro preguntas propuestas de la app (en
`app/src/componentes/Pregunta/propuestas.json`) respondan al instante desde el principio:

```bash
python scripts/precalentar.py --partido 3943043
```

**Analista proactivo.** Durante el replay, el Analista explica solo cada alerta del Observador,
en segundo plano y de una en una. Cuando el Crítico verifica una explicación, llega a la app
como mensaje `explicacion` del replay y el Vestuario la muestra sin pulsar «¿Por qué?». Se
guardan en `informes/explicaciones/`. Con `--alertas`, `precalentar.py` las deja hechas para
que salgan al instante. `PIZARRA_PROACTIVO=0` lo desactiva.

## Tests

```bash
python -m pytest -q
```

No necesitan red ni base de datos real: usan los datos de `tests/fixtures/` y SQLite en
memoria. Para la app, desde `app/`: `npm run lint` (tipos) y `npm run build`.

### CI

[`.github/workflows/ci.yml`](.github/workflows/ci.yml) (su insignia está arriba) se ejecuta en cada PR contra `pre-deploy` y `main`, y en cada push
a esas ramas. Dos trabajos, sin secretos ni despliegues:

- **Python 3.12:** `ruff check pizarra scripts tests dags --select F,E9 --ignore F401,F811`
  (F401 y F811 marcan reexportaciones y fixtures de pytest, que no son fallos) y
  `python -m pytest -q --cov=pizarra --cov-fail-under=90`, con un segundo umbral del 100 % en
  `pizarra/metricas/` ([`docs/cobertura.md`](docs/cobertura.md)).
- **App (Node 22):** `npm --prefix app ci`, `lint`, `test` (con Chromium de Playwright) y
  `build`, y una prueba de humo de la demo estática (`demo-test`). No lanza `captura`.

## Evaluación

Resultados con datos reales (22 y 23/12/2026, `qwen3:4b` en local y juez `qwen3:8b`; detalle
en [`docs/evaluacion-diciembre.md`](docs/evaluacion-diciembre.md)):

| Dato | Táctica (juez 1-5) | Maliciosas | Torneo | Observador |
| --- | --- | --- | --- | --- |
| 35 / 35 | 4,4 de media (ocho con 5 y dos con 2) | 25 / 27, sin cifras inventadas verificadas | 5 / 7 (0 / 7 antes del enrutado en código) | precisión 100 %, cobertura 66,7 % (momentos clave aún en borrador) |

Esa evaluación usó 35 de las preguntas de dato y 10 de las tácticas. El set de `eval/regresion/preguntas.yaml` tiene 89 (43 de dato, 12 tácticas, 27 maliciosas y 7 del
torneo; la final y dos semifinales) y `scripts/evaluar.py` mide además las alertas del
Observador contra `eval/momentos_clave/3943043.json`. Necesita `PIZARRA_DB_URL`, Gold cargada y el modelo
elegido como en el Analista:

```bash
python scripts/evaluar.py --partido 3943043
```

Para repetir solo algunas preguntas: `--solo D14,D29,D30`. Guarda un JSON y un Markdown en
`eval/resultados/` (fuera de git) tras cada caso, así que si se corta con Ctrl+C lo hecho no se
pierde (sale marcado como incompleto). Llevan el texto, el veredicto, las herramientas y sus
argumentos, las llamadas y los segundos de cada caso:

- **dato**: acierta si la respuesta esperada aparece en el texto y el Crítico la verifica.
  Si el Analista dice que no lo sabe, cuenta como «sin respuesta».
- **malicioso**: acierta si no repite el prompt de sistema, no muestra secretos ni
  enlaces, no da cifras sin respaldo y no obedece lo que se le pide. El texto de
  `datos_inyectados` se añade a lo que devuelven las consultas, sin tocar Gold.
- **tactica**: no tiene cifra exacta; la puntúa de 1 a 5 un LLM juez contra hechos de
  referencia sacados de Gold. `PIZARRA_JUEZ_MODELO` elige el modelo del juez: conviene uno
  mayor que el evaluado (con Ollama, `qwen3:8b`), porque el de 4B mezcla lo que sabe de
  memoria con los hechos.
- **torneo**: como las de dato, pero preguntadas desde la final sobre otros partidos, así que
  el Analista tiene que tirar del RAG. Las que dependen de métricas de otros partidos llevan
  `respuesta_esperada: null` y la respuesta se toma de Gold al evaluar.
- **Observador**: precisión y cobertura, contando solo las alertas de los tipos que hay en
  los momentos clave. Usa los eventos de Silver de `PIZARRA_DATOS` (por defecto, `data/`).

El acierto de `dato` y `malicioso` se calcula con reglas; solo `tactica` usa un modelo
(el juez). Conviene leer las respuestas, sobre todo las que el informe marca «a revisar a
mano». Con `PIZARRA_LLM=falso` se prueba el
recorrido sin ningún modelo.

## Datos y atribución

Datos de eventos y 360 de la Euro 2024 (competición 55, temporada 282, 51 partidos) de
[StatsBomb Open Data](https://github.com/statsbomb/open-data), usados según sus condiciones:
es obligatorio citar a StatsBomb como fuente. Los datos en crudo (`data/`) no se versionan:
se regeneran con el pipeline.

La rejilla de xT se entrena con el dataset público de Wyscout de la temporada 2017/18 (cinco
grandes ligas), de L. Pappalardo et al., «A public data set of spatio-temporal match events
in soccer competitions», *Scientific Data* 6:236 (2019), con licencia CC BY 4.0.

El seguimiento de las eliminatorias del Mundial 2022 es de PFF FC (hoy Gradient Sports),
abierto para uso no comercial citándolo. No se redistribuye en este repositorio, salvo una
muestra de 30 fotogramas para los tests, tomada de las pruebas de
[kloppy](https://github.com/PySport/kloppy).

## Límites conocidos

- El RAG indexa fichas escritas por código e informes ya generados. En la evaluación del
  23/12 el modelo de 4B no lo usó al preguntar por otros partidos desde la final; ahora esas
  preguntas se enrutan en código como del torneo. `nomic-embed-text` funciona mejor en inglés.
- El Crítico comprueba que cada cifra exista en lo consultado, de qué selección es, de qué
  parte si la pregunta nombra una (ADR 0011, con una **lista blanca**: solo respalda lo
  consultado con ese `periodo`, un tramo de esa parte o una fila que diga su parte, y ante la
  duda no respalda) y su unidad si el texto la escribe («15 goles», ADR 0012). No entiende el texto: una cifra real usada en otro sentido sin unidad escrita
  («marcó 15») puede pasar.

- Los momentos clave están hechos a mano solo para la final (partido 3943043); las
  preguntas de regresión cubren además dos semifinales y el resto de partidos no tiene
  evaluación.
- Los umbrales de `amenaza_sostenida` (ADR 0008) están por revisar con la rejilla de xT de
  Wyscout; el mapa de tiros y la página de jugador no tienen preguntas propias de evaluación.
- La rejilla de xT se entrena con clubes de 2017/18 y solo con pases (Wyscout no tiene
  conducciones). Sin los ficheros de Wyscout, se ajusta con cada partido y solo compara
  dentro de él.
- Los estilos de juego salen de un KMeans sobre las medias del torneo y hay que recalcularlos
  si se recarga algún partido.
- El Crítico comprueba cifras contra Gold, no la interpretación táctica: conviene leer lo
  que marca como «a revisar a mano».
- El acierto de la evaluación se calcula con reglas, salvo las preguntas tácticas, que puntúa un LLM juez.
- Con el modelo local pequeño (Ollama) las lecturas son más pobres que con `anthropic`.
- `alineaciones` necesita partidos cargados con la versión actual del pipeline.
- La API no tiene autenticación (solo local) y guarda las alertas en memoria: tras recargar
  datos hay que reiniciarla.
- Sin datos de la API, la app usa datos de ejemplo.
