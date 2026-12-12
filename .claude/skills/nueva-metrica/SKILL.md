---
name: nueva-metrica
description: Pasos para añadir o cambiar una métrica de Pizarra IA (función, test, Gold, consulta, herramienta del Analista y del MCP, y caso de evaluación). Úsala siempre que una tarea cree o modifique una cifra que el sistema calcula.
---

# Añadir o cambiar una métrica

Regla del proyecto (AGENTS.md): las cifras se calculan en código y toda cifra que se muestra
se puede rastrear hasta una tabla de Gold. El LLM nunca calcula. Sigue los pasos en orden y
no te saltes ninguno: si uno no aplica, dilo en el PR.

## 1. La función, en `pizarra/metricas/`
- En el módulo que toque (`presion.py`, `dominio.py`, `formaciones.py`, `red_pases.py`) o en uno nuevo.
- Recibe DataFrames de Silver y el nombre de la selección; devuelve un número, un DataFrame
  o una tupla. Sin acceso a base de datos ni a red.
- **El docstring es la definición oficial**: el Analista lo recibe como glosario
  (`pizarra/agentes/analista.py`, `GLOSARIO`). Escríbelo para un aficionado: qué mide, con qué
  eventos y filtros, rango de valores y qué significa un valor alto o bajo. Usa «selección»,
  no «equipo», y evita detalles de implementación (`DataFrame`, `ValueError`, `index`).
- Si es una métrica que el Analista debe poder definir, añade la función a la lista de
  `GLOSARIO` en `analista.py`.

## 2. Su test, en `tests/`
- Con datos pequeños construidos a mano (casos límite: sin eventos, una sola selección,
  prórroga) y con la final de `tests/fixtures/eventos_3943043.json`.
- Comprueba el valor exacto, no solo que «no falle».

## 3. Gold
- Si se guarda por partido o por tramo, añade la columna o la tabla en
  `pizarra/gold/metricas.py` y su cálculo en `pizarra/metricas/calcular.py` (orden de `TABLAS`).
- Gold es de solo lectura para los agentes: la carga la hace el pipeline (`pizarra/ingesta/`, DAG de Airflow).

## 4. La consulta, en `pizarra/consultas.py`
- Un método de `Consultas` que devuelve `{"datos": ..., "fuente": {"tabla": ..., "filtros": ...}}`.
- Llama a `self._comprobar_partido(partido_id)` para dar un error claro si el partido no existe.
- Test en `tests/test_consultas.py` con SQLite en memoria.

## 5. La herramienta, en `pizarra/herramientas.py`
- Una entrada en `HERRAMIENTAS` con `_herramienta(...)`: descripción de qué devuelve y qué
  significa cada columna, y cada parámetro con `description`, `enum` o mínimo/máximo.
- Es el **único** catálogo: el Analista y el servidor MCP lo leen de ahí. No dupliques
  descripciones en `analista.py` ni en `pizarra/mcp/servidor.py`.
- El test del catálogo comprueba que el Analista y el MCP exponen lo mismo.

## 6. El Crítico
- Si la herramienta devuelve campos numéricos que no son cifras citables (coordenadas,
  dorsales, ids), asegúrate de que `pizarra/agentes/critico.py` no los toma como respaldo.

## 7. Evaluación
- Añade al menos una pregunta de dato a `eval/regresion/preguntas.yaml` que se responda con
  la nueva métrica (sigue la skill `caso-de-evaluacion`).

## Antes de abrir el PR
- `python -m pytest -q` en verde.
- En el PR, una línea por paso: hecho o no aplica.
