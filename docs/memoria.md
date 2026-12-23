# Pizarra IA (TacticFox) · memoria del proyecto

Capstone del curso «Desarrollador 10x con IA». Estado a 21/12/2026, sobre la rama `pre-deploy`. Repositorio: https://github.com/diaz2806/pizarra-ia

## Problema

Un partido de fútbol genera unos 3.300 eventos (la final de la Euro 2024 tiene 3.304: 915 pases y 25 tiros). Las estadísticas habituales dan totales, pero no explican el porqué. Un chatbot genérico sí lo explica, pero inventa cifras que nadie puede comprobar. El objetivo es un analista táctico en el que cada afirmación se apoye en un dato verificable.

## Solución

Pizarra IA estudia los 51 partidos de la Euro 2024, explica con datos cómo jugó cada selección y, al reproducir un partido, avisa por sí sola de lo relevante. Se basa en una regla: **las cifras las calcula el código y el LLM solo las interpreta**. Un crítico rechaza toda cifra que no coincida con los datos.

## Arquitectura

1. **Datos.** StatsBomb Open Data, Euro 2024 (competición 55, temporada 282), citado como fuente en el proyecto y en la app.
2. **Pipeline Medallón con Airflow** (`dags/pizarra_ingesta.py`). Bronze guarda el JSON crudo; Silver lo aplana y lo valida con Pandera; Gold son 15 tablas de PostgreSQL (esquema `gold`): 6 de datos, 8 de métricas (incluida la rejilla de xT) y `fragmento` del RAG.
3. **Métricas en Python puro** (`pizarra/metricas/`), cada una con su test y su docstring (que es el glosario del Analista): formaciones, dominio por tramos con field tilt, presión (PPDA y altura de recuperación), red de pases, **xT** (amenaza esperada por jugador y selección) y **estilos de juego** (KMeans sobre las medias por selección). Se calculan en el DAG y se guardan en Gold.
4. **Capa de consultas de solo lectura y servidor MCP** (`pizarra-mcp`). Un único catálogo de 16 herramientas, que incluye `xt_jugadores`, `xt_selecciones`, `estilo_juego` y `buscar_en_informes` (RAG), sirve al Analista y al MCP: ambos ven las mismas cifras.
5. **Tres agentes.** El **Observador** emite alertas por reglas, sin LLM (ocho tipos: gol, penalti, ocasión, expulsión, cambio de sistema, racha de tiros, cambio de dominio y, nueva, `amenaza_sostenida`). El **Analista** es un LLM con las herramientas (Ollama con `qwen3:4b-instruct-2507-q4_K_M`; `anthropic` como alternativa). El **Crítico** comprueba cada cifra contra Gold, sin LLM.
6. **API FastAPI** (ADR 0005) con replay por SSE, informe de partido, pregunta al Analista y, nuevos, informe de selección (`/api/selecciones/{seleccion}/informe`), estilo de juego (`/estilo`) y «Preparar rival» (`/rival`). Ningún endpoint escribe en la base de datos.
7. **App React + Vite + TypeScript** con pizarra 2D, vestuario de alertas, informe y pregunta con fuentes, y pantallas de selección (informe, estilo de juego y Preparar rival).
8. **Evaluación.** Momentos clave de la final marcados a mano (con un borrador generado para otros partidos), un set de regresión de **87 preguntas** (43 de dato, 10 tácticas, 27 maliciosas y 7 del torneo) sobre la final y dos semifinales, un runner propio (`scripts/evaluar.py`) y un **LLM como juez** que puntúa de 1 a 5 las preguntas tácticas. La observabilidad con Langfuse es opcional.
9. **Novedades del lote 5.**
   - **Mapa de tiros:** `/api/partidos/{id}/tiros`, con los eventos `Shot` de `gold.evento` y su xG de StatsBomb.
   - **Página de jugador:** `/api/partidos/{id}/jugadores/{jugador_id}`, con minutos, estadísticas, xT y acciones con posición, desde `gold.alineacion`, `gold.evento` y `gold.xt_jugador`.
   - **Preguntas sobre el torneo:** `/api/torneo/pregunta/flujo` (SSE), con las herramientas de Gold y el RAG (`gold.fragmento`).
   - **Alerta `amenaza_sostenida`:** suma de xT de una selección en 5 minutos por encima de 0,30 (ADR 0008).

## Decisiones

- **ADR 0001 (aceptado).** StatsBomb Open Data: datos ricos, abiertos y estables, que permiten reproducir partidos como si fueran en directo. A cambio hay que citar a StatsBomb y el modo directo exigirá otra fuente.
- **ADR 0002 (modelo Gold, aceptado).** Identificadores de StatsBomb en todas las tablas, de modo que cada cifra se rastrea hasta filas concretas. El código confirma el modelo y lo amplía con las siete tablas de métricas. Coste: `crear_tablas` no migra y un cambio de columnas obliga a recargar desde Bronze. El xT solo compara dentro de un mismo partido.
- **ADR 0003 (reglas del Observador, aceptado).** Siete reglas y umbrales elegidos a mano, no calibrados y probados solo con la final (por ejemplo, ocasión con xG ≥ 0,3). El código coincide con el ADR.
- **ADR 0004 y 0005 (aceptados).** LLM local con Ollama; API FastAPI con SSE y frontend React.
- **ADR 0006 y 0007 (aceptados).** xT entrenado con Wyscout; RAG con pgvector.
- **ADR 0008 (aceptado, 21/12/2026).** Alerta `amenaza_sostenida` por xT. Amplía el 0003 sin cambiar sus reglas: el Observador pasa de siete a ocho tipos de alerta. Umbrales de partida (300 s, xT 0,30) por revisar con la rejilla de Wyscout.
- **Seguridad.** El texto que viene de los datos es contenido, nunca instrucciones. Un usuario de solo lectura accede a Gold.
- **Proceso.** Cada tarea sale de `pre-deploy` y vuelve a ella con su PR; `main` solo recibe lo que Alberto ha probado.

## Estado

| Bloque | Qué | Estado |
| --- | --- | --- |
| 0 | Repo, harness, Docker | Hecho |
| 1 | Pipeline Bronze → Silver → Gold y DAG | Fusionado en `pre-deploy` |
| 2 | Métricas, incluidas xT y estilos, guardadas en Gold | Fusionado |
| 3 | Servidor MCP | Fusionado |
| 4 | Analista, Crítico e informes verificados (partido, selección, rival) | Fusionado |
| 5 | Replay y Observador | Fusionado |
| 6 | Pizarra 2D y app | Fusionado, con hallazgos visuales abiertos (`docs/revision-visual.md`) |
| 7 | Evaluación | Regresión de 87 preguntas y juez fusionados; **sin ejecutar con el modelo real** |
| 8 | Fase 2 | xT, estilos, Preparar rival y Langfuse hechos; faltan RAG y despliegue |
| 9 | README, vídeo y entrega | README al día; falta el vídeo |

Hay 522 tests (sin red ni base de datos real). «Fusionado» significa que está en `pre-deploy`: Alberto aún no lo ha probado ni pasado a `main`.

## Límites y lo que falta

- Los momentos clave solo están marcados a mano para la final; el Observador no se ha medido en más partidos.
- Aún no se ha lanzado la evaluación completa con Ollama real, así que no hay cifras de acierto que contar.
- Con el modelo local pequeño las lecturas son más pobres que con `anthropic`. El Crítico comprueba cifras, no la interpretación táctica.
- Pendientes de la revisión visual: nombres en español en el informe y marca de la pestaña activa en móvil.

## Próximos pasos

- **Fase 1 (10/01/2027).** Cerrar los hallazgos visuales, migrar los tamaños de letra y espacios a los tokens y probar el flujo completo con los 51 partidos.
- **Fase 2 (21/01/2027).** Evaluar con Ollama real, ampliar momentos clave y regresión a más partidos, RAG sobre los informes y despliegue. Si algo se retrasa, se recorta de la fase 2, nunca de la 1.
- **Entrega (28/01/2027).** README, código y vídeo en GitHub.

## Fuente de los datos

Datos de eventos y de 360: StatsBomb Open Data (https://github.com/statsbomb/open-data), usados bajo sus condiciones de uso, que exigen citar a StatsBomb.
