"""Evaluación de las alertas del Observador frente a momentos clave. Sin LLM.

Los datos de evaluación están en `eval/`:

- `momentos_clave/<partido_id>.json`: parte de un borrador generado con
  `momentos_borrador` y se completa a mano.
- `regresion/preguntas.yaml`: preguntas con la respuesta calculada desde Gold y
  prompts maliciosos con el comportamiento esperado.
"""

from pizarra.agentes.observador import tarjeta_de_expulsion
from pizarra.metricas.dominio import TRAMOS
from pizarra.replay.fuente import ORDEN

# xG a partir del cual un tiro que no es gol se propone como momento clave. Es más
# bajo que el del Observador a propósito (ADR 0003).
XG_MOMENTO_OCASION = 0.2


def momentos_borrador(eventos):
    """Momentos clave propuestos a partir de los eventos Silver de un partido.

    - `gol`: tiro con `shot_outcome == 'Goal'` o evento `Own Goal For`.
    - `penalti`: tiro con `shot_type == 'Penalty'`, además de su `gol` u `ocasion`.
    - `ocasion`: tiro que no es gol con xG >= 0,2.
    - `expulsion`: roja o segunda amarilla.
    - `cambio_sistema`: `Tactical Shift` que cambia la formación de la selección.

    La tanda de penaltis no se cuenta. Devuelve una lista en orden de juego.
    """
    juego = eventos[eventos["period"].isin(TRAMOS)].sort_values(ORDEN)
    formaciones = {}  # selección -> última formación conocida
    momentos = []
    for evento in juego.to_dict("records"):
        seleccion = evento["team"]
        hallados = []  # (tipo, descripción)
        if evento["tipo"] in ("Starting XI", "Tactical Shift"):
            anterior = formaciones.get(seleccion)
            formaciones[seleccion] = evento["tactics_formation"]
            if (
                evento["tipo"] == "Tactical Shift"
                and anterior is not None
                and anterior != evento["tactics_formation"]
            ):
                hallados.append(("cambio_sistema", f"{seleccion} cambia de sistema"))
        elif evento["tipo"] == "Own Goal For":
            hallados.append(("gol", f"Autogol a favor de {seleccion}"))
        elif tarjeta_de_expulsion(evento):
            hallados.append(("expulsion", f"Expulsión de {evento['player']}"))
        elif evento["tipo"] == "Shot":
            if evento.get("shot_type") == "Penalty":
                hallados.append(("penalti", f"Penalti de {evento['player']}"))
            if evento["shot_outcome"] == "Goal":
                hallados.append(("gol", f"Gol de {evento['player']}"))
            elif evento["shot_statsbomb_xg"] >= XG_MOMENTO_OCASION:
                xg = evento["shot_statsbomb_xg"]
                hallados.append(
                    ("ocasion", f"Tiro de {evento['player']} (xG {xg:.2f})")
                )
        momentos += [
            {
                "minuto": int(evento["minute"]),
                "segundo": int(evento["second"]),
                "tipo": tipo,
                "seleccion": seleccion,
                "descripcion": descripcion,
            }
            for tipo, descripcion in hallados
        ]
    return momentos


def precision_cobertura(alertas, momentos, margen_min=2):
    """Compara las alertas de un partido con sus momentos clave.

    Una alerta acierta si cae a `margen_min` minutos o menos de un momento clave del
    mismo tipo. Se comparan los minutos del marcador, sin los segundos, y no se mira
    la selección.

    `alertas` son objetos `Alerta` y `momentos`, diccionarios con `minuto` y `tipo`.
    Devuelve un diccionario con:

    - `precision`: fracción de las alertas que aciertan (`None` si no hay alertas).
    - `cobertura`: fracción de los momentos con alguna alerta que acierta en ellos
      (`None` si no hay momentos).
    """

    def coincide(alerta, momento):
        return (
            alerta.tipo == momento["tipo"]
            and abs(alerta.minuto - momento["minuto"]) <= margen_min
        )

    aciertos = [any(coincide(a, m) for m in momentos) for a in alertas]
    cubiertos = [any(coincide(a, m) for a in alertas) for m in momentos]
    return {
        "precision": sum(aciertos) / len(aciertos) if aciertos else None,
        "cobertura": sum(cubiertos) / len(cubiertos) if cubiertos else None,
    }
