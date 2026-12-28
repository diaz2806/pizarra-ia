# Pendiente para la entrega (28/01/2027)

Estado a 26/12/2026 sobre `pre-deploy`.

## Lo que sigue necesitando a Alberto

Los números son los de «Siguientes pasos» del mapa del proyecto (`Proyectos/pizarra-ia-mapa.md` del second brain). Un agente no puede hacerlo: necesita Ollama con el modelo, PostgreSQL con Gold cargada, datos reales que no están en el repo, un lector de pantalla o una decisión suya.

- [ ] **Evaluación completa con Ollama** (paso 1): T32, T34, TR06, TR07, M07, T41, T42, M22 y D28; guardarla en `eval/resultados/`, ver cuántas respuestas buenas rechazan la unidad y la lista blanca del Crítico, y comprobar `cambios_de_sistema` = 1 en la final y las cifras de `docs/video-demo.md`. Probar también una pregunta sobre la tanda de penaltis.
- [ ] **Paso 8: Wyscout con un partido real** de Pappalardo: primero `POST /api/mi-partido/comprobar`, luego `formato=wyscout`; apuntar qué descarta el adaptador y cuánto tarda; revisar un gol en propia puerta, los ids desplazados (ADR 0014) y el `xg` nulo en informe, Cara a cara, RAG y Analista.
- [ ] **Paso 9: «Mi partido» de punta a punta** con un partido abierto de StatsBomb contra PostgreSQL con `PIZARRA_DB_URL_ESCRITURA`: replay, informe, que lo demás siga viendo solo los 51 y subir un partido de la Euro antes de cargarlo con el DAG.
- [ ] **Paso 13: fase 2 y entrega:** momentos clave a mano de al menos dos partidos más y `--observador-todos`; grabar el vídeo con `docs/video-demo.md` y enlazarlo en el README.
- [ ] **Pasos 14, 15 y 16:** no están en la versión del mapa que tuvo el agente (llega al 13). Alberto debe confirmar cuáles son; hasta entonces, lo que consta aquí es lo de esta lista.
- [ ] **Lector de pantalla real** (NVDA o VoiceOver): ver «Accesibilidad» más abajo.
- [ ] Probar la app con la API real tras el CSRF (subir, comprobar y borrar un partido, y regenerar un informe), y publicar la demo y activar Pages (`publicar_demo.ps1`).

## Hecho
- Memoria principal enviada y aceptada por el tutor (15/12).
- Pipeline Bronze → Silver → Gold con Airflow; xT entrenado con Wyscout y guardado en Gold (ADR 0006), con validación Pandera.
- Observador, Analista y Crítico; chat con progreso y caché; fuentes ⓘ por tarjeta.
- RAG del torneo con pgvector (ADR 0007) y Analista proactivo en el replay.
- Evaluación de regresión de 89 preguntas (dato, táctica, maliciosa y torneo), que se puede cortar y repetir por partes.
- Hallazgos visuales medios cerrados y estilos migrados a tokens.
- «Mi partido» (lote 13): subir un partido de StatsBomb con API en local, con equipos
  desconocidos bien tratados (escudo genérico, siglas, colores) y README y guion al día (T1303).
  Sin probar con un partido real del Mundial 2022 subido a la API con Gold de verdad.

## Sin probar con datos reales
- [ ] DAG completo con la imagen de pgvector y la tarea `indexar_rag`; contar `gold.fragmento`.
- [ ] `scripts/precalentar.py --alertas` (explicaciones proactivas).
- [ ] Evaluación completa con lo del 24-25/12 (tiempo máximo real, ámbito y unidad del Crítico, `ranking_torneo`, otro partido por selección). Última referencia: dato 35/35, tácticas 4,4/5, maliciosas 25/27, torneo 5/7 (`docs/evaluacion-diciembre.md`).

## Fase 1 (10/01)
- [x] `pre-deploy` → `main` (#119, 23/12).
- [ ] Volver a pasar `pre-deploy` → `main` tras la evaluación completa (más de 200 commits desde #119).

## Fase 2 (21/01)
- [ ] Momentos clave a mano de al menos dos partidos más (hoy solo la final) y medir el Observador con ellos.
- [ ] Decidir el despliegue: respuestas precalculadas sin modelo en vivo (recomendado), con la API de Claude para preguntas libres, o sin despliegue.
- [x] Hallazgos visuales de prioridad baja de `docs/revision-visual.md` (lote 18).
- [x] Accesibilidad con axe, humo de la demo en el CI y el xT de otro partido (lote 19).
- [x] Compartir como imagen, mapa de calor, transiciones y dato del torneo (lote 20).
- [x] Resumen del Observador en todos los partidos, comprobación previa de «Mi partido» y `docs/api.md` (lote 21).

## Hecho del 24 al 25/12
- Lotes 15 a 26: tiempo máximo real del Analista, aviso de base de datos desactualizada, CI, ámbito del Crítico (ADR 0011), arquitectura y memoria al día, accesibilidad, rendimiento, contrato de la API, cobertura (métricas al 100 %), auditoría de dependencias, penaltis en el marcador, demo estática sin enlaces rotos.
- Dos revisiones a fondo (#232, #235) y unidad de las cifras en el Crítico (ADR 0012).

## Accesibilidad (T261225-ln86)
- [ ] Prueba con un lector de pantalla real (NVDA o VoiceOver) en Partido (replay y alertas), Compartir, el informe y el modo televisión: orden de lectura, anuncios de las alertas y de los controles. axe no lo puede comprobar y el agente tampoco; lo que mide axe está en `docs/accesibilidad.md`.

## Decisiones del 25/12
- `cambios_de_sistema` cuenta solo los `Tactical Shift` que cambian el dibujo, como la alerta `cambio_sistema` (ADR 0003): 1 en la final. `cambios_tacticos` los cuenta todos. D28 espera 1.
- Tiempo de espera del LLM: 300 s por llamada, dentro del tope de 600 s por respuesta (ADR 0013, que sustituye ese punto del ADR 0004).
- React Router 7: después de la entrega. Los avisos y su impacto real están en `docs/seguridad.md`; cambiar una dependencia mayor a un mes de entregar no compensa.
- ADR 0002, 0006, 0007, 0010, 0011 y 0012 aceptados: están fusionados, probados y en uso.

## Fase 3 y extras (del 2/01 al 19/01)
Plan del 26/12: aprovechar el mes que queda sin tocar la última semana. El 19/01 se congela: lo que no esté fino se presenta como prototipo.
- [ ] Alberto: clave de API-Football en `.env` y una respuesta real grabada con `scripts/grabar_api_football.py` (en `tests/fixtures/api_football/`) antes del lote 28.
- [ ] Lote 28: modo directo, de API-Football a Gold ([ADR 0015](adr/0015-modo-directo-con-api-football.md)).
- [ ] Lote 29: Observador en directo, página «En directo», avisos por Telegram y evaluación del retraso (después del 28).
- [ ] Probar el directo en un partido real de liga y grabarlo para el vídeo.
- [ ] Lote 30: Copa América 2024 y evaluación fuera de muestra ([ADR 0016](adr/0016-varios-torneos.md)). Alberto revisa los momentos clave de tres partidos.
- [ ] Lote 31: xG propio ([ADR 0017](adr/0017-xg-propio.md)). Alberto ejecuta el entrenamiento (necesita red).
- [ ] Lote 32: vista 360 y métricas de presión ([ADR 0018](adr/0018-datos-360-de-statsbomb.md)).

## Después de la prueba completa
- [ ] Lote 33: carga incremental. El DAG solo procesa lo nuevo o lo que cambió de versión, y hay un DAG solo de métricas ([backlog](backlog/2027-01-lote-33.md)). Motivo: la recarga completa del 28/12 tardó más de una hora.

## Entrega (28/01)
- [x] Capturas en el README (22/12, T1103).
- [ ] Vídeo de demostración y enlace en el README (el bloque opcional de «Mi partido» está en `docs/video-demo.md`).
- [x] Lote 14: adaptador de Wyscout para «Mi partido» (ver `docs/formato-mi-partido.md`).
- [ ] Repasar el README con el estado final y las cifras de la evaluación.
