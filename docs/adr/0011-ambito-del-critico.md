# ADR 0011: Ámbito de las cifras en el Crítico

Estado: Propuesto (2026-12-24). Amplía el Crítico (ver [ADR 0004](0004-llm-local-con-ollama.md)) sin modificar su ADR: lo que ya comprobaba sigue igual y solo se añade una comprobación opcional.

## Contexto
El Crítico comprueba que cada cifra del texto **existe** en lo consultado, no que **sirva para lo que se pregunta**. En la prueba T32 («¿quién generó más peligro en la segunda parte?») el Analista dio el xT de todo el partido y el Crítico lo dio por verificado: la cifra estaba en `xt_selecciones`, pero esa tabla es de los 90 minutos, no de la segunda parte.

## Decisión
`verificar(texto, hechos, ..., ambito=None)` acepta `{"periodo": 1}` o `{"periodo": 2}`. Sin ámbito todo funciona como antes.

Con ámbito, una cifra solo cuenta como respaldada por:
- una consulta cuyo filtro `periodo` sea el mismo (por ejemplo `resumen_partido(periodo=2)`);
- `metricas_tramos`, en los tramos de esa parte: primera parte, los que acaban en 45 o antes (`0-15`, `15-30`, `30-45+`); segunda, los que empiezan en 45 y antes del 90 (`45-60`, `60-75`, `75-90+`). Un tramo que cruce el descanso, o de la prórroga, no respalda ninguna de las dos;
- un evento de esa parte (su `periodo`).

Las fuentes de todo el partido (`metricas_partido`, `xt_selecciones`, `xt_jugadores` y `resumen_partido` sin periodo) no respaldan cifras de una parte. Si una cifra solo está ahí, va al campo nuevo `Veredicto.cifras_fuera_de_ambito` y `ok` es `False`. Una cifra que no está en ninguna parte sigue yendo a `cifras_sin_respaldo`.

Es **conservador**: ante la duda, no respalda. Los minutos («46'», «90+3'») y los nombres de tramo («45-60») no se ven afectados.

## Lo que no cubre
- El **razonamiento**. Por ejemplo, «no reajustó… y cambió»: cada cifra puede estar respaldada y la frase seguir siendo falsa.
- Otros ámbitos (una selección, un jugador, un tramo concreto, la prórroga): solo partes del partido.
- Otras fuentes de todo el partido que no estén en la lista (como `xt_zonas`), que no se tratan como fuera de ámbito.
- Saber **cuándo** hay ámbito: quien llama a `verificar` decide a partir de la pregunta.

## Consecuencias
- Más respuestas «sin verificar» en las preguntas sobre una parte, cuando el Analista use una fuente de todo el partido. Es el efecto buscado: antes pasaban como verificadas.
- `Veredicto` gana un campo (`cifras_fuera_de_ambito`, vacío por defecto): quien lo use debe mostrarlo junto a `cifras_sin_respaldo`.
- Los tests de `tests/test_critico.py` cubren T32 con hechos sintéticos.
