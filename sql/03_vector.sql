-- Extensión pgvector para el RAG (ADR 0007). Solo se ejecuta al crear la base de datos;
-- en una que ya existe la crea la tarea `indexar_rag` del DAG.
\connect pizarra
CREATE EXTENSION IF NOT EXISTS vector;
