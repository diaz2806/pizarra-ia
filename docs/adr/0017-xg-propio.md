# ADR 0017: modelo de xG propio

Estado: Aceptado (2026-12-26).

## Contexto
El xG de TacticFox es el de StatsBomb (`shot_statsbomb_xg`). Los partidos que no vienen de StatsBomb no lo tienen: los de Wyscout salen «sin xG» (ADR 0014) y los del modo directo no tienen ni coordenadas (ADR 0015). La memoria lo tenía como trabajo futuro. Un modelo propio cubre ese hueco y, como el xT (ADR 0006), es un modelo entrenado, evaluado y explicado en el proyecto.

## Decisión

### Datos y variables
- Entrenamiento con los tiros de StatsBomb Open Data **que no son de la Euro 2024**: el Mundial 2022, la Copa América 2024 y la Bundesliga 2023/24 (Bronze, como el resto). La Euro 2024 queda **entera para evaluar**, así que nunca se evalúa con tiros vistos al entrenar.
- Variables: distancia y ángulo a portería, parte del cuerpo, tipo de jugada (juego, falta directa, córner…), si es de primeras, si viene de un pase en profundidad o un centro, y si es penalti. Todas salen del evento; **no se usa el 360**, para que el modelo sirva también con Wyscout.
- Los penaltis tienen un valor fijo: la tasa de gol de los penaltis del conjunto de entrenamiento.

### Modelo
- Regresión logística como base y `HistGradientBoostingClassifier` de scikit-learn. Se queda el que mejor *log loss* tenga en validación cruzada sobre el entrenamiento, y se calibra si hace falta.
- El modelo se guarda en `modelos/xg.joblib`, con un JSON de metadatos (fecha, datos, variables, métricas). Se regenera con `scripts/entrenar_xg.py`.

### Evaluación (sobre la Euro 2024)
*Log loss*, Brier y AUC del modelo propio frente al xG de StatsBomb, gráfico de calibración y suma de xG por partido comparada con la de StatsBomb. Todo en `docs/xg-propio.md`, generado por el script.

### Uso
- Columna nueva `gold.evento.xg_propio`, calculada para todos los tiros con coordenadas (Euro, subidos de StatsBomb y de Wyscout).
- La app y el Analista siguen usando el xG de StatsBomb cuando existe. Si un tiro no lo tiene y sí tiene `xg_propio`, se usa este, **y se dice** («xG propio»).
- Sin coordenadas (modo directo) no hay xG de ningún tipo.

## Consecuencias
+ Los partidos de Wyscout tienen xG y su mapa de tiros deja de salir en gris.
+ Un segundo modelo propio con evaluación seria fuera de muestra, útil para la memoria.
- El xG propio será peor que el de StatsBomb (que usa la posición de los defensas). La comparación lo enseña y no se esconde.
- Dependencia nueva: `scikit-learn` y `joblib`, si no están ya.
