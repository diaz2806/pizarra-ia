"""Evaluación de las alertas del Observador frente a momentos clave. Sin LLM.

Los datos de evaluación están en `eval/`:

- `momentos_clave/<partido_id>.json`: parte de un borrador generado con
  `momentos_borrador` y se completa a mano.
- `regresion/preguntas.yaml`: preguntas con la respuesta calculada desde Gold y
  prompts maliciosos con el comportamiento esperado.
"""

from pizarra.metricas.dominio import TRAMOS
from pizarra.replay.fuente import ORDEN

# xG a partir del cual un tiro que no es gol se propone como momento clave.
XG_OCASION = 0.2


def momentos_borrador(eventos):
    """Momentos clave propuestos a partir de los eventos Silver de un partido.

    - `gol`: tiro con `shot_outcome == 'Goal'`.
    - `ocasion`: cualquier otro tiro con xG >= 0,2. El Observador no tiene ninguna
      alerta de este tipo.
    - `cambio_sistema`: evento `Tactical Shift`.

    La tanda de penaltis no se cuenta. Devuelve una lista en orden de juego.
    """
    juego = eventos[eventos["period"].isin(TRAMOS)].sort_values(ORDEN)
    momentos = []
    for evento in juego.to_dict("records"):
        if evento["tipo"] == "Tactical Shift":
            tipo = "cambio_sistema"
            descripcion = f"{evento['team']} cambia de sistema"
        elif evento["tipo"] != "Shot":
            continue
        elif evento["shot_outcome"] == "Goal":
            tipo = "gol"
            descripcion = f"Gol de {evento['player']}"
        elif evento["shot_statsbomb_xg"] >= XG_OCASION:
            tipo = "ocasion"
            descripcion = (
                f"Tiro de {evento['player']} (xG {evento['shot_statsbomb_xg']:.2f})"
            )
        else:
            continue
        momentos.append(
            {
                "minuto": int(evento["minute"]),
                "segundo": int(evento["second"]),
                "tipo": tipo,
                "seleccion": evento["team"],
                "descripcion": descripcion,
            }
        )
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
