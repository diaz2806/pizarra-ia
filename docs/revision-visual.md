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
| Resuelto (T603) | En el campo las flechas y los jugadores eran pequeños; la leyenda ocupaba tres líneas. En móvil las flechas pasan de 0,45 a 0,95 (las destacadas de 0,7 a 1,3) en unidades del viewBox, el origen de 0,9 a 1,6, los jugadores de la red de r 3,6 a 4,8 con dorsal de 5,6, y la leyenda usa huecos y letra menores: ahora son dos líneas | móvil | `partido-pases-movil`, `partido-red-movil` |

## Informe (`/partido/:id/informe`)

| Estado | Hallazgo | Tamaño | Cómo se ve |
| --- | --- | --- | --- |
| Resuelto | Los enlaces «Volver al partido» y «StatsBomb Open Data» ya no se marcan como objetivo táctil < 44 px | móvil | `captura` |
| Resuelto (media) | El título y las tablas usaban los nombres en inglés («Spain – England») mientras el resto de la app usa los nombres en español («España»). `Informe.tsx` traduce los nombres de selección del markdown con `SELECCIONES` antes de pintarlo | todos | captura `informe-escritorio` |
| Resuelto (T603) | Las celdas con el nombre de una selección en las tablas del informe llevan su bandera (`Bandera`) y una barra con el color de la selección (datos de `SELECCIONES`) | todos | `informe-escritorio` |
| Resuelto (T603) | «Volver al partido» es ahora un botón secundario (fondo `--estadio`, borde `--linea`, sin subrayado, 44 px de alto como mínimo), con el estilo de los enlaces de la cabecera de selección | escritorio y móvil | `informe-escritorio`, `informe-movil` |

## Chat (pestaña Pregunta)

| Estado | Hallazgo | Tamaño | Cómo se ve |
| --- | --- | --- | --- |
| Resuelto, por revisar en un móvil real | El cuadro «Escribe tu pregunta» y el botón «Preguntar» quedaban tapados por la barra fija inferior. Con la barra, el contenido tiene ya margen inferior (el aviso de StatsBomb queda debajo de la barra); la captura de viewport lo corta solo por el encuadre | móvil | `partido-pregunta-movil` |
| Resuelto (T603) | Las cuatro propuestas de pregunta ocupaban una fila cada una. En móvil son un carrusel horizontal de una sola fila y el cuadro de texto queda a la vista | móvil | `partido-pregunta-movil` |

## Inicio (`/`)

| Estado | Hallazgo | Tamaño | Cómo se ve |
| --- | --- | --- | --- |
| Resuelto (T603) | Los octavos eran muy altos. En tableta (769–1199 px) los cruces son más bajos (menos relleno y letra de 17 px) y la Final queda centrada en vertical en su columna | tableta | `inicio-tableta-completa` |
| No se arregla | El hueco de la columna «Final» no desaparece del todo: es propio de un cuadro de eliminatorias, donde cada ronda tiene la mitad de cruces que la anterior. Rellenarlo exigiría otro diseño (cuadro en dos mitades), que no cabe en un cambio pequeño | tableta | `inicio-tableta-completa` |
| Resuelto (T603) | `--cal-tenue` (`#9fb0bf`): se ha calculado su contraste real y no estaba cerca del límite. Sobre `--estadio` 7,58:1, sobre `--grada` 6,65:1 y sobre `--grada-alta` 5,62:1 (el peor caso). No se cambia el token. `captura` ya comprueba estos tres pares (mínimo 4,5:1) | todos | contraste calculado (`comprobarContrastes` de `captura.mjs`) |

## Pestañas (barra inferior de móvil: Directo, Vestuario, Datos, Pregunta)

| Estado | Hallazgo | Tamaño | Cómo se ve |
| --- | --- | --- | --- |
| Resuelto, por revisar en un móvil real | La barra fija tapaba el final del contenido de cada pestaña (ver Chat) | móvil | captura |
| Resuelto (media) | La pestaña activa se marcaba solo con color y una línea fina amarilla; la inactiva `--cal-tenue` quedaba tenue. Ahora la activa lleva además negrita, subrayado, fondo y barra de 5 px, y la inactiva usa `--cal` | móvil | captura |

## Pantallas del lote 5 (revisadas en T603)

Revisadas las capturas de mapa de tiros, página de jugador y pregunta del torneo en Inicio frente a
`pizarra-ui`.

| Estado | Hallazgo | Tamaño | Cómo se ve |
| --- | --- | --- | --- |
| Cerrado (T1802) | Mapa de tiros: los círculos eran pequeños y se amontonaban junto a la portería. En ≤ 480 px se dibuja solo la mitad que ataca cada selección (una encima de otra), con radio mínimo mayor y borde más marcado en los tiros sin gol | móvil | `partido-mapa-tiros-movil` |
| Cerrado (T1801) | Página de jugador: «Volver al partido» era un enlace subrayado, distinto del botón secundario del informe. Ahora todas las páginas usan el componente `Volver` | todos | `jugador-movil`, `jugador-escritorio` |
| Resuelto (T1203) | Pregunta del torneo en Inicio: el texto vacío decía «datos de el torneo». Ahora dice «del torneo» (y «del partido» en la pantalla de partido); `Pregunta.tsx` | todos | `inicio-escritorio-completa` |

| Resuelto (22/12) | Pregunta del torneo en Inicio: el texto vacío dice «datos de el torneo» (debería ser «del torneo»; se construye con `ambito` en `Pregunta.tsx`) | todos | `inicio-tableta-completa` |

Los demás puntos (tarjetas con su chip de fuente, filtros del mapa con objetivo de 44 px, colores
de selección, propuestas del torneo) cumplen la skill.

## Pasada visual del lote 12 (T1203, 22/12/2026)

Revisadas las capturas de `npm run captura` en las tres medidas (escritorio 1440 × 900, la tele a
1920 × 1080 y móvil), por el orden de `docs/video-demo.md`. Las capturas están en `app/capturas/`
(no se versionan; se regeneran con `npm run captura`). `captura.mjs` termina sin fallos
(controles, márgenes y alto del campo de la tele incluidos).

| Estado | Pantalla (orden del vídeo) | Hallazgo | Tamaño | Prioridad | Captura |
| --- | --- | --- | --- | --- | --- |
| Resuelto | Cómo funciona (0:15) | «Pregunta del chat» era una etiqueta en mayúsculas espaciadas, que la skill prohíbe. Ahora va en minúsculas y a 14 px | todos | alta | `como-funciona-escritorio-completa` |
| Resuelto | Inicio, panel Pregunta (0:40) | «datos de el torneo» (ver arriba) | todos | alta | `inicio-escritorio-completa` |
| Resuelto | Modo televisión (1:15) | En horizontal móvil el rótulo de la alerta tapaba un tercio del campo. Ahora quita la frase del Analista, deja título y sello, y mide como mucho el 60 % del ancho | móvil 844 × 390 | alta | `partido-tele-movil` |
| Resuelto | Partido, Pregunta (2:20) | «datos de el partido» (misma causa) | todos | alta | `partido-pregunta-movil` |
| Abierto | Modo televisión (1:15) | En móvil el rótulo aún cubre la parte baja del campo (título en dos líneas); solo se evita acortando el título, que viene de los datos | móvil | baja | `partido-tele-movil` |
| Cerrado (T1804) | Partido, escritorio (2:05) | Los controles del replay quedaban centrados y más estrechos que la rejilla; ahora están en la rejilla, sobre el campo, con su mismo ancho (7 columnas) y la barra de progreso se estira | escritorio | baja | `partido-escritorio-completa` |
| Cerrado (T1801) | Jugador y Comparar (2:50) | «Volver al partido» era un enlace subrayado; Torneo, Selección, Rival y Mi partido usaban el mismo patrón. El componente `Volver` (botón secundario, icono `ArrowLeft`, 44 px) sustituye a todos a la vez, y el Informe lo usa también | todos | baja | `jugador-escritorio-completa`, `comparar-escritorio-completa` |
| Cerrado (T1803) | Comparar (2:50) | En móvil y tableta el chip «Faltas cometidas» quedaba solo en una segunda fila; ahora la fila de chips (≤ 1024 px) se desplaza en horizontal con la sombra de desplazamiento de Torneo | móvil, tableta | baja | `comparar-movil-completa` |
| Abierto | La Euro en datos (1:00) | Los goleadores usan el nombre completo («Nicholas Williams Arthuer»); T1202 no los incluyó entre los sitios con nombre corto | todos | media | `torneo-escritorio-completa` |
| Cerrado (T1802) | Partido, mapa de tiros | Los círculos se amontonaban junto a la portería de Inglaterra (ver arriba); resuelto con medio campo por selección en móvil | móvil | baja | `partido-mapa-tiros-movil` |

Sin hallazgos en: Inicio (cuadro y grupos), informe, tele a 1920 × 1080 y a 1440 × 900 (controles
en su franja, «ESP ataca» a la vista), Amenaza y Cara a cara.

## Pasada antes del vídeo (T1203, 22/12)

Hecha por Claude con todas las capturas (188) de `pre-deploy` tras el lote 12, en el orden de
`docs/video-demo.md`.

| Estado | Hallazgo | Tamaño | Cómo se ve |
| --- | --- | --- | --- |
| Resuelto | La cabecera ocupaba dos filas en el móvil en Partido, Informe, Jugador y Comparar («Euro 2024» + dos botones con texto). Ahora cabe en una: sin «Euro 2024» y con los botones solo de icono (el texto sigue para el lector de pantalla) | móvil | `partido-movil`, `informe-movil` |
| Resuelto | «La Euro en datos»: en el móvil la tabla corta la columna «xG/partido» y no se nota que se puede desplazar. Sombra en el borde derecho que desaparece al llegar al final | móvil | `torneo-movil` |
| Resuelto | «datos de el torneo» en el texto vacío de la pregunta del torneo | todos | `inicio-tableta-completa` |
| Visto, sin cambio | Modo televisión: campo a toda la altura y controles en su franja (T1201), también a 1920 × 1080 | escritorio | `partido-tele-escritorio-fhd` |
| Visto, sin cambio | Goleadores en una línea en el móvil (T1202) | móvil | `inicio-movil` |
| Cerrado (25/12) | Las capturas `partido-momentum` y `partido-pregunta` salían con la capa «Amenaza»; en la pasada del 25/12 salen con «Jugadas» (el guion ya no deja elegida la otra capa) | escritorio | `partido-momentum-escritorio` |
| Cerrado (T1803) | El radar de la selección era pequeño en escritorio frente a sus tarjetas de cifras; ahora va encima de ellas, a todo el ancho (hasta 560 px) | escritorio | `seleccion-escritorio` |

## Pasada del lote 26 (T261225-ah4j, 25/12/2026)

Hecha con `npm run captura` (termina con código 0, sin fallos automáticos; balón a ×30 a 60 fps en
1440 y 1024 px, y a ratos 40 fps en 390 px según la carga de la máquina; informe impreso: 2 hojas A4) sobre `pre-deploy` en #247. Las capturas no se
versionan.

| Punto | Resultado | Notas |
| --- | --- | --- |
| Marcador con tanda, móvil | ok | «1 – 1 (4–5 pen.)» y «Resultado final» caben en 390 px (`partido-tanda-movil`) |
| Marcador con tanda, escritorio y modo televisión | ok | `partido-tanda-escritorio`, `partido-tele-*`; sin hallazgos nuevos |
| «Comparar con…» | ok | botón secundario con icono, 44 px, junto a «Volver al partido» (`jugador-mapa-calor-movil`) |
| Subtítulos de tarjeta en móvil | ok | bajo el título, sin recortes (`jugador-movil`, `comparar-movil`) |
| «Un ejemplo de verdad» a 390 px | ok | los cuatro pasos se leen y no desbordan (`como-funciona-movil-completa`) |
| «Un ejemplo de verdad» con `prefers-reduced-motion` | ok | `ComoFunciona.module.css` deja `.paso`, nodos, agentes, caja y flecha quietos y visibles |
| `compartir-respuesta-*.png` | fallo, corregido | La tarjeta ponía «Spain 2-1 England» (nombres en inglés) y el texto de la respuesta no tenía límite. Ahora usa `nombreSeleccion` y `recortarParaTarjeta` (420 caracteres, corta en palabra entera y añade «…»); `compartir-test.mjs` lo prueba |
| PDF de la final | ok | `informe-pdf.mjs`: 2 hojas A4 |
| Mapa de calor con pocas acciones | ok | con una acción, la celda más caliente es la suya (`densidad.test.mjs`); `jugador-mapa-calor-movil` se lee |
| Tiros sin xG | pendiente | La captura `mi-partido-wyscout-sin-xg-movil-completa` solo enseña la pantalla de Partido (sin tiros a la vista); el mapa de tiros con tiros sin xG no se ha mirado en esta pasada |
| Carrusel de Inicio | ok | pausa visible y puntos de posición (`inicio-movil`) |
| Selección y Preparar rival con teclado | pendiente | Solo se ha visto el diseño (`preparar-movil`: selectores nativos, la tabla cabe en 390 px). No se ha recorrido con Tab/flechas ni con un lector de pantalla |
| `ExplicacionReplay.alerta` trae `periodo` | fallo, corregido | La API mandaba solo minuto, segundo, tipo y selección, así que la app volvía a la clave vieja y dos alertas del mismo minuto en partes distintas compartían explicación. `alerta_pedida` (`proactivo.py`) añade `periodo` y `test_api.py` lo comprueba. El exportador de la demo usa el replay de la API, así que la hereda |
| Momentum | ok | fila al día: la captura sale con «Jugadas» y la alerta del 8' marcada en el gráfico (`partido-momentum-escritorio`) |

Pendientes de esta pasada:

| Estado | Hallazgo | Tamaño | Captura |
| --- | --- | --- | --- |
| Abierto (baja) | En Momentum, el rótulo de la alerta («8' · España lleva 5 minutos amenazando…») se superpone con la cifra del tramo (95 %) | escritorio | `partido-momentum-escritorio` |
| Abierto (baja) | Las demos con datos de ejemplo traen «Respuesta del modelo falso» en las tarjetas de compartir y en el Vestuario: es del mock, no de la app | todos | `compartir-respuesta-390` |

## Resultado de las comprobaciones automáticas

`npm run captura` termina con código 0: todos los pares de texto cumplen 4,5:1 (con `--roja-texto`
en lugar de `--roja`), sin objetivos táctiles < 44 px en móvil, sin scroll horizontal ni errores de
consola. Además captura el estado de carga (`informe-carga-escritorio.png`) y el de error
(`informe-error-escritorio.png`) del informe, y comprueba que «Reintentar» vuelve a pedir los datos.
