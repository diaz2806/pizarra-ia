"""Crítico: comprueba que cada cifra de un texto está en los hechos. Sin LLM.

Los hechos son respuestas de `pizarra.consultas` (`datos` y `fuente`). Se miran los
números, de qué selección son y su unidad si la lleva escrita; no se comprueba más
de a qué los atribuye el texto, ni
las cifras escritas con letras, ni se hacen sumas o recuentos sobre los datos.

Una cifra está respaldada si algún valor de `datos`, redondeado a sus decimales,
la da (5,675 respalda 5,7 y 6). Las formaciones (`4-2-3-1`) se comparan enteras.
«1.000» se lee como mil (o como decimal, si el valor de los datos los tiene), el
descuento «90+3'» pide un `minuto` 93 y el año de «Euro 2024» no es una cifra.
Una `fecha` o un `tramo` solo respaldan su texto entero («14 de julio de 2024»,
«75-90+»), nunca sus números sueltos; la `fase` no respalda nada.

No respaldan nada las listas de eventos incompletas (`fuente.truncado` o
`fuente.recortado`): un recuento hecho sobre ellas sería falso aunque cada número esté
en la lista. El id del partido que se pidió y el año que acompaña a un torneo
(«Mundial de 2022») tampoco son cifras.

Atribución, frase a frase: si la frase nombra una sola selección y la cifra solo está
en datos de otra, no está respaldada. Quedan fuera los marcadores («2-1») y los
momentos («46'», «minuto 46»), que son de las dos. Un dato del que no se sabe la
selección vale para cualquiera.

Unidad (ADR 0012): si a la cifra le sigue una magnitud («0 goles», «16 tiros»), solo la
respalda un dato de esa magnitud: un 0 de tarjetas rojas no respalda «0 goles».

Ámbito (ADR 0011): con `ambito={"periodo": 1 | 2}` la cifra debe valer para esa parte.
Respaldan una consulta con ese `periodo`, los tramos de la parte (los que cruzan el
descanso o son de la prórroga no cuentan) y los eventos de la parte. Las fuentes de todo
el partido no respaldan nada: la cifra va a `cifras_fuera_de_ambito`. Los minutos y los
nombres de tramo no se miran. No se comprueba el razonamiento, solo de dónde sale la cifra.
"""

import re
from dataclasses import dataclass, field
from decimal import Decimal
from typing import NamedTuple

# El guion y los tipográficos que un LLM puede escribir en su lugar.
GUION = "[-‐‑‒–—−]"
APOSTROFO = "['’′]"

# Una formación, un minuto del descuento, o un número con decimales (coma o punto),
# `%` o `'` de minuto.
CIFRA = re.compile(
    rf"(?P<formacion>(?<![\d.,])(?<!\d{GUION})\d(?:{GUION}\d){{2,4}}"
    rf"(?!{GUION}?\d|[.,]\d))"
    rf"|(?<![\d.,])(?P<descuento>(?:45|90|105|120){APOSTROFO}?\s?\+\s?\d{{1,2}})"
    rf"(?![.,]?\d){APOSTROFO}?"
    rf"|(?P<numero>\d+(?:[.,]\d+)?)(?:\s?%|{APOSTROFO})?"
)

# El año de un torneo («Euro 2024», «Mundial de 2022») no es un dato.
TORNEO = re.compile(
    r"\b(?:Euro(?:copa)?|Mundial|Copa\s+(?:del\s+Mundo|Am[eé]rica)|Champions)"
    r"(?:\s+de)?\s+(?:19|20)\d\d(?![.,]?\d)",
    re.IGNORECASE,
)
MILES = re.compile(r"[1-9]\d{0,2}\.\d{3}")
# «2-1» o «2 a 1», pero no «de 4 a 16».
MARCADOR = re.compile(
    rf"(?<![\d.,])(?<!\d{GUION})"
    rf"(?:\d{{1,2}}\s?{GUION}\s?\d{{1,2}}|(?<!\bde )\d{{1,2}}\sa\s\d{{1,2}})"
    rf"(?!{GUION}?\d|[.,]\d)"
)
FIN_DE_FRASE = re.compile(r"[.!?]+(?=\s|$)|\n")

# Cómo puede nombrar un texto a cada selección (nombre en Gold -> patrón).
SELECCIONES = {
    "Albania": r"albania|alban[eé]s(?:es|as?)?",
    "Austria": r"austria|austr[ií]ac[oa]s?",
    "Belgium": r"b[eé]lgica|belgas?|belgium",
    "Croatia": r"croacia|croatas?|croatia",
    "Czech Republic": r"rep[uú]blica checa|chequia|chec[oa]s?|czech republic",
    "Denmark": r"dinamarca|dan[eé]s(?:es|as?)?|denmark",
    "England": r"inglaterra|ingl[eé]s(?:es|as?)?|england",
    "France": r"francia|franc[eé]s(?:es|as?)?|france",
    "Georgia": r"georgia|georgian[oa]s?",
    "Germany": r"alemania|alem[aá]n(?:es|as?)?|germany",
    "Hungary": r"hungr[ií]a|h[uú]ngar[oa]s?|hungary",
    "Italy": r"italia|italian[oa]s?|italy",
    "Netherlands": (
        r"pa[ií]ses bajos|holanda|(?:neerland|holand)[eé]s(?:es|as?)?|netherlands"
    ),
    "Poland": r"polonia|polac[oa]s?|poland",
    "Portugal": r"portugal|portugu[eé]s(?:es|as?)?",
    "Romania": r"ruman[ií]a|ruman[oa]s?|romania",
    "Scotland": r"escocia|escoc[eé]s(?:es|as?)?|scotland",
    "Serbia": r"serbia|serbi[oa]s?",
    "Slovakia": r"eslovaquia|eslovac[oa]s?|slovakia",
    "Slovenia": r"eslovenia|esloven[oa]s?|slovenia",
    "Spain": r"españa|español(?:es|as?)?|spain",
    "Switzerland": r"suiz[oa]s?|switzerland",
    "Turkey": r"turqu[ií]a|turc[oa]s?|turkey",
    "Ukraine": r"ucrania|ucranian[oa]s?|ukraine",
}

# Claves cuyo texto contiene cifras. El resto del texto de los datos no respalda nada.
# `fecha` y `fase` no respaldan números sueltos: las 51 fechas del torneo cubrirían casi
# cualquier cifra de 1 a 31, y la `fase` de un partido subido es texto libre. Un tramo
# solo respalda su nombre entero escrito en el texto («45-60», «75-90+»).
TEXTOS_CON_CIFRAS = {"tramo", "fecha", "fase"}

# Claves cuyo valor no es de una selección, aunque esté en una fila suya.
DE_LAS_DOS = TEXTOS_CON_CIFRAS | {"periodo", "cambios_de_sistema_partido"}

# No se citan nunca, y son tantos valores distintos (eventos y posiciones medias de la
# red de pases) que respaldarían casi cualquier cifra inventada.
COORDENADAS = {"x", "y", "fin_x", "fin_y", "fin_z"}

# Claves que nunca se ven afectadas por el ámbito.
CLAVES_SIN_AMBITO = {"minuto", "tramo"}

# Unidad (ADR 0012): la palabra que sigue a la cifra («15 goles») y las claves de los
# datos que pueden respaldarla. El orden importa: «goles esperados» antes que «goles».
UNIDADES = [
    (r"goles\s+esperados", r"xg"),
    (r"gol(?:es)?", r"gol"),
    (r"tiros?", r"tiro"),
    (r"pases?", r"pase"),
    (r"c[oó]rners?|saques?\s+de\s+esquina", r"corner"),
    (r"tarjetas?", r"tarjeta"),
    (r"faltas?", r"falta"),
    (r"fueras?\s+de\s+juego", r"fuera"),
    (r"sustituciones|cambios?", r"sustitu|cambio"),
    (r"partidos?", r"partido"),
    (r"acciones", r"accion"),
]
CLAVES_SIN_UNIDAD = {None, "filas", "cifras"}
UNIDAD = re.compile(
    r"\s+(?:" + "|".join(f"(?P<u{i}>{u})" for i, (u, _) in enumerate(UNIDADES)) + r")\b",
    re.IGNORECASE,
)
TRAMO = re.compile(r"(\d+)-(\d+)")


class Dato(NamedTuple):
    """Un valor de los hechos que puede respaldar una cifra."""

    valor: object  # `Decimal`, o `str` en las formaciones
    fuente: dict
    seleccion: str | None  # nombre en Gold; `None` si no se sabe o es de las dos
    clave: str | None
    en_ambito: bool = True  # `False`: es de otra parte o de todo el partido


@dataclass
class Veredicto:
    """Resultado de revisar un texto. Las cifras van tal como están escritas."""

    ok: bool
    cifras_sin_respaldo: list  # de str
    cifras_respaldadas: list  # de {"cifra": str, "fuente": dict}
    cifras_fuera_de_ambito: list = field(default_factory=list)  # de str


def verificar(texto, hechos, partido_id=None, selecciones=None, ambito=None):
    """Revisa las cifras de `texto` contra `hechos`, la lista de respuestas usadas.

    `partido_id`, el partido por el que se preguntó: su id no cuenta como cifra.

    Una tabla completa (sin `truncado` ni `recortado`) respalda también su número de
    filas: «hubo 3 cambios de sistema» con las 3 filas de `cambios_tacticos`. Las
    listas de eventos sueltos no: contarlas es calcular, y eso no lo hace el modelo.

    `ambito`, si se pasa, es `{"periodo": 1}` o `{"periodo": 2}`: la cifra solo cuenta si
    la respalda algo de esa parte. Lo que solo está en otra parte o en una fuente de todo
    el partido va a `cifras_fuera_de_ambito` y `ok` es falso. Sin ámbito, nada cambia.

    `selecciones`, si se pasa, son los nombres en Gold de las selecciones que se pueden
    nombrar además de las que traen los datos (las del partido y las de la pregunta).
    Una selección que el texto nombra y no está en ninguno de los dos va a
    `cifras_sin_respaldo` como la escribe el texto («Alemania» en la final).
    """
    hechos = [h for h in hechos if not _eventos_incompletos(h)]
    nombres = _nombres_de_selecciones(hechos)
    numeros, formaciones = [], []  # de `Dato`
    tramos, fechas = {}, {}  # nombre de tramo o fecha ISO -> fuente
    for hecho in hechos:
        fuente = hecho["fuente"]
        pedida = nombres.get(fuente["filtros"].get("seleccion_id"))
        partes = _por_ambito(hecho, ambito)
        if _tabla_completa(hecho):
            todas = all(en for _, en in partes)
            numeros.append(
                Dato(Decimal(len(hecho["datos"])), fuente, pedida, "filas", todas)
            )
        valores = [
            (clave, valor, seleccion, en_ambito or clave in CLAVES_SIN_AMBITO)
            for datos, en_ambito in partes
            for clave, valor, seleccion in _valores(datos, nombres, pedida)
        ]
        for clave, valor, seleccion, en in valores:
            if isinstance(valor, (int, float)):
                decimal = Decimal(str(valor))
                if decimal.is_finite():  # un NaN no respalda nada
                    numeros.append(Dato(decimal, fuente, seleccion, clave, en))
            elif clave in ("formacion_inicial", "formacion"):
                formaciones.append(Dato(valor, fuente, seleccion, clave))
            elif clave == "tramo" and isinstance(valor, str):
                tramos.setdefault(valor, fuente)
            elif clave == "fecha" and isinstance(valor, str):
                fechas.setdefault(valor, fuente)

    torneos = [m.span() for m in TORNEO.finditer(texto)]
    nombres_de_tramo = _tramos_en_el_texto(texto, tramos) + _fechas_en_el_texto(
        texto, fechas
    )
    marcadores = [m.span() for m in MARCADOR.finditer(texto)]
    sin_respaldo, respaldadas, fuera_de_ambito = [], [], []
    for encontrada in CIFRA.finditer(texto):
        if _dentro(encontrada, torneos):
            continue
        cifra = encontrada.group()
        tramo = _dentro_de_tramo(encontrada, nombres_de_tramo)
        if tramo is not None:
            respaldadas.append({"cifra": cifra, "fuente": tramo})
            continue
        if partido_id is not None and encontrada["numero"] == str(partido_id):
            continue
        de_las_dos = False
        if encontrada["formacion"]:
            escrita = re.sub(GUION, "-", cifra)
            candidatos = [(0, d) for d in formaciones if d.valor == escrita]
        elif encontrada["descuento"]:
            minuto = sum(map(int, re.findall(r"\d+", encontrada["descuento"])))
            candidatos = [
                (0, d) for d in numeros if d.clave == "minuto" and d.valor == minuto
            ]
            de_las_dos = True
        else:
            candidatos = _candidatos(encontrada["numero"], numeros)
            candidatos = _por_unidad(texto, encontrada, candidatos)
            de_las_dos = _dentro(encontrada, marcadores) or (
                _es_momento(texto, encontrada)
                and any(d.clave == "minuto" for _, d in candidatos)
            )

        nombrada = None if de_las_dos else _unica_seleccion(texto, encontrada, nombres)
        if nombrada is not None:
            candidatos = [
                par for par in candidatos if par[1].seleccion in (None, nombrada)
            ]
        if not candidatos:
            sin_respaldo.append(cifra)
        elif not any(d.en_ambito for _, d in candidatos):
            fuera_de_ambito.append(cifra)
        else:
            candidatos = [par for par in candidatos if par[1].en_ambito]
            _, dato = min(candidatos, key=lambda par: par[0])
            respaldadas.append({"cifra": cifra, "fuente": dato.fuente})
    if selecciones is not None:
        sin_respaldo += _selecciones_ajenas(texto, hechos, nombres, selecciones)
    return Veredicto(
        not sin_respaldo and not fuera_de_ambito,
        sin_respaldo,
        respaldadas,
        fuera_de_ambito,
    )


def _por_ambito(hecho, ambito):
    """Pares (datos, en_ambito): el hecho entero, o sus filas si cada una tiene parte."""
    datos = hecho["datos"]
    if not ambito:
        return [(datos, True)]
    periodo = ambito["periodo"]
    base = _hecho_en_ambito(hecho["fuente"], periodo)
    if not isinstance(datos, list):
        return [(datos, base)]
    return [(fila, _fila_en_ambito(fila, base, periodo)) for fila in datos]


def _hecho_en_ambito(fuente, periodo):
    """Lista blanca: solo un hecho consultado con ese `periodo` vale entero. El resto
    (métricas, estadísticas de jugadores, xT…) es de todo el partido salvo que sus filas
    digan de qué parte son (tramo, `periodo` o minuto)."""
    filtros = fuente.get("filtros") or {}
    return filtros.get("periodo") == periodo


def _fila_en_ambito(fila, base, periodo):
    if not isinstance(fila, dict):
        return base
    if isinstance(fila.get("tramo"), str):
        return _parte_del_tramo(fila["tramo"]) == periodo
    if isinstance(fila.get("periodo"), int) and not isinstance(fila.get("periodo"), bool):
        return fila["periodo"] == periodo
    if "tipo" in fila and isinstance(fila.get("minuto"), int):
        # Una alerta no trae la parte: antes del 45 es de la primera y del 50 al 89 de
        # la segunda. El 45-49 (descuento o arranque) y desde el 90 no se saben.
        minuto = fila["minuto"]
        return (minuto < 45 and periodo == 1) or (50 <= minuto < 90 and periodo == 2)
    return base


def _parte_del_tramo(tramo):
    """1 o 2 según el tramo («30-45+» es de la 1, «45-60» de la 2); `None` si cruza el
    descanso o es de la prórroga."""
    encontrado = TRAMO.match(tramo)
    if not encontrado:
        return None
    inicio, fin = map(int, encontrado.groups())
    if fin <= 45:
        return 1
    if 45 <= inicio < 90:
        return 2
    return None


def selecciones_nombradas(texto):
    """Nombres en Gold de las selecciones que nombra `texto`, en inglés o en español."""
    return {
        nombre
        for nombre, patron in SELECCIONES.items()
        if re.search(rf"(?<!\w)(?:{patron})(?!\w)", texto, re.IGNORECASE)
    }


def _selecciones_ajenas(texto, hechos, nombres, selecciones):
    """Cómo escribe `texto` las selecciones que no están en los datos ni se permiten."""
    en_datos = set(nombres.values())
    for hecho in hechos:
        en_datos |= {
            valor
            for _, valor, _ in _valores(hecho["datos"], nombres, None)
            if isinstance(valor, str) and valor in SELECCIONES
        }
    ajenas = []
    for nombre in sorted(selecciones_nombradas(texto) - en_datos - set(selecciones)):
        patron = SELECCIONES[nombre]
        escrita = re.search(rf"(?<!\w)(?:{patron})(?!\w)", texto, re.IGNORECASE)
        ajenas.append(escrita.group())
    return ajenas


def _tabla_completa(hecho):
    """Una lista de filas de tabla con todas sus filas (no eventos sueltos)."""
    fuente, datos = hecho["fuente"], hecho["datos"]
    if fuente.get("truncado") or fuente.get("recortado"):
        return False
    return (
        isinstance(datos, list)
        and bool(datos)
        and all(isinstance(fila, dict) and "indice" not in fila for fila in datos)
    )


def _eventos_incompletos(hecho):
    """Una lista de eventos sueltos (filas con `indice`) a la que le faltan filas."""
    fuente = hecho["fuente"]
    if not (fuente.get("truncado") or fuente.get("recortado")):
        return False
    datos = hecho["datos"]
    return isinstance(datos, list) and any(
        isinstance(fila, dict) and "indice" in fila for fila in datos
    )


def _nombres_de_selecciones(hechos):
    """Id -> nombre de las selecciones que aparecen en los datos."""
    nombres = {}

    def recorrer(datos):
        if isinstance(datos, dict):
            for ident, nombre in (
                ("seleccion_id", "seleccion"),
                ("local_id", "local"),
                ("visitante_id", "visitante"),
            ):
                if ident in datos and isinstance(datos.get(nombre), str):
                    nombres[datos[ident]] = datos[nombre]
            datos = list(datos.values())
        if isinstance(datos, list):
            for elemento in datos:
                recorrer(elemento)

    for hecho in hechos:
        recorrer(hecho["datos"])
    return nombres


def _valores(datos, nombres, seleccion, clave=None):
    """Ternas (clave, valor, selección) de las hojas de `datos`, sin identificadores."""
    if isinstance(datos, dict):
        if "seleccion_id" in datos:
            seleccion = nombres.get(datos["seleccion_id"])
        if isinstance(datos.get("seleccion"), str):
            seleccion = datos["seleccion"]
        for nombre, valor in datos.items():
            if nombre in ("id", "indice") or nombre.endswith("_id"):
                continue
            if nombre in COORDENADAS or (nombre == "segundo" and "indice" in datos):
                continue
            propia = seleccion
            if nombre in ("goles_local", "goles_visitante"):
                propia = datos.get(nombre.removeprefix("goles_"))
            elif nombre in DE_LAS_DOS:
                propia = None
            yield from _valores(valor, nombres, propia, nombre)
    elif isinstance(datos, list):
        for elemento in datos:
            yield from _valores(elemento, nombres, seleccion, clave)
    elif datos is not None and not isinstance(datos, bool):
        yield clave, datos, seleccion


def _tramos_en_el_texto(texto, tramos):
    """Pares (span, fuente) de cada nombre de tramo de los datos escrito entero."""
    encontrados = []
    for nombre, fuente in tramos.items():
        partes = [re.escape(p) for p in re.split(GUION, nombre)]
        patron = (
            r"(?<![\d.,])" + rf"\s?{GUION}\s?".join(partes).replace(r"\+", rf"\+?{APOSTROFO}?")
            + rf"{APOSTROFO}?(?![\d.,]\d)"
        )
        encontrados += [(m.span(), fuente) for m in re.finditer(patron, texto)]
    return encontrados


MESES = ("enero febrero marzo abril mayo junio julio agosto septiembre octubre "
         "noviembre diciembre").split()


def _fechas_en_el_texto(texto, fechas):
    """Pares (span, fuente) de cada fecha de los datos escrita entera: «2024-07-14»,
    «14 de julio (de 2024)» o «14/07(/2024)». Sus números sueltos no respaldan nada."""
    encontrados = []
    for valor, fuente in fechas.items():
        partes = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", valor)
        if partes is None:
            continue
        anio, mes, dia = partes.groups()
        d, m = str(int(dia)), str(int(mes))
        patrones = [
            re.escape(valor),
            rf"\b0?{d}\s+de\s+{MESES[int(mes) - 1]}(?:\s+(?:de|del)\s+{anio})?\b",
            rf"\b0?{d}/0?{m}(?:/{anio})?\b",
        ]
        for patron in patrones:
            encontrados += [
                (x.span(), fuente) for x in re.finditer(patron, texto, re.IGNORECASE)
            ]
    return encontrados


def _dentro_de_tramo(encontrada, nombres_de_tramo):
    """La fuente del tramo en cuyo nombre está la cifra, o `None`."""
    inicio, fin = encontrada.span()
    for (desde, hasta), fuente in nombres_de_tramo:
        if desde <= inicio and fin <= hasta:
            return fuente
    return None


def _por_unidad(texto, encontrada, candidatos):
    """Si la cifra lleva unidad («15 goles»), solo valen los datos de esa magnitud.

    Las filas de una tabla completa («3 cambios de sistema» con sus 3 filas), los datos
    sin clave y las `cifras` de una ficha del RAG siguen valiendo: no se sabe qué cuentan.
    """
    unidad = UNIDAD.match(texto, encontrada.end())
    if unidad is None:
        return candidatos
    claves = next(c for i, (_, c) in enumerate(UNIDADES) if unidad[f"u{i}"])
    return [
        par
        for par in candidatos
        if par[1].clave in CLAVES_SIN_UNIDAD or re.search(claves, par[1].clave)
    ]


def _candidatos(numero, numeros):
    """Pares (distancia, dato) de los valores que dan `numero` al redondear."""
    cercanos = _cercanos(Decimal(numero.replace(",", ".")), numeros)
    if MILES.fullmatch(numero):
        # «1.000» es mil; como decimal solo vale contra un valor que los tenga (5.675).
        cercanos = [par for par in cercanos if par[1].valor % 1]
        cercanos += _cercanos(Decimal(numero.replace(".", "")), numeros)
    return cercanos


def _cercanos(cifra, numeros):
    # Media unidad del último decimal escrito: 0,05 para «5,7».
    margen = Decimal(5).scaleb(cifra.as_tuple().exponent - 1)
    return [
        (abs(dato.valor - cifra), dato)
        for dato in numeros
        if abs(dato.valor - cifra) <= margen
    ]


def _dentro(encontrada, intervalos):
    return any(inicio <= encontrada.start() < fin for inicio, fin in intervalos)


def _es_momento(texto, encontrada):
    """La cifra está escrita como un minuto: «46'», «minuto 46» o «46 minutos»."""
    antes, despues = texto[: encontrada.start()], texto[encontrada.end() :]
    return bool(
        re.search(rf"{APOSTROFO}$", encontrada.group())
        or re.search(r"\b(?:minuto|min\.)\s*$", antes, re.IGNORECASE)
        or re.match(r"\s*minutos?\b", despues, re.IGNORECASE)
    )


def _unica_seleccion(texto, encontrada, nombres):
    """La selección que nombra la frase de la cifra, si nombra solo una."""
    inicio, fin = 0, len(texto)
    for corte in FIN_DE_FRASE.finditer(texto):
        if corte.end() <= encontrada.start():
            inicio = corte.end()
        elif corte.start() >= encontrada.end():
            fin = corte.start()
            break
    frase = texto[inicio:fin]
    # Los nombres que traen los datos y no están en la tabla se buscan tal cual.
    patrones = {nombre: re.escape(nombre) for nombre in nombres.values()} | SELECCIONES
    nombradas = [
        nombre
        for nombre, patron in patrones.items()
        if re.search(rf"\b(?:{patron})\b", frase, re.IGNORECASE)
    ]
    return nombradas[0] if len(nombradas) == 1 else None
