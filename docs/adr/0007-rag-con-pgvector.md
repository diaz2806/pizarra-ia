# ADR 0007: RAG sobre los partidos con pgvector y embeddings de Ollama

Estado: Aceptado (2026-12-25; propuesto el 2026-12-15).

## Contexto
El Analista solo sabía responder sobre el partido que se mira y con las herramientas de cifras.
Preguntas del torneo («¿en qué partido sufrió más España?», «¿Inglaterra cambió de sistema en
otros partidos?») quedaban fuera. La memoria del Capstone promete en la fase 2 un RAG sobre
los informes de los partidos.

## Decisión
- **Qué se indexa.** Una ficha por partido escrita **por código a partir de Gold**, en cinco
  secciones (resultado, ataque, presión, dominio y sistema), más las secciones `##` de los
  informes verificados que haya en `informes/<partido_id>.md`. Las fichas dan texto de los 51
  partidos sin generar 51 informes con el LLM, y cada cifra sale de Gold.
- **Respaldo de las cifras.** Cada fragmento guarda las cifras, formaciones y tramos que
  contiene. Así el Crítico verifica lo que el Analista saque del RAG igual que el resto: una
  cifra que no esté en los fragmentos recuperados no tiene respaldo.
- **Embeddings.** Con Ollama, por la API compatible con OpenAI (`nomic-embed-text` por
  defecto; `PIZARRA_EMBED_MODELO`). Coherente con el ADR 0004: todo en local.
- **Almacén vectorial.** pgvector, en el mismo PostgreSQL (imagen `pgvector/pgvector:pg16`):
  tabla `gold.fragmento` con una columna `vector` y búsqueda por distancia del coseno (`<=>`).
  Sin otra base de datos que mantener. En SQLite (tests) el vector se guarda como texto y se
  compara en Python.
- **Uso.** Una herramienta más del catálogo, `buscar_en_informes(pregunta, seleccion,
  partido_id, limite)`, que el Analista usa para lo que va más allá del partido. Llega también
  al servidor MCP.
- **Indexado.** La tarea `indexar_rag`, la última del DAG, rehace el índice cada vez. Si Ollama
  no responde, avisa y no indexa: el resto del pipeline no depende del RAG.

## Consecuencias
- El Analista responde preguntas del torneo y las verifica el Crítico.
- La imagen de PostgreSQL pasa de `postgres:16-alpine` a `pgvector/pgvector:pg16`.
- Airflow necesita llegar al Ollama del equipo (`host.docker.internal`) y el paquete `openai`.
- Con 51 partidos hay unos 255 fragmentos: no hace falta índice vectorial (HNSW/IVFFlat); la
  búsqueda exacta es instantánea. Si el corpus crece, se añade.
- `nomic-embed-text` está entrenado sobre todo en inglés. Si la búsqueda en español falla, se
  cambia a un modelo multilingüe (p. ej. `bge-m3`) con `PIZARRA_EMBED_MODELO` y se reindexa.
