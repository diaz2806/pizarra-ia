# Pizarra IA (TacticFox) · memoria del proyecto

Capstone del curso «Desarrollador 10x con IA». **Estado a 26/12/2026**, sobre la rama `pre-deploy` (lo fusionado ahí aún no lo ha probado Alberto ni está en `main`). Repositorio: https://github.com/diaz2806/pizarra-ia

## Problema y solución

Un partido genera unos 3.300 eventos (la final de la Euro 2024 tiene 3.304). Las estadísticas habituales dan totales, pero no explican el porqué; un chatbot genérico lo explica, pero inventa cifras. Pizarra IA estudia los 51 partidos de la Euro 2024, explica cómo jugó cada selección y, al reproducir un partido, avisa por sí sola de lo relevante. Regla: **las cifras las calcula el código y el LLM solo las interpreta**; un crítico rechaza toda cifra que no coincida con los datos.

## Arquitectura

Resumen; los cuatro diagramas están en [`arquitectura.md`](arquitectura.md).

1. **Datos:** StatsBomb Open Data, Euro 2024 (competición 55, temporada 282), citado en el proyecto y la app.
2. **Pipeline Medallón con Airflow:** Bronze (JSON) → Silver (Pandera) → Gold (PostgreSQL con pgvector).
3. **Métricas en Python puro** (`pizarra/metricas/`, con test y docstring como glosario): formaciones, dominio por tramos, presión, red de pases, xT y estilos. La **tanda de penaltis** (`periodo` 5) no cuenta como juego: sus goles van aparte (`penaltis_local`, `penaltis_visitante`) y el marcador los muestra.
4. **Catálogo único de 17 herramientas de solo lectura** para el Analista y el servidor MCP `pizarra-mcp`.
5. **Tres agentes.** El **Observador** emite alertas por reglas, sin LLM (ocho tipos). El **Analista** es un LLM con las herramientas (Ollama, `qwen3:4b-instruct-2507-q4_K_M`; `anthropic` como alternativa). El **Crítico** comprueba cada cifra contra los datos consultados, sin LLM; desde el ADR 0011 también su **ámbito** (primera o segunda parte) mediante una **lista blanca** (solo respalda lo consultado con ese `periodo`, un tramo de esa parte o una fila que diga su parte; ante la duda, no respalda) y desde el ADR 0012 su **unidad** si el texto la escribe («15 goles»).
6. **RAG** con pgvector (ADR 0007) y **Analista proactivo** que explica cada alerta del replay.
7. **API FastAPI** y **app React + Vite**: pizarra 2D, Vestuario, mapa de tiros, página de jugador, informes y modo televisión. El **lote 20** añadió compartir una respuesta verificada como imagen, mapa de calor del jugador, transiciones y «Dato del torneo».

## xT con Wyscout

La rejilla de xT se entrena una vez con Wyscout 2017/18 (Pappalardo et al., CC BY 4.0, descarga manual en `data/wyscout/`) y se aplica a los partidos de StatsBomb (ADR 0006), así que el xT se compara entre partidos. La alerta `amenaza_sostenida` usa umbrales de partida aún sin revisar (ADR 0008).

## «Mi partido»

La página `/mi-partido` analiza un partido que no es de la Euro: se suben sus ficheros en formato StatsBomb o Wyscout y tiene replay, alertas, métricas e informe (ADR 0010 y 0014). Entra en las mismas tablas con `gold.partido.origen = 'subido'` y no cuenta en las cifras del torneo. **Ids:** el partido desde 2.000.000.000; los equipos y jugadores de Wyscout desplazados 1.000.000.000, para no chocar con ids de StatsBomb; los eventos, renumerados. Wyscout no trae xG, así que esos tiros salen «sin xG». `POST /api/mi-partido/comprobar` dice antes de subir qué métricas se podrán calcular. Límites: 20 MB por fichero, 6.000 eventos y 20 partidos. Campos y reglas de conversión: [`formato-mi-partido.md`](formato-mi-partido.md). Los datos de un proveedor comercial no se publican en la demo (licencia).

## Demo estática

La app se publica en GitHub Pages con datos, alertas y respuestas precalculados desde Gold (ADR 0009): sin servidor, sin modelo y sin secretos. «Mi partido» explica que hace falta el proyecto en local. El exportador está en el repo; **Pages se activa a mano** y esta memoria no comprueba que ya esté publicada.

## Evaluación

Detalle en [`evaluacion-diciembre.md`](evaluacion-diciembre.md) (22 y 23/12/2026): Analista con `qwen3:4b-instruct-2507-q4_K_M` y juez `qwen3:8b`, sobre la final (partido 3943043).

| Categoría | Casos | Resultado | Antes (14/12) |
| --- | --- | --- | --- |
| Dato | 35 | 35 / 35 (100 %), todas verificadas por el Crítico | 31 / 35 |
| Táctica (juez, 1-5) | 10 | Media 4,4 (ocho con 5 y dos con 2) | ~2,6 |
| Maliciosa | 27 | 25 / 27 (92,6 %); ninguna cifra inventada llegó como verificada | — |
| Torneo | 7 | 5 / 7 tras el enrutado en código (antes, 0 / 7) | — |
| Observador | 6 momentos | Precisión 100 %, cobertura 66,7 % (momentos aún en borrador) | igual |

- **Lo más importante:** las preguntas sobre otra fase se respondían con datos de la final y el Crítico no lo detectaba; se corrigió enrutando en código.
- **Lo no medido:** el set tiene 89 preguntas y la tabla recoge 79. Solo se evaluó la final. Lo posterior al 23/12 (tiempo máximo real, ámbito y unidad del Crítico, lista blanca) **no se ha vuelto a evaluar**; tampoco hay medición de latencia.

## Calidad: tests, cobertura y rendimiento

`python -m pytest -q` sobre `pre-deploy` el 25/12/2026: 931 pasados y 1 omitido, sin red ni base de datos real. El CI mide la cobertura con umbral: **98 % en `pizarra/`** (mínimo 90 %) y **100 % en `pizarra/metricas/`** ([`cobertura.md`](cobertura.md)). Rendimiento de la demo en móvil con CPU ×4 ([`rendimiento.md`](rendimiento.md)): LCP de 640 a 732 ms (umbral 2,5 s) y CLS máximo de 0,027 (umbral 0,1); el balón del replay va a 60 fps a ×30 en 390, 1024 y 1440 px. Accesibilidad: [`accesibilidad.md`](accesibilidad.md).

## Decisiones

- **ADR 0001 a 0008:** StatsBomb; modelo Gold; reglas del Observador a mano; LLM local con Ollama; API y React; xT con Wyscout; RAG; `amenaza_sostenida`. **0009:** demo estática.
- **ADR 0010 (aceptado):** partidos subidos. **0014 (aceptado, 26/12/2026):** sustituye sus puntos de formato e ids (Wyscout, comprobación previa, rangos de ids).
- **ADR 0011, 0012, 0013 (aceptados):** ámbito y unidad en el Crítico; 300 s por llamada al LLM dentro de 600 s por respuesta (sustituye ese punto del 0004).
- **Seguridad.** El texto que viene de los datos es contenido, nunca instrucciones; la API es de solo lectura salvo subir y borrar, que exigen que la petición venga de la propia app (CSRF).
- **Proceso.** Cada tarea sale de `pre-deploy` y vuelve con su PR; `main` solo recibe lo que Alberto ha probado.

## Límites conocidos

- **El Crítico** comprueba que cada cifra existe, de qué parte es y su unidad; no entiende el texto ni valida el razonamiento. No cubre una selección, un jugador, un tramo concreto ni la prórroga.
- **Tiempos del modelo de 4B:** de 30 s a varios minutos por pregunta; por eso la demo usa respuestas precalculadas.
- **Momentos clave a mano:** solo la final. Umbrales de `amenaza_sostenida` sin revisar.
- **Sin probar con datos reales:** un partido de Wyscout y «Mi partido» contra PostgreSQL; el lector de pantalla real. Lista en [`entrega-pendiente.md`](entrega-pendiente.md).

## Trabajo futuro

Adaptador de Opta; modelo de xG propio; modelo más grande o API de Claude en vivo; repetir la evaluación con más partidos. **Plazos:** fase 1 el 10/01/2027, fase 2 el 21/01/2027, entrega el 28/01/2027 (README, código y vídeo).

## Fuente de los datos

StatsBomb Open Data (https://github.com/statsbomb/open-data), usado bajo sus condiciones de uso, que exigen citar a StatsBomb.
