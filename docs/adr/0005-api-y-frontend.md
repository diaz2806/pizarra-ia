# ADR 0005: API FastAPI con replay por SSE y frontend React + Vite

Estado: Aceptado (2026-12-12)

## Contexto
El capstone se enseña en vídeo: hace falta una interfaz visual que reproduzca un partido, muestre
las alertas del Observador y deje preguntar al Analista. Los agentes y las consultas ya están en
Python.

## Decisión
- **API con FastAPI** (`pizarra/api/app.py`), que envuelve lo que ya existe sin duplicar lógica:
  `Consultas` (solo lectura de Gold), el replay, el Observador, el Analista y el informe.
  Ningún endpoint escribe en la base de datos.
- **Replay por Server-Sent Events** (`GET /api/partidos/{id}/replay`): eventos y alertas fluyen
  en un solo sentido, del servidor al navegador. SSE basta, funciona sobre HTTP normal y se
  reconecta solo; WebSockets solo harían falta si el cliente tuviera que mandar datos en vivo.
- **Frontend con React 18 + Vite + TypeScript estricto** en `app/`, con CSS Modules y tokens,
  sin librerías de componentes ni de gráficos: el campo, el momentum y las barras son SVG propios.
  El diseño lo fija la skill `pizarra-ui` y el prototipo `docs/diseno/prototipo-partido.html`.
- Mientras la API no responde, la app usa datos de ejemplo de `app/src/mocks/`, generados a
  partir de los fixtures con `python scripts/generar_mocks.py`.
- Revisión visual con capturas de Playwright (`npm run captura`), que además falla si hay
  errores en la consola del navegador.

## Consecuencias
- Dos stacks en el repo: los agentes trabajan dentro de `app/` con npm y fuera con Python.
- La API es local y sin autenticación; CORS solo abierto a `http://localhost:5173`.
- Si cambia una consulta o una herramienta, hay que regenerar los mocks para que la app no se desfase.
