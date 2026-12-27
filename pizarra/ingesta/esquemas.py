"""Esquemas Pandera de la capa Silver."""

import pandera.pandas as pa

# Tipos (ya normalizados) que pueden venir sin `location`.
TIPOS_SIN_POSICION = frozenset(
    {
        "Starting XI",
        "Half Start",
        "Half End",
        "Tactical Shift",
        "Substitution",
        "Injury Stoppage",
        "Player Off",
        "Player On",
        "Bad Behaviour",
        "Camera On",
        "Camera off",
    }
)


PREFIJO_DIRECTO = "af-"  # ids de evento de `adaptadores/api_football.py`


def _con_posicion(eventos):
    """Fila a fila: tiene `x` e `y`, o su tipo no necesita posición.

    Los eventos del modo directo (id `af-…`, ADR 0015) vienen sin coordenadas: API-Football
    no las da y no se inventan. El resto de orígenes sigue exigiéndolas.
    """
    return (
        eventos["tipo"].isin(TIPOS_SIN_POSICION)
        | eventos["id"].astype(str).str.startswith(PREFIJO_DIRECTO)
        | (eventos["x"].notna() & eventos["y"].notna())
    )


ESQUEMA_EVENTOS = pa.DataFrameSchema(
    {
        "id": pa.Column(str, unique=True),
        "type": pa.Column(str),
        "tipo": pa.Column(str),
        "team": pa.Column(str),
        "period": pa.Column(int, pa.Check.ge(1)),
        "minute": pa.Column(int, pa.Check.ge(0)),
        "x": pa.Column(float, pa.Check.in_range(0, 120), nullable=True),
        "y": pa.Column(float, pa.Check.in_range(0, 80), nullable=True),
        "fin_x": pa.Column(float, nullable=True),
        "fin_y": pa.Column(float, nullable=True),
        "fin_z": pa.Column(float, nullable=True),
    },
    # ignore_na=False: si no, Pandera pasa por alto las filas con algún nulo,
    # que son justo las que hay que comprobar.
    checks=pa.Check(
        _con_posicion, ignore_na=False, error="x/y obligatorios en este tipo de evento"
    ),
)

ESQUEMA_PARTIDO = pa.DataFrameSchema(
    {
        "match_id": pa.Column(int, unique=True),
        "match_date": pa.Column(str),
        "competition_stage": pa.Column(str),
        "home_team_id": pa.Column(int),
        "home_team": pa.Column(str),
        "away_team_id": pa.Column(int),
        "away_team": pa.Column(str),
        "home_score": pa.Column(int, pa.Check.ge(0)),
        "away_score": pa.Column(int, pa.Check.ge(0)),
        "origen": pa.Column(str, required=False),
    },
    coerce=True,
)

# Una fila por jugador de cada `tactics`. La usan `alineacion` y `cambio_tactico`.
ESQUEMA_TACTICA = pa.DataFrameSchema(
    {
        "evento_id": pa.Column(str),
        "period": pa.Column(int, pa.Check.ge(1)),
        "minute": pa.Column(int, pa.Check.ge(0)),
        "seleccion_id": pa.Column(int),
        "seleccion": pa.Column(str),
        "formacion": pa.Column(int),
        "jugador_id": pa.Column(int),
        "jugador": pa.Column(str),
        "posicion_id": pa.Column(int),
        "posicion": pa.Column(str),
        "dorsal": pa.Column(int),
    },
    coerce=True,
    unique=["evento_id", "jugador_id"],
)


# Eventos de Wyscout ya pasados al campo de StatsBomb, para entrenar la rejilla de xT.
ESQUEMA_WYSCOUT = pa.DataFrameSchema(
    {
        "tipo": pa.Column(str, pa.Check.isin(["Pass", "Shot"])),
        "x": pa.Column(float, pa.Check.in_range(0, 120)),
        "y": pa.Column(float, pa.Check.in_range(0, 80)),
        "fin_x": pa.Column(float, pa.Check.in_range(0, 120), nullable=True),
        "fin_y": pa.Column(float, pa.Check.in_range(0, 80), nullable=True),
        "pass_outcome": pa.Column(object, pa.Check.isin(["Incomplete"]), nullable=True),
        "shot_outcome": pa.Column(object, pa.Check.isin(["Goal", "Missed"]), nullable=True),
    },
    checks=[
        pa.Check(
            lambda e: (e["tipo"] != "Pass") | (e["fin_x"].notna() & e["fin_y"].notna()),
            ignore_na=False,
            error="un pase necesita posición de fin",
        ),
        pa.Check(
            lambda e: (e["tipo"] != "Shot") | e["pass_outcome"].isna(),
            ignore_na=False,
            error="un tiro no tiene resultado de pase",
        ),
    ],
    coerce=True,
    strict=True,
)


# Datos 360 (ADR 0018): un jugador visible por fila. Sin rango en `x`/`y`: la cámara
# enseña jugadores justo fuera de la línea.
ESQUEMA_FOTO_360 = pa.DataFrameSchema(
    {
        "evento_id": pa.Column(str),
        "orden": pa.Column(int, pa.Check.ge(0)),
        "companero": pa.Column(bool),
        "actor": pa.Column(bool),
        "portero": pa.Column(bool),
        "x": pa.Column(float),
        "y": pa.Column(float),
    },
    coerce=True,
    strict=True,
    unique=["evento_id", "orden"],
)

# Área que abarca la cámara en cada evento: lista de pares [x, y].
ESQUEMA_AREA_360 = pa.DataFrameSchema(
    {
        "evento_id": pa.Column(str),
        "poligono": pa.Column(object),
    },
    coerce=True,
    strict=True,
    unique=["evento_id"],
)
