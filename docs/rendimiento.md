# Rendimiento de la demo

Generado el 2026-12-25 por `npm --prefix app run rendimiento` (T2301). Móvil (Pixel 7) con la CPU ralentizada ×4 (CDP `Emulation.setCPUThrottlingRate`), build de producción con los datos de ejemplo servido con `vite preview`. Mediana de 3 cargas por página.

Umbrales: LCP ≤ 2.5 s y CLS ≤ 0.1.

## Resultado actual

| Página | Ruta | LCP (ms) | CLS | JS (ficheros · KB) | CSS (ficheros · KB) | Cumple |
| --- | --- | ---: | ---: | ---: | ---: | :---: |
| Inicio | `/` | 1032 | 0.089 | 4 · 233.3 | 1 · 32.1 | sí |
| Partido | `/partido/3943043` | 1160 | 0.000 | 10 · 285.0 | 5 · 49.7 | sí |
| Jugador | `/partido/3943043/jugador/6685` | 1056 | 0.034 | 7 · 408.7 | 5 · 42.1 | sí |

## Balón en el replay

Fotogramas por segundo del balón a ×30, medidos por `npm --prefix app run captura` (`captura.mjs`, que avisa si baja de 50). Última medición, el 25/12/2026 sobre `pre-deploy` (#247, ya anotada en `docs/revision-visual.md`):

| Ancho | fps | Objetivo (≥ 50) |
| ---: | ---: | :---: |
| 1440 px | 60 | sí |
| 1024 px | 60 | sí |
| 390 px | 60 | sí |

Las tres anchuras cumplen. Es la medición con el navegador de pruebas en un portátil, sin CPU ralentizada, así que no es un dato de un móvil real; si importa, el siguiente paso es medir en un dispositivo.

<!-- antes -->
## Antes y después (arreglos de la T2301)

Primera medición, antes de tocar nada (mismas condiciones):

| Página | LCP (ms) | CLS | JS (KB) | CSS (KB) | Cumple |
| --- | ---: | ---: | ---: | ---: | :---: |
| Inicio | 496 | 0.944 (a veces 0.089) | 233.3 | 32.0 | no (CLS) |
| Partido | 1068 | 0.022 | 285.0 | 49.7 | sí |
| Jugador | 436 | 0.854 | 408.7 | 42.0 | no (CLS) |

Causas y arreglos:

- **Pie de página que salta (CLS 0.85-0.94 en Inicio y Jugador):** mientras llegan los datos la página enseña un esqueleto corto y el pie queda a la vista; al llegar los datos baja. Ahora el `main` con esqueleto ocupa la pantalla (`main:has(> [data-forma])` en `base.css`), y el `main` de carga de Jugador usa la misma clase `pagina` que el definitivo, para que no cambie de ancho.
- **Cambio de fuente (CLS 0.02-0.05):** las fuentes tenían `font-display: swap` y se pedían tarde, y el texto cambiaba de tamaño al llegar. Se precargan en `index.html` las tres que usa la primera pantalla (Barlow 400 y 600, Barlow Condensed 700).

Quedan 0.089 de CLS en Inicio (el cuadro de eliminatorias se mueve una vez al montarse): está por debajo del umbral de 0.1, pero justo; no se ha perseguido más.

Otras notas:

- Los LCP (0.4-1.3 s) están muy por debajo de 2.5 s, así que no hizo falta partir el JS. Aun así el chunk principal supera los 500 KB (aviso de Vite), que es lo primero que habría que partir si el LCP empeora.
- Se mide el build de producción con los datos de ejemplo, no la demo estática (`VITE_MODO=estatico`): esa necesita `app/public/demo`, que se genera desde Gold y no está en el repo. El JS y el CSS de la demo serían los mismos salvo el cliente de datos.
- `npm --prefix app run rendimiento -- --detalle` imprime qué elementos se desplazan.
- Las cifras varían unos cientos de ms de una ejecución a otra: es una medición con CPU emulada.
<!-- /antes -->
