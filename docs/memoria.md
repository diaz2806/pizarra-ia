# Pizarra IA · memoria del proyecto (borrador)

Capstone del curso «Desarrollador 10x con IA». Estado a 12/12/2026, sobre la rama `pre-deploy`. Repositorio: https://github.com/diaz2806/pizarra-ia

## Problema

Un partido de fútbol genera unos 3.300 eventos (la final de la Euro 2024 tiene 3.304: 915 pases y 25 tiros). Las estadísticas habituales dan totales, pero no explican el porqué de lo que pasó. Un chatbot genérico sí lo explica, pero inventa cifras que nadie puede comprobar. El objetivo es un analista táctico en el que cada afirmación se apoye en un dato verificable.

## Solución

Pizarra IA estudia los 51 partidos de la Euro 2024, explica con datos cómo jugó cada selección y, al reproducir un partido, avisa por sí sola de lo relevante. Se basa en una regla: **las cifras las calcula el código y el LLM solo las interpreta**. Un crítico rechaza toda cifra que no coincida con los datos.

## Arquitectura

1. **Datos.** StatsBomb Open Data, Euro 2024 (competición 55, temporada 282). Los datos pertenecen a StatsBomb y se citan como fuente en el proyecto y en la app.
2. **Pipeline Medallón con Airflow** (`dags/pizarra_ingesta.py`). Bronze guarda el JSON crudo, de forma idempotente. Silver lo aplana y lo valida con Pandera. Gold son las tablas de PostgreSQL (esquema `gold`), cargadas partido a partido.
3. **Métricas en Python puro** (`pizarra/metricas/`): formaciones, dominio por tramos de 15 minutos (con field tilt), presión (PPDA y altura de recuperación) y red de pases. Cada una tiene su test, y sus docstrings son el glosario que usa el Analista.
4. **Capa de consultas de solo lectura sobre Gold** y un **servidor MCP propio** (`pizarra-mcp`). Un único catálogo de herramientas sirve al Analista y al servidor MCP, así que ambos ven las mismas cifras.
5. **Tres agentes:**
   - **Observador**: reglas sin LLM sobre el flujo de eventos del replay. Emite alertas (gol, penalti, ocasión, expulsión, cambio de sistema, racha de tiros, cambio de dominio), cada una con las cifras o el `evento_id` que la justifican.
   - **Analista**: LLM con las herramientas sobre Gold (Ollama en local con `qwen3:4b-instruct-2507-q4_K_M`; `anthropic` como alternativa).
   - **Crítico**: comprueba cada cifra contra Gold, sin LLM, y devuelve el informe solo si todas cuadran.
6. **API FastAPI** con replay por SSE, y una **app** React + Vite + TypeScript con una pizarra 2D, el vestuario de alertas, informes y una pregunta al Analista con fuentes.
7. **Evaluación.** Momentos clave de la final marcados a mano, un set de regresión de preguntas (`eval/regresion/preguntas.yaml`) y un runner propio.

## Decisiones

- **ADR 0001 (aceptado).** StatsBomb Open Data como fuente: datos ricos, abiertos y estables, que permiten reproducir partidos como si fueran en directo. A cambio, hay que citar a StatsBomb, y el modo directo exigirá otra fuente (fase 3 opcional).
- **ADR 0002 (propuesto).** Seis tablas en Gold con los identificadores de StatsBomb, de modo que cada cifra se rastrea hasta filas concretas. El coste es que `crear_tablas` no migra: un cambio de columnas obliga a recargar desde Bronze.
- **ADR 0003 (propuesto).** Siete reglas del Observador y sus umbrales (por ejemplo, ocasión con xG ≥ 0,3). Son criterios de partida elegidos a mano y no calibrados: solo se han probado con la final.
- **Seguridad.** El texto que viene de los datos es contenido, nunca instrucciones. Un usuario de solo lectura accede a Gold (mínimo privilegio).
- **Proceso.** Cada tarea sale de `pre-deploy` y vuelve a ella con su PR; `main` solo recibe lo que Alberto ha probado.

## Estado

| Bloque | Qué | Estado |
| --- | --- | --- |
| 0 | Repo, harness, Docker | Hecho |
| 1 | Pipeline Bronze → Silver → Gold y DAG | Fusionado en `pre-deploy` |
| 2 | Cuatro métricas, guardadas en Gold | Fusionado |
| 3 | Servidor MCP | Fusionado |
| 4 | Analista, Crítico e informe verificado | Fusionado |
| 5 | Replay y Observador | Fusionado |
| 6 | Pizarra 2D y app | En curso: funciona, con hallazgos visuales sin corregir (`docs/revision-visual.md`) |
| 7 | Evaluación | Parcial: momentos clave, regresión y runner; falta el LLM como juez |
| 8 | Fase 2 | Pendiente |
| 9 | README, vídeo y entrega | Pendiente |

La suite de tests pasa en verde (más de 400 tests, sin red ni base de datos real). «Fusionado» significa que está en `pre-deploy`: Alberto aún no lo ha probado ni pasado a `main`. Los ADR 0002 y 0003 siguen sin aceptar.

## Próximos pasos

- **Fase 1 (10/01/2027).** Corregir los hallazgos visuales (la barra de pestañas tapa la pregunta en móvil, objetivos táctiles pequeños, contraste de `--roja`), migrar los tamaños de letra a los tokens, aceptar o corregir los ADR 0002 y 0003, y probar el flujo completo con los 51 partidos.
- **Fase 2 (21/01/2027).** xT (amenaza esperada), agrupación de estilos de juego, RAG sobre los informes, «preparar rival», observabilidad con Langfuse, LLM como juez en la evaluación y despliegue. Si algo se retrasa, se recorta de la fase 2, nunca de la 1.
- **Entrega (28/01/2027).** README, código y vídeo en GitHub.

## Fuente de los datos

Datos de eventos y de 360: StatsBomb Open Data (https://github.com/statsbomb/open-data), usados bajo sus condiciones de uso, que exigen citar a StatsBomb.
