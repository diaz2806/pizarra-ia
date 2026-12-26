# ADR 0016: varios torneos (Copa América 2024) y prueba fuera de muestra

Estado: Aceptado (2026-12-26). Amplía el [ADR 0001](0001-datos-statsbomb-euro-2024.md) y el [ADR 0002](0002-modelo-gold.md) sin editarlos.

## Contexto
Todo TacticFox está construido y evaluado sobre la Euro 2024: los umbrales del Observador, las preguntas de regresión y los momentos clave. Eso deja una duda que un tribunal va a plantear: ¿funciona en otro torneo o está ajustado a este? StatsBomb Open Data tiene la **Copa América 2024** (`competition_id = 223`, `season_id = 282`), con el mismo formato y jugada a la vez que la Euro: otro continente, otros estilos y los mismos tipos de evento.

## Decisión

### Datos
- `gold.partido.origen` identifica el torneo de un partido de StatsBomb: `euro2024` (ya existe) y `copa_america2024` (`ORIGEN_COPA_AMERICA` en `gold/modelo.py`). Los partidos subidos (`subido`) y los del directo (`directo`, ADR 0015) siguen con el suyo.
- Una lista de torneos en código (`pizarra/torneos.py`): origen, `competition_id`, `season_id`, nombre («Euro 2024», «Copa América 2024»), número de partidos esperado (51 y 32) y nombres de las fases.
- Bronze, Silver y el DAG reciben el torneo como parámetro en vez de usar `COMPETICION = 55` y `TEMPORADA = 282` fijos. El DAG carga los dos torneos; `comprobar_calidad` mira el número esperado de cada uno.
- Las consultas «de torneo» (goleadores, ranking, rasgos de estilo, dorsales) reciben el origen y por defecto siguen siendo la Euro, para no cambiar ninguna respuesta actual.
- El xT y los umbrales **no se reajustan** con la Copa América: es justo lo que se quiere probar.

### Evaluación fuera de muestra
- Momentos clave de 3 partidos de la Copa América (final incluida), con borrador automático (`evaluar.py --borrador`) revisado a mano por Alberto, como en la Euro.
- `evaluar.py --observador-todos` cubre los dos torneos y da precisión y cobertura **por torneo**, una al lado de la otra.
- 8–10 preguntas de regresión nuevas sobre la Copa América, con su consulta a Gold.
- El resultado va a `docs/evaluacion-copa-america.md`, y la memoria lo cuenta como prueba de generalización. Si sale peor que en la Euro, se dice y se explica.

### App
- Un selector de torneo en Inicio y en Torneo («Euro 2024 | Copa América 2024»), que se guarda en la URL (`?torneo=`).
- Los textos que hoy dicen «Euro 2024» salen del torneo elegido.
- Las banderas y los nombres en español de las 16 selecciones de la Copa América se añaden a `estilos/selecciones.ts`.
- La demo estática publica los dos torneos.

## Consecuencias
+ Se puede decir con datos si el sistema generaliza a otro torneo, y cuánto.
+ El pipeline deja de estar atado a una competición: añadir el Mundial 2022 es una línea en `pizarra/torneos.py`.
- Más textos de la app dependen del torneo, y hay que tocar varias páginas con cuidado.
- El RAG sobre informes sigue siendo solo de la Euro, salvo que se escriban fichas de la Copa América.
