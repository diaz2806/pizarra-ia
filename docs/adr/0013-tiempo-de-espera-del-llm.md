# ADR 0013: Tiempo de espera de cada llamada al LLM

Estado: Aceptado (2026-12-25). Sustituye **solo** el «timeout de 120 s» del [ADR 0004](0004-llm-local-con-ollama.md). El resto de ese ADR sigue vigente.

## Contexto
El ADR 0004 fijó 120 s por llamada al modelo local. En la evaluación del 14/12, con `qwen3:4b` en un portátil sin GPU dedicada, las respuestas largas del Analista y las del juez (`qwen3:8b`) pasaban de 120 s y se cortaban. Esos cortes contaban como fallo aunque la respuesta iba a llegar bien. En #117 se subió a 300 s sin ADR, y el código (`pizarra/agentes/llm.py`, `TIMEOUT = 300`) quedó en desacuerdo con el ADR aceptado.

Desde la T1501 (24/12) hay además un tope por respuesta que se cumple de verdad: `PIZARRA_ANALISTA_SEGUNDOS` (600 s). Cada llamada espera como mucho lo que le queda a ese tope, y se hace sin reintentos (`max_retries=0`).

## Decisión
- Cada llamada al LLM espera hasta **300 s** (`PIZARRA_LLM_TIMEOUT`), o lo que quede del tope de la respuesta si es menos.
- Ese tope sigue en 600 s (`PIZARRA_ANALISTA_SEGUNDOS`). El juez de la evaluación tiene el suyo (`PIZARRA_JUEZ_SEGUNDOS`).
- Los dos valores se cambian por variable de entorno, sin tocar el código: con la API de Claude o con un equipo con GPU se pueden bajar.

## Consecuencias
- Con el modelo local no se pierden respuestas buenas por llegar tarde.
- Quien pregunta en la app puede esperar hasta 10 minutos en el peor caso. Por eso la app enseña el progreso del Analista, y la demo publicada usa respuestas precalculadas (ADR 0009), no el modelo en vivo.
