# ADR 0008: Alerta `amenaza_sostenida` por xT

Estado: Propuesto (2026-12-21). Amplía el [ADR 0003](0003-reglas-del-observador.md) sin modificarlo: no cambia ninguna regla ni umbral que ya existía. Lo acepta Alberto al fusionar.

## Contexto
Las reglas del 0003 miran tiros (`racha_tiros`, `ocasion`) y reparto de pases en el último tercio (`cambio_dominio`). Ninguna avisa de una selección que lleva varios minutos moviendo el balón a zonas peligrosas sin llegar a tirar. El xT (ADR 0006, `pizarra/metricas/xt.py`) mide justo eso, por acción, y se calcula en código, así que la alerta lleva cifras rastreables.

## Decisión
Nueva alerta `amenaza_sostenida`: salta cuando la suma de xT de una selección en los últimos `SEGUNDOS_AMENAZA` supera `XT_AMENAZA`.

- Cuentan los pases completados y las conducciones. El xT de cada una es `xT(destino) − xT(origen)`, con `_con_xt` y la rejilla de `gold.xt_rejilla`; solo suman los valores positivos.
- Se evalúa en cada evento, como `cambio_dominio`. Como mucho un aviso por selección cada `SEGUNDOS_AMENAZA`.
- Datos: `xt` (suma de la ventana), `desde_minuto` y `hasta_minuto` (primera y última acción contadas) y `acciones` (las que suman xT > 0).
- Las ventanas se miden en tiempo de juego, igual que el resto del Observador.

| Umbral | Valor | Por qué |
| --- | --- | --- |
| `SEGUNDOS_AMENAZA` | 300 (5 min) | Más corta que la de dominio (10 min): el xT ya pondera la calidad de cada acción y no necesita tantas acciones para ser estable. Una ventana más larga avisa tarde. También es el tiempo mínimo entre dos avisos de una selección. |
| `XT_AMENAZA` | 0,30 | Criterio de partida, como los del 0003. Con la final da 5 avisos (el objetivo era entre 1 y 6), así que no se ha movido del valor inicial. |

### Calibración con la final (3943043)
Con la rejilla entrenada con la propia final salta 5 veces: España 7' (0,36), England 28' (0,30), España 42' (0,34), España 49' (0,30) y España 85' (0,45). Dos de ellos están a menos de 0,01 del umbral, así que el recuento es sensible a él. El test `test_amenaza_sostenida_en_la_final` fija la cifra.

## Consecuencias
+ Avisa de presión territorial sin tiros, algo que las reglas anteriores no ven.
+ La alerta se explica con el Analista sin cambios: `explicar` pasa `alerta.datos` como hecho y el Crítico acepta sus cifras.
- **El umbral hay que revisarlo con Gold real.** La rejilla de los tests sale de la propia final (3 goles), no de Wyscout (ADR 0006); sus valores son más ruidosos y no comparables. Con la rejilla de Gold la suma por ventana será otra.
- **En directo hace falta `gold.xt_rejilla`.** Una rejilla no se puede entrenar con un flujo parcial. Si la API no la encuentra (Gold sin cargar o sin conexión), la regla no avisa y el resto sigue igual. Sin rejilla ni xT precalculado, `Observador()` tampoco avisa.
- Un ataque largo puede disparar a la vez `amenaza_sostenida`, `racha_tiros` y `cambio_dominio`: son señales distintas del mismo momento.
- No se han tocado los momentos clave de `eval/`: no hay momentos de este tipo.
