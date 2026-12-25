# Guion del vídeo de demostración

Duración: 4:45 (límite 5:00). Se graba la pantalla con la voz encima. El recorrido son seis
escenas, en este orden: el problema, el replay con alertas, una pregunta verificada que se
comparte como imagen, la página de jugador con el mapa de calor, «Mi partido» con la
comprobación del fichero y, para cerrar, la evaluación y los límites. Cada escena dice qué
pantalla, qué hacer, qué decir y con qué captura de `docs/img/` se corresponde (la captura es
la referencia de cómo debe verse la pantalla).

## Antes de grabar

- **Partido:** la final, España 2-1 Inglaterra (`3943043`, ruta `/partido/3943043`). Es el
  partido de `eval/momentos_clave/3943043.json` y de `tests/test_observador.py`.
- **Alertas del replay de la final** (de `tests/test_observador.py`, con el minuto como lo
  canta la app, que suma 1 al minuto de los datos): `gol` de España en el 47', `racha_tiros`
  de España en el 55'-56', `gol` de Inglaterra en el 73', `gol` de España en el 86',
  `racha_tiros` de Inglaterra en el 90' y `cambio_sistema` de Inglaterra en el 90'.
  Entremedias salen también varias `cambio_dominio` y otra `racha_tiros` en el 70'. Para el
  vídeo basta con enseñar hasta el gol de Inglaterra.
- **`amenaza_sostenida`:** con la API real la final da 2 alertas, las dos de España y al final
  del partido. Con los datos de ejemplo (la app sin `VITE_API_URL`) salen más y la primera,
  en los primeros minutos. Haz un replay de ensayo y apunta el minuto de la que vayas a enseñar.
- **Explicación proactiva y respuestas:** con un modelo local cada pregunta tarda de 30 s a
  varios minutos (`docs/evaluacion-diciembre.md`). Ejecuta antes `precalentar.py --alertas`
  (ver README) o graba con los datos de ejemplo, y corta la espera en el montaje.
- **Pregunta verificada (escena 3):** una pregunta de datos de la final, por ejemplo cuántos
  tiros hizo España. Anota antes la cifra que sale y comprueba que lleva el sello «verificada».
- **Ficheros de «Mi partido» (escena 5):** `events/<id>.json` y `lineups/<id>.json` de un
  partido del Mundial 2022 de StatsBomb Open Data, preparados con antelación (también vale
  Wyscout: eventos, partido y jugadores). Exige la API en local con `PIZARRA_DB_URL_ESCRITURA`
  (la demo estática no procesa subidas). Formato: `docs/formato-mi-partido.md`.
- **Servicios:** `docker compose up -d`, la API (`uvicorn pizarra.api.app:app`), Ollama con el
  modelo cargado y la app. Navegador a pantalla completa, en escritorio.

## Guion

| Escena | Tiempo | Pantalla | Qué se hace | Qué se dice | Captura |
| --- | --- | --- | --- | --- | --- |
| 1. El problema | 0:00-0:35 (35 s) | Inicio (`/`) | Pantalla quieta con la marca TacticFox y la final destacada; al final, se baja al dato del torneo. | «Un partido tiene unos 3.300 eventos. Las estadísticas no explican el porqué y un chatbot genérico se inventa las cifras. TacticFox calcula las cifras en código y deja a los agentes solo la interpretación, con un Crítico que comprueba cada número.» | `docs/img/inicio.webp` |
| 2. Replay con alertas | 0:35-1:35 (60 s) | Final (`/partido/3943043`) en modo televisión (tecla F) | Reproducir a ×10. Se deja correr hasta el gol de España del 47': el campo dibuja la jugada y el marcador gira. Sigue hasta otra alerta con su explicación en el rótulo. Esc para salir. | «Al reproducir, el Observador avisa solo: goles, rachas de tiros, cambios de dominio. El Analista lo explica sin que se lo pida y el Crítico lo verifica.» | `docs/img/modo-television.webp` y `docs/img/partido-gol.webp` |
| 3. Pregunta verificada y compartir | 1:35-2:25 (50 s) | Partido, pestaña «Pregunta» | Se escribe la pregunta de datos, se espera la respuesta (corte en el montaje), se abre el ⓘ de una cifra y se pulsa compartir para generar la imagen. | «Pregunto algo de datos. Cada cifra lleva su fuente en Gold y el sello dice que el Crítico la ha comprobado. Y la respuesta se comparte como imagen, con su sello.» | `docs/img/compartir-respuesta.webp` |
| 4. Jugador y mapa de calor | 2:25-3:10 (45 s) | Página de jugador (desde «Quién generó más peligro» → Oyarzabal) | Se enseña el mapa de calor y las cifras del jugador; se pulsa «Comparar con…» y se elige a Kane. | «Cada jugador tiene su página, con el mapa de calor de dónde actuó, y se puede comparar con cualquier otro del partido. Todo sale de Gold.» | `docs/img/jugador-mapa-calor.webp` y `docs/img/comparar-jugadores.webp` |
| 5. Mi partido | 3:10-4:00 (50 s) | «Mi partido» (`/mi-partido`) | Se suben los ficheros preparados y se enseña la comprobación del fichero (qué se ha leído y qué falta). Al acabar, «Abrir mi partido»: franja «Partido subido por ti», marcador y campo. | «Y no solo la Euro: subo un partido del Mundial 2022 con sus eventos de StatsBomb. Antes de analizarlo, TacticFox comprueba el fichero y dice qué falta. Las cifras siguen saliendo de Gold.» | `docs/img/mi-partido-comprobacion.webp` |
| 6. Evaluación y límites | 4:00-4:45 (45 s) | `docs/evaluacion-diciembre.md` (o README, apartado de evaluación) | Se enseña la tabla de resultados y se señala la sección «Límites que deja ver». | «Para medir si funciona: datos, 35 de 35 verificadas; preguntas maliciosas, 25 de 27, y ninguna cifra inventada llegó como verificada; torneo, 5 de 7. Los límites: el Crítico comprueba que la cifra exista, no que se use en su contexto, y con un modelo local cada pregunta tarda. Gracias.» | `docs/img/como-funciona.webp` |

Suma de duraciones: 35 + 60 + 50 + 45 + 50 + 45 = 285 s = 4:45.

## Notas para la grabación

- Las cifras de la escena 6 son las de `docs/evaluacion-diciembre.md`; si se repite la
  evaluación, se cambian aquí.
- No se promete tiempo de respuesta: si el LLM local tarda, se corta y se pega en el montaje.
- No se dice «siempre» ni «nunca» de un LLM. Lo que se afirma es lo que hace el código: las
  cifras salen de Gold y el Crítico no usa LLM.
- Borra el partido subido después de grabar («Borrar» en la lista de «Mi partido»).
- Los nombres de selección en pantalla salen en inglés de los datos (`Spain`, `England`);
  en la locución se dicen en español.
