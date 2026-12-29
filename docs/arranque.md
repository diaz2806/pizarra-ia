# Arrancar TacticFox en local

Lo de cada día: la base de datos ya está cargada y se guarda entre sesiones. Unos 2 minutos.

## Antes

1. Abre **Docker Desktop** y espera a que diga *Engine running*.
2. Abre **Ollama** si vas a usar al Analista («¿Por qué?» y el chat).

## Arrancar (un comando)

En PowerShell:

```
cd C:\Users\albfi\proyectos\pizarra-ia
```
```
powershell -ExecutionPolicy Bypass -File scripts\arrancar.ps1
```

El script levanta Docker, espera a la base de datos, abre **dos ventanas nuevas** (API y app)
y abre el navegador en http://localhost:5173. Si quedaba una API o una app de otra vez, la cierra.

Para el día a día no hace falta nada más. Las dos ventanas nuevas tienen que quedarse abiertas.

## Después de fusionar un PR

1. En la ventana del script (o en una nueva, en la carpeta del repo): `git pull`
2. Vuelve a lanzar `powershell -ExecutionPolicy Bypass -File scripts\arrancar.ps1`: cierra la API y la app viejas y abre las nuevas.

Si el PR solo toca `app/`, basta con F5 en el navegador.

## Parar

1. Cierra las dos ventanas (API y app).
2. `docker compose stop`

`docker compose down -v` **borra la base de datos**: después habría que recargarla entera con el DAG (más de una hora).

## Si algo falla

| Lo que ves | Qué hacer |
|---|---|
| «Docker no responde» | Abre Docker Desktop y espera a *Engine running*. |
| La app dice «Sin conexión» | La ventana de la API se ha cerrado o tiene un error: vuelve a lanzar el script. |
| El Analista no contesta | Abre Ollama. |
| `[Errno 10048]` en la API | Ya había otra API: vuelve a lanzar el script, que la cierra. |

## Solo cuando cambia el pipeline

Airflow está en http://localhost:8081 (no en 8080). El DAG `pizarra_ingesta` solo hay que lanzarlo
si cambia la carga de datos o tras un `down -v`. Lo de la prueba completa está en [prueba-completa.md](prueba-completa.md).
