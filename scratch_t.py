import json
import sys
from pathlib import Path

from sqlalchemy import create_engine, text

from pizarra.gold import modelo
from pizarra.ingesta.gold import cargar_partido
from pizarra.ingesta.silver import (
    alineacion_silver,
    cambio_tactico_silver,
    eventos_silver,
    partido_silver,
)
from pizarra.metricas.calcular import calcular_metricas_partido, cargar_metricas

F = Path("tests/fixtures")
ev = json.loads((F / "eventos_3943043.json").read_text(encoding="utf-8"))
s = (eventos_silver(ev), alineacion_silver(ev), cambio_tactico_silver(ev))
e = create_engine("sqlite://")
modelo.crear_tablas(e)
p = json.loads((F / "partidos_55_282.json").read_text(encoding="utf-8"))
cargar_partido(e, partido_silver(p, 3943043), *s)
cargar_metricas(e, 3943043, *calcular_metricas_partido(*s))
QS = [
    "SELECT s.nombre,t.tramo,t.pases_completados,t.tiros,ROUND(t.xg,2),ROUND(t.field_tilt,1) FROM metrica_tramo t JOIN seleccion s ON s.id=t.seleccion_id ORDER BY t.tramo,s.nombre",
    "SELECT s.nombre,c.periodo,c.minuto,c.formacion,count(*) FROM cambio_tactico c JOIN seleccion s ON s.id=c.seleccion_id GROUP BY 1,2,3,4",
    "SELECT s.nombre,m.formacion_inicial,m.ppda,m.altura_recuperacion FROM metrica_partido m JOIN seleccion s ON s.id=m.seleccion_id",
    "SELECT s.nombre,j.nombre,n.pases FROM red_pases_nodo n JOIN jugador j ON j.id=n.jugador_id JOIN seleccion s ON s.id=n.seleccion_id ORDER BY n.pases DESC LIMIT 8",
    "SELECT j1.nombre,j2.nombre,a.pases FROM red_pases_arista a JOIN jugador j1 ON j1.id=a.de_id JOIN jugador j2 ON j2.id=a.a_id ORDER BY a.pases DESC LIMIT 6",
]
extra = sys.argv[1:]
with e.connect() as c:
    for q in extra or QS:
        print(q)
        for r in c.execute(text(q)).fetchall():
            print("  ", tuple(r))
