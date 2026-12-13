import json
from sqlalchemy import create_engine, text
from pizarra.gold import modelo
from pizarra.ingesta.gold import cargar_partido
from pizarra.ingesta.silver import (alineacion_silver, cambio_tactico_silver,
                                    eventos_silver, partido_silver)
from pizarra.metricas.calcular import calcular_metricas_partido, cargar_metricas

F = "tests/fixtures/"
j = json.load(open(F + "eventos_3943043.json", encoding="utf-8"))
s = (eventos_silver(j), alineacion_silver(j), cambio_tactico_silver(j))
e = create_engine("sqlite://")
modelo.crear_tablas(e)
p = partido_silver(json.load(open(F + "partidos_55_282.json", encoding="utf-8")), 3943043)
cargar_partido(e, p, *s)
cargar_metricas(e, 3943043, *calcular_metricas_partido(*s))
with e.connect() as c:
    for q in [
        "select s.nombre, x.xt, x.acciones from xt_seleccion x join seleccion s on s.id=x.seleccion_id",
        "select j.nombre, x.xt, x.acciones from xt_jugador x join jugador j on j.id=x.jugador_id order by x.xt desc limit 4",
        "select count(*) from xt_jugador",
        "select count(*) from estilo_seleccion",
    ]:
        print(c.execute(text(q)).fetchall())
