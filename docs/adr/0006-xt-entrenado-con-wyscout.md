# ADR 0006: Rejilla de xT entrenada con Wyscout 2017/18

Estado: Aceptado (2026-12-25; propuesto el 2026-12-15).

## Contexto
El xT (`pizarra/metricas/xt.py`) valora cada zona del campo con la probabilidad de acabar en gol
desde ella. Hasta ahora la rejilla se ajustaba con los eventos de cada partido de la Euro. Un
partido tiene muy pocos goles (la final, 3): la rejilla sale ruidosa, muchas zonas valen 0 y el
xT solo compara dentro del mismo partido. La memoria del Capstone promete en la fase 2 un modelo
de xT propio entrenado con una temporada de las grandes ligas.

## Decisión
- La rejilla se entrena con el dataset público de Wyscout (Pappalardo et al., 2019, CC BY 4.0):
  la temporada 2017/18 de las cinco grandes ligas, 1.826 partidos. Se descarga a mano en
  `data/wyscout/` y no se sube al repositorio, como las descargas de StatsBomb.
- Solo juego abierto: pases y tiros. Wyscout no tiene conducciones. Las coordenadas (en % del
  campo) se pasan al campo de StatsBomb (120 x 80, mismo sentido de ataque) y se cuenta igual
  que con la Euro (`pizarra/ingesta/wyscout.py`).
- La rejilla (12 x 8) se guarda en `gold.xt_rejilla` con su `origen`. La entrena la tarea
  `entrenar_xt` del DAG, antes de los partidos, una sola vez: si ya está en Gold no repite y, si
  faltan los ficheros, no hace nada.
- Las métricas de cada partido aplican esa rejilla. Sin ella, vuelven a ajustarla con el propio
  partido, como antes, para que el pipeline funcione sin Wyscout.

## Consecuencias
- El xT de jugadores y selecciones es estable y compara entre partidos de la Euro.
- Toda cifra sigue en Gold: el xT en `xt_jugador` y `xt_seleccion` y la rejilla en `xt_rejilla`.
- Diferencias de dominio: clubes frente a selecciones y temporada 2017/18 frente a 2024. Se
  acepta: el valor de una zona cambia poco entre competiciones de primer nivel.
- Sin conducciones en el entrenamiento, la rejilla da algo menos de valor a avanzar con balón
  controlado. Se aplica igual a los pases y conducciones de StatsBomb.
- Hay que volver a lanzar el DAG para recalcular el xT de los 51 partidos. Si cambia el
  entrenamiento, se borra `gold.xt_rejilla` (o se llama a `entrenar_xt_gold(forzar=True)`).
