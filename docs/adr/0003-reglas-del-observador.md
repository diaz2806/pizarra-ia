# ADR 0003: Reglas y umbrales del Observador

Estado: Aceptado (2026-12-13). Reglas y umbrales coinciden con `pizarra/agentes/observador.py`; siguen sin calibrar más allá de la final.

## Contexto
El Observador avisa durante el replay sin LLM: cada alerta sale de una regla en código y lleva
las cifras o el `evento_id` que la justifican. Los umbrales deciden cuántas tarjetas ve el
usuario. Son **criterios de partida elegidos a mano, no calibrados**: solo se han probado con
la final (3943043).

## Decisión

| Alerta | Salta con |
| --- | --- |
| `gol` | tiro con resultado `Goal` o evento `Own Goal For` |
| `penalti` | tiro de tipo `Penalty` |
| `ocasion` | tiro que no es gol con xG ≥ `XG_OCASION` |
| `expulsion` | `Red Card` o `Second Yellow`, en una falta o por conducta |
| `cambio_sistema` | `Tactical Shift` con una formación distinta de la anterior de esa selección |
| `racha_tiros` | `TIROS_RACHA` tiros seguidos de una selección en `SEGUNDOS_RACHA` |
| `cambio_dominio` | subida de field tilt de `SUBIDA_FIELD_TILT` puntos entre dos ventanas |

La tanda de penaltis no genera alertas.

| Umbral | Valor | Por qué |
| --- | --- | --- |
| `XG_OCASION` | 0,3 | Gol esperado en unas tres de cada diez veces: una ocasión que un aficionado recuerda. Con un valor más bajo habría demasiadas tarjetas. |
| `TIROS_RACHA` | 3 | Dos tiros seguidos son habituales (un remate y su rechace); tres sin respuesta del rival ya indican asedio. |
| `SEGUNDOS_RACHA` | 360 (6 min) | Deja sitio para tres ataques distintos sin juntar tiros que no tienen relación. |
| `SEGUNDOS_VENTANA` | 600 (10 min) | Una ventana más corta tiene muy pocos pases en el último tercio y el field tilt oscila; una más larga avisa tarde. Es también el tiempo mínimo entre dos avisos de dominio de una selección. |
| `SUBIDA_FIELD_TILT` | 25 puntos | Equivale a pasar de un reparto igualado (50 %) a tres de cada cuatro pases (75 %): un cambio visible, no una oscilación. |
| `PASES_MINIMOS` | 15 | Pases en el último tercio, de ambas selecciones, en la ventana actual. Con 15, un pase mueve como mucho 6,7 puntos, así que una subida de 25 no sale de una o dos jugadas. |

### Momentos clave de la evaluación
`pizarra.evaluacion` propone como `ocasion` los tiros con xG ≥ 0,2, por debajo del 0,3 del
Observador. Los momentos clave representan lo que debería detectarse y no deben ajustarse a la
regla que se evalúa: igualar los umbrales mejoraría la cobertura sin mejorar el Observador.

### Formación en Silver
`eventos_silver` conserva `tactics_formation` en `Starting XI` y `Tactical Shift`, porque el
Observador solo ve el flujo de eventos.

## Consecuencias
+ Menos ruido: en la final queda un `cambio_sistema` (England, 89') de los tres `Tactical Shift`.
- Los Silver generados antes de este cambio no traen la formación y no dan `cambio_sistema`:
  hay que volver a transformar desde Bronze.
- Un penalti fallado da dos alertas (`penalti` y `ocasion`), y uno marcado, `gol` y `penalti`.
- Un penalti señalado que no acaba en tiro no se detecta.
- En la final no hay ocasiones de xG ≥ 0,3 sin gol: las dos `ocasion` de los momentos clave
  (xG 0,25 y 0,24) quedan sin cubrir.
- `PASES_MINIMOS` no se exige a la ventana anterior: con muy pocos pases en ella, la subida es
  menos fiable.
