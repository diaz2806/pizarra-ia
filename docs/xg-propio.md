# xG propio

Modelo de xG de TacticFox (ADR 0017). **Plantilla: aún no hay cifras reales.** Este fichero lo
sobrescribe `scripts/entrenar_xg.py` con las cifras reales; los agentes no tienen red para
descargar los datos, así que tiene que ejecutarlo Alberto:

```
python scripts/entrenar_xg.py
```

Datos: StatsBomb Open Data (hay que citar a StatsBomb).

## Entrenamiento
- Torneos: Mundial 2022 (43/106), Copa América 2024 (223/282), Copa África 2023 (1267/107) y
  Bundesliga 2023/24 (9/281). Ningún tiro de la Euro 2024.
- Variables: las de `pizarra/metricas/xg.py` (`variables_tiro`); no usa el 360.
- Regresión logística y `HistGradientBoostingClassifier`, validación cruzada por partidos
  (`GroupKFold`); se queda el de menor *log loss*, con calibración isotónica si mejora el Brier.
- Penaltis: valor fijo, la tasa de gol de los penaltis de entrenamiento.

## Evaluación sobre la Euro 2024
*Log loss*, Brier y AUC del xG propio y del de StatsBomb, gráfico de calibración
(`img/xg-calibracion.png`) y xG por partido de los dos modelos: pendientes de generar.
