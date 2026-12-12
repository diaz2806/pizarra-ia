# Revisión visual de la app (12/12/2026)

Origen: `npm run captura` (4 rutas × 3 tamaños, más los pasos del replay) y revisión a ojo de
`app/capturas/`. Los fallos automáticos salen de las comprobaciones nuevas de `captura.mjs`
(`comprobarAccesibilidad` y `comprobarContrastes`, sin axe-core). Nada de esto está corregido
todavía: este documento es el punto de partida de las tareas de arreglo.

Severidad: **alta** = impide usar o leer; **media** = degrada la experiencia o rompe una regla
del proyecto; **baja** = pulido.

Reglas comprobadas sin fallos: botones e imágenes con nombre accesible, un solo `h1` por ruta,
foco visible en el primer elemento enfocable, sin scroll horizontal ni errores de consola.

## Pizarra (ruta `/partido/:id`)

| Sev. | Hallazgo | Tamaño | Cómo se ve |
| --- | --- | --- | --- |
| Media | Los botones de velocidad `×1`, `×10`, `×30` miden 44×42 px (< 44 px de alto) | móvil | `captura` |
| Media | `--roja` como texto (`.error` de Controles.module.css, mensaje de error del replay) da 4,31:1 sobre `--estadio` y 3,19:1 sobre `--grada-alta` | todos | contraste calculado |
| Baja | En el campo de la captura `partido-pases-movil` las flechas y los jugadores son pequeños; la leyenda ocupa tres líneas | móvil | captura |

## Informe (`/partido/:id/informe`)

| Sev. | Hallazgo | Tamaño | Cómo se ve |
| --- | --- | --- | --- |
| Media | El enlace «Volver al partido» mide 97×22 px y «StatsBomb Open Data» 152×19 px (< 44 px) | móvil | `captura` |
| Media | El título y las tablas usan los nombres en inglés («Spain – England») mientras el resto de la app usa los nombres en español («España») | todos | captura `informe-escritorio` |
| Baja | Las tablas largas (dominio por tramos) no tienen el nombre de la selección con su color/bandera como en el marcador | todos | captura |
| Baja | «Volver al partido» es un enlace pequeño subrayado; no tiene el aspecto de botón secundario de la cabecera | escritorio | captura |

## Chat (pestaña Pregunta)

| Sev. | Hallazgo | Tamaño | Cómo se ve |
| --- | --- | --- | --- |
| Alta | En móvil el cuadro «Escribe tu pregunta» y el botón «Preguntar» quedan parcialmente tapados por la barra de pestañas fija inferior (captura `partido-pregunta-movil`) | móvil | captura |
| Baja | Las cuatro propuestas de pregunta ocupan una fila cada una y empujan el cuadro de texto fuera de la vista; podrían ir en una fila con scroll horizontal o dos columnas | móvil | captura |

## Inicio (`/`)

| Sev. | Hallazgo | Tamaño | Cómo se ve |
| --- | --- | --- | --- |
| Baja | En el cuadro de eliminatorias la columna «Final» queda con mucho hueco vertical y los partidos de octavos obligan a hacer scroll largo | tableta | captura `inicio-tableta` |
| Baja | La fecha y el texto de penaltis usan `--cal-tenue` en cuerpo pequeño (cumple 4,5:1 pero es lo más cercano al límite de legibilidad) | todos | captura |

## Pestañas (barra inferior de móvil: Directo, Vestuario, Datos, Pregunta)

| Sev. | Hallazgo | Tamaño | Cómo se ve |
| --- | --- | --- | --- |
| Alta | La barra fija tapa el final del contenido de cada pestaña (ver Chat); el contenido necesita un margen inferior igual a su alto | móvil | captura |
| Media | La pestaña activa se marca solo con color y una línea fina amarilla; la inactiva `--cal-tenue` queda tenue | móvil | captura |
| Baja | El aviso «Datos de StatsBomb Open Data…» queda debajo de la barra y de las pestañas, con un hueco vacío al final de la página | móvil | captura |

## Resultado de las comprobaciones automáticas

Contraste de los pares de texto calculado con función propia (`contraste` en `captura.mjs`):
todos cumplen 4,5:1 salvo `--roja` sobre `--estadio` (4,31), `--grada` (3,78) y `--grada-alta`
(3,19). Los sellos (`#7dd3a0` y `#ff8a8e` sobre su fondo mezclado) cumplen.

Objetivos táctiles < 44 px en móvil: `×1`, `×10`, `×30` (44×42), «Volver al partido» (97×22) y
«StatsBomb Open Data» (152×19).

Hasta que se corrijan, `npm run captura` termina con código 1 solo por estos hallazgos.
