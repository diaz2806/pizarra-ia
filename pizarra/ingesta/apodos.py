"""Apodos de los jugadores («Lautaro Martínez», «Nico Williams», «Rodri»).

StatsBomb da en las alineaciones (`player_nickname`) el nombre por el que se conoce a cada
jugador. El pipeline no lo guardaba y la app se quedaba con el nombre completo o con un
apellido deducido, que falla con los nombres compuestos («Lautaro Javier Martínez» →
«Javier»). Se lee de la alineación de Bronze y se escribe en `gold.jugador.apodo`.
"""

import json
from pathlib import Path

from sqlalchemy import bindparam, update

from pizarra.gold import modelo
from pizarra.ingesta.bronze import ruta_bronze


def apodos_de_alineaciones(alineaciones):
    """`{jugador_id: apodo}` de una alineación de StatsBomb (lista o dict por equipo).

    Solo los jugadores con apodo: si StatsBomb no da ninguno, el nombre completo ya vale.
    """
    equipos = alineaciones.values() if isinstance(alineaciones, dict) else alineaciones
    return {
        int(jugador["player_id"]): jugador["player_nickname"].strip()
        for equipo in equipos
        for jugador in equipo.get("lineup") or []
        if (jugador.get("player_nickname") or "").strip()
    }


def guardar_apodos(engine, apodos):
    """Escribe los apodos en `gold.jugador`; devuelve cuántas filas ha cambiado."""
    if not apodos:
        return 0
    tabla = modelo.jugador
    consulta = (
        update(tabla)
        .where(tabla.c.id == bindparam("b_id"))
        .values(apodo=bindparam("b_apodo"))
    )
    filas = [{"b_id": id_, "b_apodo": apodo} for id_, apodo in apodos.items()]
    with modelo.preparar_engine(engine).begin() as conexion:
        resultado = conexion.execute(consulta, filas)
    return resultado.rowcount if resultado.rowcount is not None and resultado.rowcount >= 0 else len(filas)


def cargar_apodos_de_bronze(engine, base, match_id):
    """Los apodos de la alineación en Bronze de un partido, a Gold (0 si no hay fichero)."""
    ruta = ruta_bronze(base, "alineaciones", match_id)
    if not ruta.exists():
        return 0
    return guardar_apodos(engine, apodos_de_alineaciones(json.loads(ruta.read_text(encoding="utf-8"))))


def rellenar_todos(engine, base):
    """Todos los apodos de todas las alineaciones de Bronze; devuelve `(ficheros, apodos)`."""
    carpeta = Path(base) / "bronze" / "alineaciones"
    apodos = {}
    ficheros = 0
    for ruta in sorted(carpeta.glob("*.json")):
        apodos.update(apodos_de_alineaciones(json.loads(ruta.read_text(encoding="utf-8"))))
        ficheros += 1
    guardar_apodos(engine, apodos)
    return ficheros, len(apodos)
