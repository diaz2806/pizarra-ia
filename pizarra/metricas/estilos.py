"""Estilos de juego: agrupa las selecciones por sus métricas medias.

Entrada: un DataFrame con una fila por selección y las columnas de `RASGOS`
(medias del torneo de cada métrica). Cada rasgo se estandariza (media 0,
desviación 1) antes de agrupar con KMeans, para que ninguno domine por su escala.
"""

import pandas as pd

RASGOS = ("ppda", "altura_recuperacion", "field_tilt", "pases")

# Texto de cada rasgo cuando el centroide queda alto o bajo (en desviaciones típicas).
_DESCRIPCION = {
    "ppda": ("presiona mucho (PPDA bajo)", "presiona poco (PPDA alto)"),
    "altura_recuperacion": ("recupera arriba", "recupera atrás"),
    "field_tilt": ("domina el campo rival", "cede el campo"),
    "pases": ("circula mucho el balón", "pasa poco"),
}
# Para PPDA, un valor bajo es presionar más: se invierte el signo del texto.
_UMBRAL = 0.5


def agrupar_estilos(rasgos_df, k=3, semilla=0):
    """Agrupa las selecciones en `k` estilos de juego.

    `rasgos_df` necesita las columnas `seleccion` y las de `RASGOS`. Devuelve un
    DataFrame con `seleccion` y `grupo` (0..k-1). Con la misma semilla el
    resultado es siempre el mismo. Los centroides, en rasgos estandarizados,
    quedan en `resultado.attrs["centroides"]` para `etiqueta_estilo`.
    """
    # Import aquí: el resto del paquete funciona sin scikit-learn.
    from sklearn.cluster import KMeans

    faltan = [c for c in ("seleccion", *RASGOS) if c not in rasgos_df]
    if faltan:
        raise ValueError(f"Faltan columnas: {faltan}")
    datos = rasgos_df.dropna(subset=list(RASGOS)).reset_index(drop=True)
    if not 1 <= k <= len(datos):
        raise ValueError(f"k={k} no es válido con {len(datos)} selecciones")

    valores = datos[list(RASGOS)].astype(float)
    desv = valores.std(ddof=0).replace(0, 1.0)
    z = (valores - valores.mean()) / desv

    modelo = KMeans(n_clusters=k, random_state=semilla, n_init=10).fit(z.to_numpy())
    resultado = pd.DataFrame({"seleccion": datos["seleccion"], "grupo": modelo.labels_})
    resultado.attrs["centroides"] = pd.DataFrame(
        modelo.cluster_centers_, columns=list(RASGOS)
    )
    return resultado


def etiqueta_estilo(grupo, centroides):
    """Describe un grupo a partir de su centroide (rasgos estandarizados).

    `centroides` es `resultado.attrs["centroides"]` de `agrupar_estilos`. El texto
    lo genera el código: nombra los rasgos cuyo centroide se aleja más de media
    desviación típica de la media del torneo.
    """
    fila = centroides.loc[grupo]
    partes = []
    for rasgo in RASGOS:
        z = float(fila[rasgo])
        if abs(z) < _UMBRAL:
            continue
        alto, bajo = _DESCRIPCION[rasgo]
        # PPDA bajo = presión alta: el texto «alto» corresponde a z negativo.
        if rasgo == "ppda":
            partes.append(alto if z < 0 else bajo)
        else:
            partes.append(alto if z > 0 else bajo)
    if not partes:
        return f"Grupo {grupo}: estilo cercano a la media del torneo"
    return f"Grupo {grupo}: " + ", ".join(partes)
