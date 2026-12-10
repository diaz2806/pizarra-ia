# Pizarra IA

Analista táctico de fútbol formado por varios agentes de IA. Estudia los 51 partidos de la
Euro 2024, explica con datos cómo jugó cada selección y, al reproducir un partido, avisa por
sí solo de lo relevante. Cada afirmación se apoya en un dato verificable.

> Capstone Project del curso «Desarrollador 10x con IA» (IIA). En construcción.

## Arrancar el entorno (bloque 0)

```bash
cp .env.example .env          # y cambia las contraseñas
docker compose up -d          # PostgreSQL + Airflow
python -m venv .venv && source .venv/bin/activate   # en Windows: .venv\Scripts\activate
pip install -r requirements.txt
jupyter lab notebooks/00_exploracion.ipynb
```

Airflow queda en http://localhost:8080 (o en el puerto que pongas en `AIRFLOW_PORT`). El usuario es `admin` y la contraseña la imprime en
el log al arrancar: `docker compose logs airflow | grep -i password`.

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

## Datos

Datos de eventos de [StatsBomb Open Data](https://github.com/statsbomb/open-data), usados según
sus condiciones: es obligatorio citar a StatsBomb como fuente.
