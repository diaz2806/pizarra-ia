"""Catálogo de herramientas: la única fuente de verdad para el Analista y el MCP.

Cada herramienta es un método de `pizarra.consultas.Consultas` con su nombre, la
descripción que lee el modelo y el JSON Schema de sus parámetros. `validar` comprueba
una llamada contra ese schema y `ejecutar` la lanza; los dos fallan con un
`ValueError` que dice qué corregir.
"""

from pizarra.consultas import MAX_JUGADORES
from pizarra.rag import MAX_FRAGMENTOS
from pizarra.torneos import TORNEOS

MAX_EVENTOS = 100  # filas de `eventos` por llamada: el contexto es finito
_MAX_ENTERO = 2**31 - 1  # los ids de Gold son `Integer`

FASES = ("Group Stage", "Round of 16", "Quarter-finals", "Semi-finals", "3rd Place Final", "Final")
# Los de StatsBomb tal como quedan en Gold (sin asterisco).
TIPOS_EVENTO = (
    "50/50",
    "Bad Behaviour",
    "Ball Receipt",
    "Ball Recovery",
    "Block",
    "Camera On",
    "Camera off",
    "Carry",
    "Clearance",
    "Dispossessed",
    "Dribble",
    "Dribbled Past",
    "Duel",
    "Error",
    "Foul Committed",
    "Foul Won",
    "Goal Keeper",
    "Half End",
    "Half Start",
    "Injury Stoppage",
    "Interception",
    "Miscontrol",
    "Offside",
    "Own Goal Against",
    "Own Goal For",
    "Pass",
    "Player Off",
    "Player On",
    "Pressure",
    "Referee Ball-Drop",
    "Shield",
    "Shot",
    "Starting XI",
    "Substitution",
    "Tactical Shift",
)


def _entero(descripcion, minimo, maximo=None):
    esquema = {"type": "integer", "description": descripcion, "minimum": minimo}
    if maximo is not None:
        esquema["maximum"] = maximo
    return esquema


def _texto(descripcion, valores=None):
    esquema = {"type": "string", "description": descripcion}
    if valores is not None:
        esquema["enum"] = list(valores)
    return esquema


def _herramienta(nombre, descripcion, obligatorios=(), /, **parametros):
    return {
        "nombre": nombre,
        "descripcion": descripcion,
        "parametros": {
            "type": "object",
            "properties": parametros,
            "required": list(obligatorios),
            "additionalProperties": False,
        },
    }


_PARTIDO_ID = _entero(
    "Id del partido (columna `id` de `listar_partidos`).", 1, _MAX_ENTERO
)
_SELECCION = _texto("Nombre en inglés de la selección (`Spain`) o su id.")
_TORNEO = _texto(
    "Torneo: `euro2024` (por defecto), `copa_america2024` o `mundial2022` (solo sus "
    "eliminatorias). Pásalo solo si la pregunta no es de la Euro.",
    [t.origen for t in TORNEOS],
)
_PERIODO = _entero(
    "1 y 2 son las partes, 3 y 4 la prórroga y 5 la tanda de penaltis.", 1, 5
)

_COLUMNAS_PARTIDO = (
    "`id` (el `partido_id`), `fecha`, `fase`, `local` y `visitante` (selecciones, con "
    "`local_id` y `visitante_id`), `goles_local` y `goles_visitante` (sin la tanda de "
    "penaltis)."
)
# Solo `partido` trae la tanda: `listar_partidos` no la cuenta.
_TANDA = (
    " `penaltis_local` y `penaltis_visitante`: goles de la tanda de penaltis (nulos si "
    "no la hubo); el que más marcó pasó la eliminatoria."
)

HERRAMIENTAS = [
    _herramienta(
        "listar_partidos",
        f"Partidos del torneo por fecha. Columnas: {_COLUMNAS_PARTIDO}",
        fase=_texto("Solo los partidos de esta fase.", FASES),
        torneo=_TORNEO,
    ),
    _herramienta(
        "partido",
        f"Fecha, fase, selecciones y marcador de un partido: {_COLUMNAS_PARTIDO}{_TANDA}",
        ["partido_id"],
        partido_id=_PARTIDO_ID,
    ),
    _herramienta(
        "resumen_partido",
        "Totales de cada selección en un partido, ya calculados: `goles`, `tiros`, "
        "`tiros_a_puerta` (gol o parada), `xg` (goles esperados; si StatsBomb no lo da, "
        "el del modelo propio, y `fuente_xg` dice `propio`: entonces di «xG propio»), `pases`, "
        "`pases_completados`, `corners`, `faltas_cometidas`, `tarjetas_amarillas` y "
        "`tarjetas_rojas` (una doble amarilla cuenta en las dos), `fueras_de_juego`, "
        "`sustituciones`, `cambios_de_sistema` (cambios tácticos que cambian el dibujo; "
        "`cambios_de_sistema_partido` suma las dos selecciones) y `cambios_tacticos` "
        "(todos, también los que solo mueven posiciones). Sin `periodo`, todo el partido menos la tanda de penaltis.",
        ["partido_id"],
        partido_id=_PARTIDO_ID,
        seleccion=_SELECCION,
        periodo=_PERIODO,
    ),
    _herramienta(
        "buscar_en_informes",
        "Busca por significado en las fichas y los informes de los 51 partidos de la "
        "Euro 2024 (RAG) y devuelve los fragmentos más parecidos a `pregunta`: "
        "`fecha`, `fase`, `seccion` (resultado, ataque, presion, dominio, sistema o una "
        "sección de informe) y `texto`. Úsala para lo que va más allá de este partido: "
        "otros partidos, el torneo de una selección o comparar partidos. Para cifras de "
        "este partido, mejor las demás herramientas.",
        ["pregunta"],
        pregunta=_texto("Lo que se busca, en una frase."),
        seleccion=_texto(
            "Solo partidos de esta selección, en inglés (`Spain`) o en español."
        ),
        partido_id=_PARTIDO_ID,
        limite=_entero(f"Fragmentos como mucho; el máximo es {MAX_FRAGMENTOS}.", 1),
    ),
    _herramienta(
        "goles_y_ocasiones",
        "Goles y ocasiones de un partido, ya calculados. `goles`, en orden de juego: "
        "`minuto`, `periodo`, `seleccion`, `jugador` y `apodo` (quien marcó; en un gol "
        "en propia puerta, `en_propia_puerta` y el jugador rival que la mete), `xg` "
        "(con `fuente_xg`: si es `propio`, di «xG propio»), "
        "`penalti`, `asistente` (último pase al goleador justo antes; nulo si no lo "
        "hubo), `marcador` tras el gol (local-visitante) y `gol_de_la_victoria` (el que "
        "dio al ganador la ventaja que ya no perdió). `ocasiones`: los tiros de más xG, "
        "de mayor a menor, con `es_gol` y `resultado`; el primero es el tiro más claro. "
        "Úsala para cualquier pregunta sobre goles, goleadores u ocasiones.",
        ["partido_id"],
        partido_id=_PARTIDO_ID,
        seleccion=_SELECCION,
        limite=_entero(f"Ocasiones como mucho; el máximo es {MAX_JUGADORES}.", 1),
    ),
    _herramienta(
        "estadisticas_jugadores",
        "Totales de cada jugador en un partido, ya calculados, de más a menos según "
        "`ordenar_por`: `pases`, `pases_completados`, `pases_ultimo_tercio`, `tiros`, "
        "`tiros_a_puerta`, `goles`, `xg` (con `fuente_xg`; si es `propio`, di «xG propio»), "
        "`regates_completados`, `recuperaciones`, "
        "`intercepciones`, `presiones`, `faltas_cometidas` y `faltas_recibidas`. Úsala "
        "para cualquier pregunta sobre lo que hizo un jugador o sobre quién hizo más de "
        f"algo. Máximo {MAX_JUGADORES} filas; si `fuente.truncado`, faltan.",
        ["partido_id"],
        partido_id=_PARTIDO_ID,
        seleccion=_SELECCION,
        jugador=_texto(
            "Nombre, apellido o apodo del jugador (o su id), para ver solo a ese."
        ),
        ordenar_por=_texto(
            "Columna por la que ordenar, de más a menos.",
            [
                "pases",
                "pases_completados",
                "pases_ultimo_tercio",
                "tiros",
                "tiros_a_puerta",
                "goles",
                "xg",
                "regates_completados",
                "recuperaciones",
                "intercepciones",
                "presiones",
                "faltas_cometidas",
                "faltas_recibidas",
            ],
        ),
        limite=_entero(f"Filas como mucho; el máximo es {MAX_JUGADORES}.", 1),
    ),
    _herramienta(
        "cambios_tacticos",
        "Cambios tácticos de un partido en orden de juego: `minuto`, `periodo`, "
        "`seleccion`, `formacion` que queda tras el cambio y `cambia_dibujo` (falso si "
        "la formación es la misma que antes). `evento_id` es el que trae la alerta "
        "`cambio_sistema`.",
        ["partido_id"],
        partido_id=_PARTIDO_ID,
        seleccion=_SELECCION,
    ),
    _herramienta(
        "alineaciones",
        "Alineación de una selección en un partido: `formacion_inicial`, `titulares` "
        "(`dorsal`, `nombre`, `apodo`, `posicion` y `jugador_id`) y `suplentes` que "
        "entraron, con su `minuto`, `periodo` y a quién sustituyen (`sustituye_a`).",
        ["partido_id", "seleccion"],
        partido_id=_PARTIDO_ID,
        seleccion=_SELECCION,
    ),
    _herramienta(
        "metricas_partido",
        "Presión y formación de cada selección en el partido. `ppda`: pases del rival "
        "por acción defensiva (menor = más presión). `altura_recuperacion`: x media de "
        "las recuperaciones, de 0 a 120 (portería rival). `formacion_inicial`: por "
        "ejemplo `4-2-3-1`. `lectura`: qué selección presiona más y cuál recupera más "
        "arriba, ya calculado.",
        ["partido_id"],
        partido_id=_PARTIDO_ID,
        seleccion=_SELECCION,
    ),
    _herramienta(
        "metricas_tramos",
        "Dominio por `tramo` de 15 minutos y selección: `pases_completados`, `tiros`, "
        "`xg` (goles esperados) y `field_tilt`: de los pases completados en el último "
        "tercio por las dos selecciones, % que son de esta (0 a 100). `lectura`: por "
        "selección, el tramo de más y de menos dominio y si sube o baja en cada tramo. "
        "No trae PPDA ni altura de recuperación: están en `metricas_partido`.",
        ["partido_id"],
        partido_id=_PARTIDO_ID,
        seleccion=_SELECCION,
    ),
    _herramienta(
        "eventos",
        "Eventos sueltos de un partido en orden de juego, para ver una jugada concreta. "
        "Para goles, ocasiones, totales o lo que hizo un jugador usa antes "
        "`goles_y_ocasiones`, `resumen_partido` o `estadisticas_jugadores`: aquí un "
        "partido tiene miles de eventos, así que filtra. Columnas: `periodo`, `minuto`, `segundo`, `tipo`, `subtipo`, "
        "`seleccion`, `jugador`, `receptor` (del pase; en un `Substitution`, quien "
        "entra y `jugador` quien sale), `x`, `y` (de 0 a 120 y de 0 a 80; se ataca "
        "hacia x = 120), `fin_x`, `fin_y`, `fin_z` (destino), `xg` (de un tiro) y "
        "`resultado` (en un pase, nulo significa completado; en una falta, la "
        "tarjeta). Un gol es un `Shot` con resultado `Goal` o un `Own Goal For`. "
        f"Máximo {MAX_EVENTOS} filas: si `fuente.truncado`, faltan y no cuentes sobre "
        "esa lista.",
        ["partido_id"],
        partido_id=_PARTIDO_ID,
        minuto_desde=_entero("Primer minuto, incluido.", 0, _MAX_ENTERO),
        minuto_hasta=_entero("Último minuto, incluido.", 0, _MAX_ENTERO),
        tipo=_texto("Tipo de evento de StatsBomb.", TIPOS_EVENTO),
        subtipo=_texto(
            "Detalle del tipo, en inglés: en `Pass`, `Corner`, `Free Kick` o "
            "`Throw-in`; en `Shot`, `Penalty`; en `Duel`, `Tackle`."
        ),
        seleccion=_SELECCION,
        jugador=_entero(
            "Id del jugador que hace la acción (columna `id` de `buscar_jugador`).",
            1,
            _MAX_ENTERO,
        ),
        periodo=_PERIODO,
        limite=_entero(f"Filas como mucho; el máximo es {MAX_EVENTOS}.", 1),
    ),
    _herramienta(
        "buscar_jugador",
        "Jugadores cuyo nombre o apodo contiene esas palabras: `id` (el del jugador), "
        "`nombre`, `apodo`, `seleccion` y `seleccion_id`. Máximo "
        f"{MAX_JUGADORES} filas.",
        ["nombre"],
        nombre=_texto("Nombre, apellido o apodo del jugador."),
    ),
    _herramienta(
        "red_pases",
        "Red de pases de una selección en un partido, hasta su primera sustitución. "
        "`nodos`: `jugador`, posición media de sus pases (`x` de 0 a 120, `y` de 0 a "
        "80) y `pases` completados que dio. `aristas`: `pases` completados de un "
        "jugador (`de`) a otro (`a`).",
        ["partido_id", "seleccion"],
        partido_id=_PARTIDO_ID,
        seleccion=_SELECCION,
    ),
    _herramienta(
        "xt_jugadores",
        "xT (amenaza esperada) de cada jugador en un partido, de más a menos: `jugador`, "
        "`seleccion`, `xt` (suma del valor que sus pases y conducciones añaden al "
        "ataque) y `acciones`. La rejilla es la misma para todos los partidos (entrenada "
        "con Wyscout), así que se puede comparar entre partidos. Máximo "
        f"{MAX_JUGADORES} filas; si `fuente.truncado`, faltan.",
        ["partido_id"],
        partido_id=_PARTIDO_ID,
        seleccion=_SELECCION,
        limite=_entero(f"Filas como mucho; el máximo es {MAX_JUGADORES}.", 1),
    ),
    _herramienta(
        "xt_selecciones",
        "xT (amenaza esperada) de cada selección en un partido: `xt` (suma del de sus "
        "jugadores) y `acciones`. `lectura`: qué selección genera más xT.",
        ["partido_id"],
        partido_id=_PARTIDO_ID,
        seleccion=_SELECCION,
    ),
    _herramienta(
        "rivales_superados",
        "Rivales superados por los pases de un partido (datos 360), ya calculados: "
        "`selecciones` y `jugadores` (de más a menos), cada uno con `pases` medibles, "
        "`rivales_superados` y `por_pase`. Solo cuenta los rivales que se ven en "
        "cámara. Si trae `aviso`, el partido no tiene datos 360: no des ninguna cifra.",
        ["partido_id"],
        partido_id=_PARTIDO_ID,
        seleccion=_SELECCION,
        jugador=_texto("Nombre, apellido o apodo del jugador (o su id), para ver solo a ese."),
        limite=_entero(f"Jugadores como mucho; el máximo es {MAX_JUGADORES}.", 1),
    ),
    _herramienta(
        "presion",
        "Presión al recibir el balón de un partido (datos 360), ya calculada: rivales a "
        "menos de 5 m de quien recibe, de media. `partido`, `selecciones` y `jugadores` "
        "(de más a menos presión), con `recepciones` medibles y `presion_media`. Solo "
        "cuenta los rivales que se ven en cámara. Si trae `aviso`, el partido no tiene "
        "datos 360: no des ninguna cifra.",
        ["partido_id"],
        partido_id=_PARTIDO_ID,
        seleccion=_SELECCION,
        jugador=_texto("Nombre, apellido o apodo del jugador (o su id), para ver solo a ese."),
        limite=_entero(f"Jugadores como mucho; el máximo es {MAX_JUGADORES}.", 1),
    ),
    _herramienta(
        "fisico",
        "Lo que corrió cada jugador de un partido con seguimiento (solo las eliminatorias "
        "del Mundial 2022), ya calculado: una fila por jugador con `lado` (`local` o "
        "`visitante`), `dorsal`, `nombre`, `portero`, `distancia` (km), `punta` (velocidad "
        "máxima en km/h) y `sprints` (rachas a 25 km/h o más), de más a menos distancia. "
        "Si trae `aviso`, el partido no tiene seguimiento: no des ninguna cifra.",
        ["partido_id"],
        partido_id=_PARTIDO_ID,
    ),
    _herramienta(
        "presiones",
        "Presiones destacadas de un partido con seguimiento (solo las eliminatorias del "
        "Mundial 2022): cada momento en que 3 o más rivales estuvieron a menos de 5 m de "
        "quien llevaba el balón. `presiona` (`local` o `visitante`), `periodo`, `desde` y "
        "`hasta` (segundos de juego: el minuto es `desde` // 60 + 1), `jugadores` (los que "
        "presionaban a la vez), `nombres` y `recupera` (si recuperaron el balón en 5 s). "
        "Si trae `aviso`, el partido no tiene seguimiento: no des ninguna cifra.",
        ["partido_id"],
        partido_id=_PARTIDO_ID,
    ),
    _herramienta(
        "linea_defensiva",
        "Altura de la línea defensiva (datos 360) por `tramo` de 15 minutos y selección: "
        "`altura`, x media de 0 (su portería) a 120 de los cuatro defensas visibles más "
        "retrasados cuando el rival tiene el balón, y `eventos` que entran en la media. "
        "Solo cuenta lo que se ve en cámara. Si trae `aviso`, el partido no tiene datos "
        "360: no des ninguna cifra.",
        ["partido_id"],
        partido_id=_PARTIDO_ID,
        seleccion=_SELECCION,
    ),
    _herramienta(
        "ranking_torneo",
        "Cifras de cada selección en TODO el torneo, ya sumadas en código: `partidos`, "
        "`goles`, `xg_por_partido`, `tiros_por_partido`, `ppda`, `field_tilt` y "
        "`acierto_pase`. Para «¿cuántos goles marcó España en toda la Euro?» o comparar "
        "selecciones en el torneo; no sumes partidos tú.",
        [],
        seleccion=_SELECCION,
        torneo=_TORNEO,
    ),
    _herramienta(
        "estilo_juego",
        "Estilo de juego de una selección en todo el torneo: `grupo`, `etiqueta`, "
        "`partidos` usados, rasgos medios por partido (`ppda`, `altura_recuperacion`, "
        "`field_tilt`, `pases`) y `similares`: selecciones de su mismo grupo. Vacío si "
        "aún no se han calculado los estilos.",
        ["seleccion"],
        seleccion=_SELECCION,
        torneo=_TORNEO,
    ),
]
ESQUEMAS = {h["nombre"]: h["parametros"] for h in HERRAMIENTAS}


def validar(nombre, argumentos):
    """Argumentos listos para `Consultas`; `ValueError` si la llamada no vale.

    Es tolerante con lo que mandan los modelos locales: números como texto, una
    selección pedida por id, mayúsculas distintas en un `enum` y opcionales a nulo.
    """
    esquema = ESQUEMAS.get(nombre)
    if esquema is None:
        raise ValueError(
            f"No existe la herramienta `{nombre}`. Las que hay: {_lista(ESQUEMAS)}."
        )
    if not isinstance(argumentos, dict):
        raise ValueError(f"Los argumentos de `{nombre}` deben ser un objeto JSON.")
    propiedades = esquema["properties"]
    validos = {}
    for argumento, valor in argumentos.items():
        if argumento not in propiedades:
            raise ValueError(
                f"Sobra el argumento `{argumento}`: `{nombre}` solo admite "
                f"{_lista(propiedades)}."
            )
        if valor is not None:  # un opcional que el modelo deja vacío
            validos[argumento] = _valor(argumento, valor, propiedades[argumento])
    for argumento in esquema["required"]:
        if argumento not in validos:
            raise ValueError(f"Falta el argumento `{argumento}` de `{nombre}`.")
    return validos


def ejecutar(consultas, nombre, argumentos):
    """Lanza una llamada ya validada, con el tope de filas de `eventos`."""
    if "torneo" in argumentos:  # en Gold es el `origen` del partido
        argumentos = {**argumentos}
        argumentos["origen"] = argumentos.pop("torneo")
    if nombre == "eventos":
        limite = min(argumentos.get("limite", MAX_EVENTOS), MAX_EVENTOS)
        argumentos = {**argumentos, "limite": limite}
    if nombre in (
        "xt_jugadores",
        "estadisticas_jugadores",
        "goles_y_ocasiones",
        "rivales_superados",
        "presion",
    ):
        limite = min(argumentos.get("limite", MAX_JUGADORES), MAX_JUGADORES)
        argumentos = {**argumentos, "limite": limite}
    return getattr(consultas, nombre)(**argumentos)


def _valor(argumento, valor, esquema):
    """`valor` convertido al tipo de `esquema`."""
    # `bool` es subclase de `int`: hay que descartarlo antes.
    es_booleano = isinstance(valor, bool)
    if esquema["type"] == "integer":
        if isinstance(valor, str) and valor.strip().isdecimal():
            valor = int(valor)
        if es_booleano or not isinstance(valor, int):
            raise ValueError(
                f"`{argumento}` debe ser un número entero, no {valor!r}. "
                f"{esquema['description']}"
            )
        if valor < esquema["minimum"]:
            raise ValueError(
                f"`{argumento}` debe ser {esquema['minimum']} o más, no {valor}."
            )
        if "maximum" in esquema and valor > esquema["maximum"]:
            raise ValueError(
                f"`{argumento}` debe ser {esquema['maximum']} o menos, no {valor}."
            )
        return valor
    if es_booleano or not isinstance(valor, (str, int)):
        raise ValueError(f"`{argumento}` debe ser un texto, no {valor!r}.")
    valor = str(valor)
    if "enum" in esquema:
        for admitido in esquema["enum"]:
            if admitido.casefold() == valor.strip().casefold():
                return admitido
        raise ValueError(
            f"`{argumento}` no admite {valor!r}. Valores válidos: "
            f"{_lista(esquema['enum'])}."
        )
    return valor


def _lista(nombres):
    return ", ".join(f"`{nombre}`" for nombre in nombres)
