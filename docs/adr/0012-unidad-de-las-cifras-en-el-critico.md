# ADR 0012: Unidad de las cifras en el Crítico

Estado: Propuesto (2026-12-25). Amplía el Crítico ([ADR 0004](0004-llm-local-con-ollama.md) y [ADR 0011](0011-ambito-del-critico.md)) sin cambiar lo que ya comprobaba.

## Contexto
En la repetición del torneo del 23/12 (TR06, `docs/evaluacion-diciembre.md`), a «¿cuántos goles marcó España en toda la Euro?» el Analista respondió «0». El Crítico lo dio por verificado porque había un 0 en lo consultado (`gold.partido` de la fase de grupos), sin mirar de qué era. El Crítico comprobaba que la cifra **existe**, no que sea **de la magnitud que dice el texto**.

## Decisión
Si a la cifra le sigue una magnitud escrita (goles, goles esperados, tiros, pases, córners, tarjetas, faltas, fueras de juego, sustituciones o cambios, partidos, acciones), solo la respalda un dato cuya clave sea de esa magnitud (`goles`, `goles_local`, `xg`, `tiros_a_puerta`…). Lista en `UNIDADES` de `pizarra/agentes/critico.py`.

Siguen valiendo para cualquier unidad:
- las filas de una tabla completa («3 cambios de sistema» con 3 filas);
- los datos sin clave;
- las `cifras` de una ficha del RAG.

Una cifra sin unidad detrás se comprueba como antes.

## Consecuencias
- «0 goles» ya no se respalda con un 0 de tarjetas rojas.
- La respuesta real de TR06 fue solo «0», sin unidad: esa sigue pasando. Lo que arregla TR06 es la herramienta `ranking_torneo` (#185), que da el total ya sumado; esta regla cubre las respuestas que sí escriben la magnitud.
- Es una regla por palabras: «marcó 15» sin la palabra «goles» no se comprueba por unidad, y una magnitud que no esté en la lista tampoco. No es comprensión del texto, solo un filtro más.
- Tests en `tests/test_critico.py` (apartado «Unidad»).
