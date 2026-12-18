# Revisión visual de la app (12/12/2026)

Origen: `npm run captura` (4 rutas × 3 tamaños, más los pasos del replay) y revisión a ojo de
`app/capturas/`. Los fallos automáticos salen de las comprobaciones de `captura.mjs`
(`comprobarAccesibilidad` y `comprobarContrastes`, sin axe-core).

**Actualización del cierre visual (12/12/2026):** tras las tareas de accesibilidad (#79, #87),
estados de carga/vacío/error (#78) e informe (#86), `npm run captura` termina sin fallos. Los
hallazgos «Resuelto» ya no los detectan las comprobaciones automáticas; los «Abierto» siguen tal
cual se ven en las capturas nuevas y no se han tocado en este cierre.

Severidad original: **alta** = impide usar o leer; **media** = degrada la experiencia o rompe una
regla del proyecto; **baja** = pulido.

Reglas comprobadas sin fallos: botones e imágenes con nombre accesible, un solo `h1` por ruta,
foco visible en el primer elemento enfocable, sin scroll horizontal ni errores de consola.

## Pizarra (ruta `/partido/:id`)

| Estado | Hallazgo | Tamaño | Cómo se ve |
| --- | --- | --- | --- |
| Resuelto | Los botones de velocidad `×1`, `×10`, `×30` medían 44×42 px; `captura` ya no marca ningún objetivo táctil < 44 px | móvil | `captura` |
| Resuelto | `--roja` como texto (`.error` de Controles) no llegaba a 4,5:1. Ahora el texto usa `--roja-texto` (`#ff8a8e`); `--roja` queda para bordes y rellenos | todos | contraste calculado |
| Abierto (baja) | En el campo de la captura `partido-pases-movil` las flechas y los jugadores son pequeños; la leyenda ocupa tres líneas | móvil | captura |

## Informe (`/partido/:id/informe`)

| Estado | Hallazgo | Tamaño | Cómo se ve |
| --- | --- | --- | --- |
| Resuelto | Los enlaces «Volver al partido» y «StatsBomb Open Data» ya no se marcan como objetivo táctil < 44 px | móvil | `captura` |
| Resuelto (media) | El título y las tablas usaban los nombres en inglés («Spain – England») mientras el resto de la app usa los nombres en español («España»). `Informe.tsx` traduce los nombres de selección del markdown con `SELECCIONES` antes de pintarlo | todos | captura `informe-escritorio` |
| Abierto (baja) | Las tablas largas (dominio por tramos) no tienen el nombre de la selección con su color/bandera como en el marcador | todos | captura |
| Abierto (baja) | «Volver al partido» es un enlace subrayado; no tiene el aspecto de botón secundario de la cabecera | escritorio | captura |

## Chat (pestaña Pregunta)

| Estado | Hallazgo | Tamaño | Cómo se ve |
| --- | --- | --- | --- |
| Resuelto, por revisar en un móvil real | El cuadro «Escribe tu pregunta» y el botón «Preguntar» quedaban tapados por la barra fija inferior. Con la barra, el contenido tiene ya margen inferior (el aviso de StatsBomb queda debajo de la barra); la captura de viewport lo corta solo por el encuadre | móvil | `partido-pregunta-movil` |
| Abierto (baja) | Las cuatro propuestas de pregunta ocupan una fila cada una y empujan el cuadro de texto hacia abajo | móvil | captura |

## Inicio (`/`)

| Estado | Hallazgo | Tamaño | Cómo se ve |
| --- | --- | --- | --- |
| Abierto (baja) | En el cuadro de eliminatorias la columna «Final» queda con mucho hueco vertical y los octavos obligan a hacer scroll largo | tableta | `inicio-tableta` |
| Abierto (baja) | La fecha y el texto de penaltis usan `--cal-tenue` en cuerpo pequeño (cumple 4,5:1, pero está cerca del límite) | todos | captura |

## Pestañas (barra inferior de móvil: Directo, Vestuario, Datos, Pregunta)

| Estado | Hallazgo | Tamaño | Cómo se ve |
| --- | --- | --- | --- |
| Resuelto, por revisar en un móvil real | La barra fija tapaba el final del contenido de cada pestaña (ver Chat) | móvil | captura |
| Resuelto (media) | La pestaña activa se marcaba solo con color y una línea fina amarilla; la inactiva `--cal-tenue` quedaba tenue. Ahora la activa lleva además negrita, subrayado, fondo y barra de 5 px, y la inactiva usa `--cal` | móvil | captura |

## Resultado de las comprobaciones automáticas

`npm run captura` termina con código 0: todos los pares de texto cumplen 4,5:1 (con `--roja-texto`
en lugar de `--roja`), sin objetivos táctiles < 44 px en móvil, sin scroll horizontal ni errores de
consola. Además captura el estado de carga (`informe-carga-escritorio.png`) y el de error
(`informe-error-escritorio.png`) del informe, y comprueba que «Reintentar» vuelve a pedir los datos.
