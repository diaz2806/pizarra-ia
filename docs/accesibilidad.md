# Accesibilidad (axe)

Generado el 2026-12-25 por `npm --prefix app run accesibilidad` (T1901, T2601), con axe-core sobre las páginas de la app con los datos de ejemplo (mocks), en escritorio (1440 × 900), tableta (768 × 1024), móvil (390 × 844). Reglas WCAG 2.0/2.1 A y AA y buenas prácticas. Además de las páginas, mide tres estados: Compartir (respuesta verificada en el chat), el informe en medios de impresión y el modo televisión.

El script sale con error si hay algún fallo critical o serious (así lo usa el CI); los moderate y minor solo se informan.

Decisión (T2601): va al CI (job `app`, tras el build) con el umbral «0 critical y 0 serious». Reutiliza Chromium, ya instalado para los tests, y los mocks, sin API ni base de datos; el coste es el de recorrer 13 pantallas × 3 tamaños (unos minutos).

Arreglado en esta pasada: `region` (la barra de pestañas del móvil va ahora dentro de un `nav` y los controles del modo televisión en una sección con nombre) y `scrollable-region-focusable` (las tablas con desplazamiento horizontal en móvil son enfocables con el teclado).

Lo que axe no puede decir (orden de lectura, anuncios con un lector de pantalla real) queda pendiente de Alberto en `docs/entrega-pendiente.md`.

## Total de fallos por gravedad

| Gravedad | Reglas incumplidas | Elementos |
| --- | ---: | ---: |
| critical | 0 | 0 |
| serious | 0 | 0 |
| moderate | 0 | 0 |
| minor | 0 | 0 |

Las reglas se cuentan una vez por página y pantalla; los elementos, todos los que las incumplen.

# Escritorio (1440 × 900)

## Inicio

Ruta: `/`

Sin fallos.

## Partido

Ruta: `/partido/3943043`

Sin fallos.

## Jugador

Ruta: `/partido/3943043/jugador/6685`

Sin fallos.

## Torneo

Ruta: `/torneo`

Sin fallos.

## Comparar

Ruta: `/partido/3943043/comparar/6685/10955`

Sin fallos.

## Selección

Ruta: `/seleccion/Spain`

Sin fallos.

## Rival

Ruta: `/seleccion/Spain/rival`

Sin fallos.

## Informe

Ruta: `/partido/3943043/informe`

Sin fallos.

## Mi partido

Ruta: `/mi-partido`

Sin fallos.

## Cómo funciona

Ruta: `/como-funciona`

Sin fallos.

## Compartir (respuesta verificada)

Ruta: `/partido/3943043`

Sin fallos.

## Informe impreso

Ruta: `/partido/3943043/informe`

Sin fallos.

## Modo televisión

Ruta: `/partido/3943043?minuto=73`

Sin fallos.

# Tableta (768 × 1024)

## Inicio

Ruta: `/`

Sin fallos.

## Partido

Ruta: `/partido/3943043`

Sin fallos.

## Jugador

Ruta: `/partido/3943043/jugador/6685`

Sin fallos.

## Torneo

Ruta: `/torneo`

Sin fallos.

## Comparar

Ruta: `/partido/3943043/comparar/6685/10955`

Sin fallos.

## Selección

Ruta: `/seleccion/Spain`

Sin fallos.

## Rival

Ruta: `/seleccion/Spain/rival`

Sin fallos.

## Informe

Ruta: `/partido/3943043/informe`

Sin fallos.

## Mi partido

Ruta: `/mi-partido`

Sin fallos.

## Cómo funciona

Ruta: `/como-funciona`

Sin fallos.

## Compartir (respuesta verificada)

Ruta: `/partido/3943043`

Sin fallos.

## Informe impreso

Ruta: `/partido/3943043/informe`

Sin fallos.

## Modo televisión

Ruta: `/partido/3943043?minuto=73`

Sin fallos.

# Móvil (390 × 844)

## Inicio

Ruta: `/`

Sin fallos.

## Partido

Ruta: `/partido/3943043`

Sin fallos.

## Jugador

Ruta: `/partido/3943043/jugador/6685`

Sin fallos.

## Torneo

Ruta: `/torneo`

Sin fallos.

## Comparar

Ruta: `/partido/3943043/comparar/6685/10955`

Sin fallos.

## Selección

Ruta: `/seleccion/Spain`

Sin fallos.

## Rival

Ruta: `/seleccion/Spain/rival`

Sin fallos.

## Informe

Ruta: `/partido/3943043/informe`

Sin fallos.

## Mi partido

Ruta: `/mi-partido`

Sin fallos.

## Cómo funciona

Ruta: `/como-funciona`

Sin fallos.

## Compartir (respuesta verificada)

Ruta: `/partido/3943043`

Sin fallos.

## Informe impreso

Ruta: `/partido/3943043/informe`

Sin fallos.

## Modo televisión

Ruta: `/partido/3943043?minuto=73`

Sin fallos.
