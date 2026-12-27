"""Variables de un tiro para el modelo de xG propio (ADR 0017).

Todas salen de las columnas de Silver del propio evento y del pase anterior; no se
usa el 360, para que sirvan también con los eventos del adaptador de Wyscout (las
columnas que Wyscout no tiene cuentan como `False` o `Other`).
"""

import os
from pathlib import Path

import numpy as np
import pandas as pd

LARGO = 120.0
POSTE_BAJO = 36.0
POSTE_ALTO = 44.0
CENTRO_PORTERIA = 40.0

VARIABLES = [
    "distancia",
    "angulo",
    "cuerpo",
    "jugada",
    "de_primeras",
    "pase_profundidad",
    "centro",
    "penalti",
]


def _columna(eventos, nombre, defecto):
    if nombre in eventos.columns:
        return eventos[nombre]
    return pd.Series(defecto, index=eventos.index, dtype=object)


def _verdadero(serie):
    """Booleano estricto: los nulos y cualquier valor no verdadero cuentan como False."""
    return serie.map(lambda valor: bool(valor is True or valor is np.True_)).astype(bool)


def _pase_previo(eventos, tiros):
    """Fila del pase que precede a cada tiro (o NaN): el `shot_key_pass_id` si está,
    y si no, el evento inmediatamente anterior de la misma selección si es un pase."""
    ids = eventos["id"] if "id" in eventos.columns else None
    clave = _columna(eventos, "shot_key_pass_id", None)
    posicion = {}
    if ids is not None:
        posicion = {identificador: i for i, identificador in enumerate(ids)}
    seleccion = _columna(eventos, "team", None).to_numpy()
    tipos = eventos["tipo"].to_numpy()
    previos = []
    for i in tiros:
        fila = None
        pase_id = clave.iloc[i]
        if isinstance(pase_id, str) and pase_id in posicion:
            fila = posicion[pase_id]
        elif i > 0 and tipos[i - 1] == "Pass" and seleccion[i - 1] == seleccion[i]:
            fila = i - 1
        previos.append(fila)
    return previos


def variables_tiro(eventos):
    """Una fila por tiro (`tipo == "Shot"`, en el índice del evento) con sus variables.

    Campo de 120 x 80, la selección ataca hacia x=120 y la portería está en x=120
    entre los postes y=36 e y=44. Variables:

    - `distancia`: distancia en metros-campo del punto del tiro al centro de la
      portería (120, 40).
    - `angulo`: ángulo en radianes bajo el que se ve la portería desde el tiro
      (entre los dos postes). Cuanto mayor, más abierta la ocasión.
    - `cuerpo`: parte del cuerpo (`shot_body_part`: `Right Foot`, `Left Foot`,
      `Head`, `Other`); `Other` si el dato no existe.
    - `jugada`: tipo de jugada (`shot_type`: `Open Play`, `Free Kick`, `Corner`,
      `Penalty`, `Kick Off`); `Open Play` si el dato no existe.
    - `de_primeras`: el tiro es de primeras (`shot_first_time`).
    - `pase_profundidad`: el pase anterior que lo origina fue un pase en profundidad
      (`pass_through_ball` o `pass_technique == "Through Ball"`).
    - `centro`: el pase anterior fue un centro (`pass_cross`).
    - `penalti`: el tiro es un penalti (`shot_type == "Penalty"`).

    El pase anterior es el `shot_key_pass_id` del tiro y, si no hay, el evento
    inmediatamente anterior de la misma selección cuando es un pase.
    """
    eventos = eventos.reset_index(drop=True)
    tiros = np.flatnonzero((eventos["tipo"] == "Shot").to_numpy())
    juego = eventos.iloc[tiros]

    dx = LARGO - juego["x"].astype(float)
    dy = juego["y"].astype(float)
    distancia = np.hypot(dx, dy - CENTRO_PORTERIA)
    # Ángulo entre los vectores del tiro a cada poste.
    bajo = (dx, POSTE_BAJO - dy)
    alto = (dx, POSTE_ALTO - dy)
    cruz = np.abs(bajo[0] * alto[1] - bajo[1] * alto[0])
    producto = bajo[0] * alto[0] + bajo[1] * alto[1]
    angulo = np.arctan2(cruz, producto)

    jugada = _columna(juego, "shot_type", None).fillna("Open Play")
    cuerpo = _columna(juego, "shot_body_part", None).fillna("Other")

    previos = _pase_previo(eventos, tiros)
    tiene = [p is not None for p in previos]
    pases = eventos.iloc[[p for p in previos if p is not None]]
    en_profundidad = pd.Series(False, index=juego.index)
    centro = pd.Series(False, index=juego.index)
    if tiene:
        marcas = np.array(tiene)
        profundo = _verdadero(_columna(pases, "pass_through_ball", None)) | (
            _columna(pases, "pass_technique", None) == "Through Ball"
        )
        cruzado = _verdadero(_columna(pases, "pass_cross", None))
        en_profundidad[marcas] = profundo.to_numpy()
        centro[marcas] = cruzado.to_numpy()

    resultado = pd.DataFrame(
        {
            "distancia": distancia,
            "angulo": angulo,
            "cuerpo": cuerpo,
            "jugada": jugada,
            "de_primeras": _verdadero(_columna(juego, "shot_first_time", None)),
            "pase_profundidad": en_profundidad,
            "centro": centro,
            "penalti": jugada == "Penalty",
        },
        index=juego.index,
    )
    return resultado[VARIABLES]


# --- Entrenamiento y evaluación (ADR 0017, T3102) -------------------------------------

# (competición, temporada) de StatsBomb Open Data. Ningún tiro de la Euro 2024 (55/282).
COMPETICIONES_ENTRENAMIENTO = {
    "Mundial 2022": (43, 106),
    "Copa América 2024": (223, 282),
    "Copa África 2023": (1267, 107),
    "Bundesliga 2023/24": (9, 281),
}
# Ruta absoluta desde la raíz del repositorio, para que valga igual desde un script, la
# API o el contenedor de Airflow (que monta `modelos/` en /opt/airflow/modelos). Se puede
# cambiar con la variable de entorno PIZARRA_MODELO_XG.
RUTA_MODELO = os.environ.get(
    "PIZARRA_MODELO_XG",
    str(Path(__file__).resolve().parents[2] / "modelos" / "xg.joblib"),
)
MODELO_LOGISTICO = "logistica"
MODELO_ARBOLES = "gradient_boosting"
PLIEGUES = 5
SEMILLA = 7
NUMERICAS = ["distancia", "angulo", "de_primeras", "pase_profundidad", "centro"]


def tiros_etiquetados(eventos, match_id=None):
    """Variables de cada tiro más `gol` (`shot_outcome == "Goal"`), `xg_statsbomb`
    (`shot_statsbomb_xg`) y `partido` (el `match_id`). Deja fuera las tandas de
    penaltis (`period == 5`) y los tiros sin coordenadas."""
    eventos = eventos.reset_index(drop=True)
    tiros = eventos[eventos["tipo"] == "Shot"]
    if "period" in tiros.columns:
        tiros = tiros[tiros["period"] != 5]
    tiros = tiros[tiros["x"].notna() & tiros["y"].notna()]
    variables = variables_tiro(eventos).loc[tiros.index]
    variables = variables.assign(
        gol=(_columna(tiros, "shot_outcome", None) == "Goal").astype(int),
        xg_statsbomb=pd.to_numeric(_columna(tiros, "shot_statsbomb_xg", None), errors="coerce"),
        partido=match_id if match_id is not None else _columna(tiros, "match_id", None),
    )
    return variables.reset_index(drop=True)


def _candidato(nombre):
    from sklearn.compose import ColumnTransformer
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import OneHotEncoder, StandardScaler

    categorias = ("categorias", OneHotEncoder(handle_unknown="ignore"), ["cuerpo", "jugada"])
    if nombre == MODELO_LOGISTICO:
        pre = ColumnTransformer([categorias, ("numericas", StandardScaler(), NUMERICAS)])
        return make_pipeline(pre, LogisticRegression(max_iter=1000))
    pre = ColumnTransformer([categorias, ("numericas", "passthrough", NUMERICAS)])
    return make_pipeline(
        pre,
        HistGradientBoostingClassifier(
            max_depth=3, learning_rate=0.05, max_iter=150, random_state=SEMILLA
        ),
    )


def _columnas_modelo(variables):
    datos = variables[["cuerpo", "jugada", *NUMERICAS]].copy()
    for columna in ("de_primeras", "pase_profundidad", "centro"):
        datos[columna] = datos[columna].astype(float)
    return datos


def _pliegues(grupos, n):
    from sklearn.model_selection import GroupKFold

    return list(GroupKFold(n_splits=n).split(np.zeros(len(grupos)), groups=grupos))


class ModeloXg:
    """Modelo entrenado: `predecir(variables)` devuelve la probabilidad de gol de cada
    tiro (los penaltis llevan la tasa fija `tasa_penalti`)."""

    def __init__(self, modelo, tasa_penalti, calibrador=None, nombre=MODELO_LOGISTICO):
        self.modelo = modelo
        self.tasa_penalti = float(tasa_penalti)
        self.calibrador = calibrador
        self.nombre = nombre

    def predecir(self, variables):
        if not len(variables):
            return np.zeros(0)
        probabilidad = self.modelo.predict_proba(_columnas_modelo(variables))[:, 1]
        if self.calibrador is not None:
            probabilidad = self.calibrador.predict(probabilidad)
        return np.where(variables["penalti"].to_numpy(dtype=bool), self.tasa_penalti, probabilidad)


def entrenar_xg(tiros, pliegues=PLIEGUES):
    """Entrena con `tiros` (salida de `tiros_etiquetados`, varios partidos).

    Prueba regresión logística y `HistGradientBoostingClassifier` con `GroupKFold` por
    `partido`, se queda con el de menor *log loss* y aplica calibración isotónica si
    mejora el Brier (también en validación cruzada). Los penaltis no entran en el
    ajuste: su valor es la tasa de gol de los penaltis de `tiros`.
    Devuelve `(ModeloXg, informe)`; el informe lleva las métricas de la validación.
    """
    from sklearn.isotonic import IsotonicRegression
    from sklearn.metrics import brier_score_loss, log_loss

    penaltis = tiros[tiros["penalti"]]
    tasa = float(penaltis["gol"].mean()) if len(penaltis) else 0.0
    juego = tiros[~tiros["penalti"]].reset_index(drop=True)
    datos = _columnas_modelo(juego)
    y = juego["gol"].to_numpy()
    grupos = juego["partido"].to_numpy()
    n = max(2, min(pliegues, len(set(grupos))))
    cortes = _pliegues(grupos, n)

    resultados, probabilidades = {}, {}
    for nombre in (MODELO_LOGISTICO, MODELO_ARBOLES):
        p = np.zeros(len(y))
        for entrenar, validar in cortes:
            modelo = _candidato(nombre).fit(datos.iloc[entrenar], y[entrenar])
            p[validar] = modelo.predict_proba(datos.iloc[validar])[:, 1]
        probabilidades[nombre] = p
        resultados[nombre] = {
            "log_loss": float(log_loss(y, p, labels=[0, 1])),
            "brier": float(brier_score_loss(y, p)),
        }
    elegido = min(resultados, key=lambda nombre: resultados[nombre]["log_loss"])
    p = probabilidades[elegido]

    # Calibración isotónica: se decide con el Brier de la propia validación cruzada.
    calibrada = np.zeros(len(y))
    for entrenar, validar in cortes:
        iso = IsotonicRegression(y_min=0, y_max=1, out_of_bounds="clip")
        calibrada[validar] = iso.fit(p[entrenar], y[entrenar]).predict(p[validar])
    brier_calibrado = float(brier_score_loss(y, calibrada))
    calibrar = brier_calibrado < resultados[elegido]["brier"]
    calibrador = None
    if calibrar:
        calibrador = IsotonicRegression(y_min=0, y_max=1, out_of_bounds="clip").fit(p, y)

    modelo = _candidato(elegido).fit(datos, y)
    informe = {
        "modelo": elegido,
        "candidatos": resultados,
        "calibrado": bool(calibrar),
        "brier_calibrado_cv": brier_calibrado,
        "tiros": int(len(juego)),
        "goles": int(y.sum()),
        "penaltis": int(len(penaltis)),
        "tasa_penalti": tasa,
        "pliegues": int(n),
        "variables": VARIABLES,
    }
    return ModeloXg(modelo, tasa, calibrador, elegido), informe


def evaluar_xg(modelo, tiros, tramos=10):
    """Evalúa `modelo` contra el xG de StatsBomb sobre `tiros` (la Euro 2024).

    Devuelve un dict con `propio` (todos los tiros), `propio_mismos_tiros` y
    `statsbomb` (solo los tiros que tienen xG de StatsBomb), cada uno con `log_loss`,
    `brier` y `auc`; `calibracion` (por tramos de probabilidad del modelo propio:
    media predicha y frecuencia real) y `por_partido` (DataFrame con la suma de xG de
    cada modelo y los goles de cada partido).
    """
    from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score

    y = tiros["gol"].to_numpy()
    propio = modelo.predecir(tiros)
    sb = tiros["xg_statsbomb"].to_numpy(dtype=float)

    def cifras(real, p):
        return {
            "log_loss": float(log_loss(real, np.clip(p, 1e-6, 1 - 1e-6), labels=[0, 1])),
            "brier": float(brier_score_loss(real, p)),
            "auc": float(roc_auc_score(real, p)) if len(set(real)) > 1 else float("nan"),
        }

    con_sb = ~np.isnan(sb)
    tramo = np.clip(np.digitize(propio, np.linspace(0, 1, tramos + 1)[1:-1]), 0, tramos - 1)
    calibracion = [
        {
            "tramo": int(t),
            "tiros": int((tramo == t).sum()),
            "predicho": float(propio[tramo == t].mean()),
            "real": float(y[tramo == t].mean()),
        }
        for t in range(tramos)
        if (tramo == t).any()
    ]
    por_partido = (
        pd.DataFrame(
            {
                "partido": tiros["partido"].to_numpy(),
                "xg_propio": propio,
                "xg_statsbomb": np.nan_to_num(sb),
                "goles": y,
            }
        )
        .groupby("partido", as_index=False)
        .sum()
    )
    return {
        "tiros": int(len(tiros)),
        "propio": cifras(y, propio),
        "propio_mismos_tiros": cifras(y[con_sb], propio[con_sb]),
        "statsbomb": cifras(y[con_sb], sb[con_sb]),
        "calibracion": calibracion,
        "por_partido": por_partido,
    }


def guardar_modelo(modelo, informe, ruta=RUTA_MODELO):
    """Guarda el modelo (`.joblib`) y sus metadatos junto a él (`.json`)."""
    import json
    from pathlib import Path

    import joblib

    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(modelo, ruta)
    ruta.with_suffix(".json").write_text(
        json.dumps(informe, indent=2, ensure_ascii=False, default=str), encoding="utf-8"
    )
    return ruta


def cargar_modelo(ruta=RUTA_MODELO):
    """Carga el modelo guardado, o `None` si no existe."""
    from pathlib import Path

    import joblib

    ruta = Path(ruta)
    return joblib.load(ruta) if ruta.exists() else None


def xg_propio_eventos(eventos, modelo):
    """`xg_propio` de cada evento de Silver, en su índice: la probabilidad de gol del
    modelo propio para cada `Shot` con coordenadas y `NaN` en el resto. Sin `modelo`
    (`None`, porque aún no se ha entrenado) todo queda en `NaN`. No usa el xG de
    StatsBomb ni el 360."""
    resultado = pd.Series(np.nan, index=eventos.index, dtype=float)
    if modelo is None or not len(eventos):
        return resultado
    variables = variables_tiro(eventos)  # índice = posición del evento
    con_coordenadas = eventos["x"].notna().to_numpy() & eventos["y"].notna().to_numpy()
    variables = variables[con_coordenadas[variables.index.to_numpy()]]
    if not len(variables):
        return resultado
    resultado.iloc[variables.index.to_numpy()] = modelo.predecir(variables)
    return resultado
