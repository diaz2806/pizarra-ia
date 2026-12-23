# TacticFox · app

Frontend en React 18 + Vite + TypeScript. El diseño lo marcan la skill
`.claude/skills/pizarra-ui/SKILL.md` y el prototipo `docs/diseno/prototipo-partido.html`.

## Comandos (desde `app/`)

| Comando | Qué hace |
|---|---|
| `npm ci` | Instala las dependencias del `package-lock.json` |
| `npm run dev` | Servidor de desarrollo en http://localhost:5173 |
| `npm run lint` | Comprueba los tipos (`tsc --noEmit`) |
| `npm run build` | Comprueba los tipos y genera `dist/` |
| `npm run captura` | PNG de cada ruta en `capturas/` (escritorio, tableta y móvil) y del replay: pases, gol, tiros y red |
| `npm run captura -- --entero` | Además reproduce la final a ×30 en tiempo real (~4 min) y falla si el reloj salta |

Para las capturas hace falta una vez `npm exec --no -- playwright install chromium`.

## Rutas

- `/`: cuadro de eliminatorias y grupos A–F.
- `/partido/:id`: marcador, controles del replay (Espacio y ←/→), el campo y el vestuario
  (alertas del Observador; «¿Por qué?» pide la explicación al Analista, de una en una, y
  el Crítico la sella); huecos para momentum, cara a cara y pregunta. En los datos de
  ejemplo, las alertas `cambio_sistema` salen «sin verificar» para ver el sello rojo.
- `/camisetas`: muestra de `<Camiseta>` (los tres agentes, cuatro estados, a 64, 28 y 20 px).

El replay (`src/replay/`) descarga el SSE a la máxima velocidad y marca el ritmo en el
navegador: pausar, cambiar de velocidad y saltar no piden nada más a la API.

## Datos: ejemplo o API

Sin configurar nada, la app usa los datos de ejemplo de `src/mocks/`. Para usar la API:

```bash
VITE_API_URL=http://localhost:8000 npm run dev
```

También vale poner `VITE_API_URL` en `app/.env.local` (no se sube).

Los datos de ejemplo salen de `tests/fixtures/` con el mismo código del proyecto. Se
regeneran desde la raíz con `python scripts/generar_mocks.py`. Incluyen los 51 partidos,
pero métricas, eventos y respuestas solo de la final.

## Estructura

| Carpeta | Qué contiene |
|---|---|
| `src/api/` | Cliente tipado: `tipos.ts` es el contrato |
| `src/mocks/` | La misma interfaz con datos de ejemplo |
| `src/estilos/` | `tokens.css` y colores, siglas y grupo de cada selección |
| `src/componentes/` | Piezas de la interfaz, con CSS Modules |
| `src/paginas/` | Una carpeta por ruta |

## Contrato de la API

- `GET /api/partidos`, `/api/partidos/{id}` y `.../red-pases/{seleccion}`:
  `{datos, fuente}`, como `pizarra.consultas`. Los nodos de la red llevan `dorsal`.
- `GET .../xt-jugadores`: `{datos, fuente}` con los 5 jugadores de cada selección con más xT
  (la local primero, cada grupo de más a menos), con `apodo` y `dorsal`. Es la tarjeta
  «Quién generó más peligro»; el modo estático lee `xt-jugadores.json` del partido.
- `GET .../metricas`: `{partido: {datos, fuente}, tramos: {datos, fuente}}`.
- `GET .../replay`: mensajes SSE `evento`, `alerta` (con los campos de `Alerta` del
  Observador) y `fin`, tras el que se cierra la conexión. Cada evento lleva su `periodo`.
- `POST .../explicar`: el cuerpo es la alerta. `POST .../pregunta`: `{texto}`. Las dos
  devuelven `{texto, fuentes, veredicto, verificada}`.
- `GET .../informe`: el Markdown como texto.

Datos de [StatsBomb Open Data](https://github.com/statsbomb/open-data).
