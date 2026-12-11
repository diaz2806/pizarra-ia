# Pizarra IA · app

Frontend en React 18 + Vite + TypeScript. El diseño lo marcan la skill
`.claude/skills/pizarra-ui/SKILL.md` y el prototipo `docs/diseno/prototipo-partido.html`.

## Comandos (desde `app/`)

| Comando | Qué hace |
|---|---|
| `npm ci` | Instala las dependencias del `package-lock.json` |
| `npm run dev` | Servidor de desarrollo en http://localhost:5173 |
| `npm run lint` | Comprueba los tipos (`tsc --noEmit`) |
| `npm run build` | Comprueba los tipos y genera `dist/` |
| `npm run captura` | PNG de cada ruta en `capturas/` (escritorio, tableta y móvil) |

Para las capturas hace falta una vez `npm exec --no -- playwright install chromium`.

## Rutas

- `/`: cuadro de eliminatorias y grupos A–F.
- `/partido/:id`: marcador y huecos para campo, momentum, vestuario, cara a cara y pregunta.
- `/camisetas`: muestra de `<Camiseta>` (los tres agentes, cuatro estados, a 64, 28 y 20 px).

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
  `{datos, fuente}`, como `pizarra.consultas`.
- `GET .../metricas`: `{partido: {datos, fuente}, tramos: {datos, fuente}}`.
- `GET .../replay`: mensajes SSE `evento`, `alerta` (con los campos de `Alerta` del
  Observador) y `fin`, tras el que se cierra la conexión.
- `POST .../explicar`: el cuerpo es la alerta. `POST .../pregunta`: `{texto}`. Las dos
  devuelven `{texto, fuentes, veredicto, verificada}`.
- `GET .../informe`: el Markdown como texto.

Datos de [StatsBomb Open Data](https://github.com/statsbomb/open-data).
