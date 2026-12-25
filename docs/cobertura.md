# Cobertura de tests

Medida el 25/12/2026 sobre `pre-deploy` con `pytest-cov`, sin red ni base de datos real: fixtures de `tests/fixtures/` y SQLite en memoria.

```
python -m pytest -q --cov=pizarra --cov-report=term-missing
```

## Umbral en el CI

El trabajo `python` de `.github/workflows/ci.yml` mide la cobertura en la misma ejecución de los tests y falla si baja de:

- **90 % en todo `pizarra/`** (`--cov=pizarra --cov-fail-under=90`). La última medida fue del 96 %, así que deja margen para código nuevo sin test completo, pero no para descuidarlo.
- **100 % en `pizarra/metricas/`** (`python -m coverage report --include="pizarra/metricas/*" --fail-under=100`). Es la regla del proyecto: las cifras se calculan en código y cada métrica tiene su test; una línea sin cubrir ahí es una cifra sin comprobar.

Para comprobarlo en local (necesita `pytest-cov`, que está en `requirements.txt`):

```
python -m pytest -q --cov=pizarra --cov-report=term --cov-fail-under=90
python -m coverage report --include="pizarra/metricas/*" --fail-under=100
```

Si el umbral global estorba de verdad, se baja aquí y en el CI a la vez, explicándolo en el PR.

> **Pendiente de remedir.** Tras esta medida se añadieron tests para los cuatro módulos por
> debajo del 95 % (`tests/test_observabilidad.py`, `tests/test_proactivo.py` —nuevo—,
> `tests/test_rag.py` y `tests/test_subida.py`), pero el agente que los escribió no pudo
> ejecutar `pytest-cov` (no está instalado en su entorno y `coverage` no tiene permiso). Las
> cifras de abajo son las del 25/12 anteriores a esos tests y **no** reflejan #244 y #245 ni los
> tests nuevos. Para actualizarlas: `python -m pytest -q --cov=pizarra --cov-report=term-missing`.

**Total de `pizarra/`: 96%** (4288 líneas, 162 sin cubrir).

**`pizarra/metricas/`: 100 %.** La regla del proyecto pide que cada métrica tenga su test, y todas sus líneas pasan por alguno. Las últimas en cubrirse fueron, en `estilos.py`, el error por columnas que faltan y la etiqueta «cercano a la media», y en `lectura.py`, un valor que no es número y una selección sin field tilt.

Que una línea esté cubierta no significa que su resultado esté comprobado: eso lo dicen las aserciones de cada test, con valores esperados calculados a mano.

| Módulo | Líneas | Sin cubrir | Cobertura |
| --- | --- | --- | --- |
| `pizarra/__init__.py` | 0 | 0 | 100% |
| `pizarra/agentes/__init__.py` | 3 | 0 | 100% |
| `pizarra/agentes/analista.py` | 282 | 11 | 96% |
| `pizarra/agentes/critico.py` | 244 | 6 | 98% |
| `pizarra/agentes/informe.py` | 85 | 3 | 96% |
| `pizarra/agentes/informe_seleccion.py` | 68 | 2 | 97% |
| `pizarra/agentes/limpieza.py` | 11 | 0 | 100% |
| `pizarra/agentes/llm.py` | 168 | 7 | 96% |
| `pizarra/agentes/observador.py` | 171 | 1 | 99% |
| `pizarra/agentes/rival.py` | 88 | 5 | 94% |
| `pizarra/api/__init__.py` | 0 | 0 | 100% |
| `pizarra/api/app.py` | 430 | 20 | 95% |
| `pizarra/api/proactivo.py` | 62 | 11 | 82% |
| `pizarra/api/respuestas.py` | 71 | 4 | 94% |
| `pizarra/consultas.py` | 466 | 10 | 98% |
| `pizarra/estatico.py` | 144 | 6 | 96% |
| `pizarra/evaluacion.py` | 367 | 10 | 97% |
| `pizarra/gold/__init__.py` | 3 | 0 | 100% |
| `pizarra/gold/metricas.py` | 16 | 0 | 100% |
| `pizarra/gold/modelo.py` | 43 | 1 | 98% |
| `pizarra/herramientas.py` | 72 | 1 | 99% |
| `pizarra/ingesta/__init__.py` | 0 | 0 | 100% |
| `pizarra/ingesta/adaptadores/__init__.py` | 0 | 0 | 100% |
| `pizarra/ingesta/adaptadores/wyscout.py` | 231 | 3 | 99% |
| `pizarra/ingesta/bronze.py` | 38 | 1 | 97% |
| `pizarra/ingesta/esquemas.py` | 8 | 0 | 100% |
| `pizarra/ingesta/gold.py` | 75 | 0 | 100% |
| `pizarra/ingesta/pipeline.py` | 81 | 1 | 99% |
| `pizarra/ingesta/silver.py` | 61 | 0 | 100% |
| `pizarra/ingesta/subida.py` | 285 | 23 | 92% |
| `pizarra/ingesta/wyscout.py` | 59 | 0 | 100% |
| `pizarra/mcp/__init__.py` | 0 | 0 | 100% |
| `pizarra/mcp/servidor.py` | 38 | 2 | 95% |
| `pizarra/metricas/__init__.py` | 0 | 0 | 100% |
| `pizarra/metricas/calcular.py` | 94 | 0 | 100% |
| `pizarra/metricas/dominio.py` | 18 | 0 | 100% |
| `pizarra/metricas/estilos.py` | 33 | 0 | 100% |
| `pizarra/metricas/formaciones.py` | 11 | 0 | 100% |
| `pizarra/metricas/lectura.py` | 49 | 0 | 100% |
| `pizarra/metricas/presion.py` | 22 | 0 | 100% |
| `pizarra/metricas/red_pases.py` | 13 | 0 | 100% |
| `pizarra/metricas/xt.py` | 68 | 0 | 100% |
| `pizarra/observabilidad.py` | 65 | 14 | 78% |
| `pizarra/rag.py` | 212 | 20 | 91% |
| `pizarra/replay/__init__.py` | 2 | 0 | 100% |
| `pizarra/replay/fuente.py` | 27 | 0 | 100% |
| `pizarra/selecciones.py` | 4 | 0 | 100% |
