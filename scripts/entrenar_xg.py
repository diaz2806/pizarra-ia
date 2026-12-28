"""Entrena y evalúa el modelo de xG propio (ADR 0017).

Descarga a Bronze los tiros de los torneos de entrenamiento (Mundial 2022, Copa América
2024, Copa África 2023 y Bundesliga 2023/24; ningún tiro de la Euro 2024) y la Euro 2024
para evaluar. Escribe `modelos/xg.joblib`, `modelos/xg.json`, `docs/img/xg-calibracion.png`
y `docs/xg-propio.md`.

Necesita red la primera vez (StatsBomb Open Data); con `--sin-descarga` usa solo lo que
ya hay en `data/bronze/`.

Uso: python scripts/entrenar_xg.py
     python scripts/entrenar_xg.py --base data --sin-descarga
"""

import argparse
import json
import sys
import warnings
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))  # para importar `pizarra` al lanzarlo como script

# statsbombpy avisa en cada descarga de que usa los datos abiertos: es lo que queremos.
warnings.filterwarnings("ignore", message="credentials were not supplied")

import pandas as pd  # noqa: E402

from pizarra.ingesta.bronze import (  # noqa: E402
    COMPETICION,
    TEMPORADA,
    descargar_partido,
    descargar_partidos,
    ruta_bronze,
)
from pizarra.ingesta.esquemas import TIPOS_SIN_POSICION  # noqa: E402
from pizarra.ingesta.silver import eventos_silver  # noqa: E402
from pizarra.metricas.xg import (  # noqa: E402
    COMPETICIONES_ENTRENAMIENTO,
    RUTA_MODELO,
    entrenar_xg,
    evaluar_xg,
    guardar_modelo,
    tiros_etiquetados,
)


def con_posicion(eventos):
    """Los eventos sin los que no traen la posición que el esquema de Silver exige.

    En algunos torneos de entrenamiento (la Copa África 2023, por ejemplo) StatsBomb deja
    algún evento de portero sin `location`. Para la Euro y la Copa América eso es un error
    de datos y el pipeline lo para, pero aquí solo se quieren los tiros (que siempre traen
    posición) y el pase anterior: basta con quitar esos eventos sueltos.
    Devuelve `(eventos, cuántos se han quitado)`.
    """
    # Bronze los guarda como los da statsbombpy con fmt="dict" ({id: evento}).
    lista = eventos.values() if isinstance(eventos, dict) else eventos

    def vale(evento):
        tipo = evento["type"]["name"].removesuffix("*")
        return bool(evento.get("location")) or tipo in TIPOS_SIN_POSICION

    buenos = [evento for evento in lista if vale(evento)]
    return buenos, len(eventos) - len(buenos)


def tiros_de_competicion(base, comp, temporada, descargar=True):
    """Tiros etiquetados de todos los partidos de una competición, desde Bronze."""
    if descargar:
        ids = descargar_partidos(base, comp, temporada)
    else:
        ruta = ruta_bronze(base, "partidos", f"{comp}_{temporada}")
        partidos = json.loads(ruta.read_text(encoding="utf-8"))
        ids = sorted(p["match_id"] for p in partidos.values())
    tiros = []
    for match_id in ids:
        if descargar:
            descargar_partido(base, match_id, tipos=("eventos",))  # el xG no usa 360
        ruta = ruta_bronze(base, "eventos", match_id)
        if not ruta.exists():
            continue
        crudo, descartados = con_posicion(json.loads(ruta.read_text(encoding="utf-8")))
        if descartados:
            print(f"  partido {match_id}: {descartados} eventos sin posición, fuera")
        eventos = eventos_silver(crudo)
        tiros.append(tiros_etiquetados(eventos, match_id))
    return pd.concat(tiros, ignore_index=True) if tiros else pd.DataFrame()


def grafico_calibracion(evaluacion, ruta):
    """PNG con la calibración del modelo propio sobre la Euro 2024."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    tramos = pd.DataFrame(evaluacion["calibracion"])
    figura, eje = plt.subplots(figsize=(5, 5))
    eje.plot([0, 1], [0, 1], "--", color="gray", label="calibración perfecta")
    eje.plot(tramos["predicho"], tramos["real"], "o-", color="#d9531e", label="xG propio")
    eje.set_xlabel("xG propio medio del tramo")
    eje.set_ylabel("Frecuencia real de gol")
    eje.set_title("Calibración del xG propio en la Euro 2024")
    eje.legend()
    figura.tight_layout()
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    figura.savefig(ruta, dpi=120)
    plt.close(figura)
    return ruta


def _fila(nombre, cifras):
    return f"| {nombre} | {cifras['log_loss']:.4f} | {cifras['brier']:.4f} | {cifras['auc']:.3f} |"


def informe_markdown(informe, evaluacion, fecha=None):
    """`docs/xg-propio.md`: datos, modelo elegido, métricas y xG por partido."""
    fecha = fecha or date.today().isoformat()
    candidatos = "\n".join(
        f"| {nombre} | {c['log_loss']:.4f} | {c['brier']:.4f} |"
        for nombre, c in informe["candidatos"].items()
    )
    partidos = evaluacion["por_partido"]
    filas = "\n".join(
        f"| {int(f.partido)} | {f.goles:.0f} | {f.xg_propio:.2f} | {f.xg_statsbomb:.2f} |"
        for f in partidos.itertuples()
    )
    torneos = ", ".join(f"{n} ({c}/{t})" for n, (c, t) in COMPETICIONES_ENTRENAMIENTO.items())
    return f"""# xG propio

Modelo de xG de TacticFox (ADR 0017), generado por `scripts/entrenar_xg.py` el {fecha}.
No lo edites a mano. Datos: StatsBomb Open Data (hay que citar a StatsBomb).

## Entrenamiento
- Torneos: {torneos}. Ningún tiro de la Euro 2024.
- {informe['tiros']} tiros de juego ({informe['goles']} goles) más {informe['penaltis']} penaltis,
  que valen la tasa de gol de los penaltis de entrenamiento: {informe['tasa_penalti']:.3f}.
- Variables: {', '.join(informe['variables'])} (definidas en el docstring de
  `pizarra/metricas/xg.py`). No usa el 360.
- Validación cruzada por partidos (`GroupKFold`, {informe['pliegues']} pliegues):

| Modelo | Log loss | Brier |
| --- | --- | --- |
{candidatos}

Se queda **{informe['modelo']}** (menor *log loss*).
Calibración isotónica: {'sí (mejoraba el Brier a ' + format(informe['brier_calibrado_cv'], '.4f') + ')' if informe['calibrado'] else 'no (no mejoraba el Brier)'}.

## Evaluación sobre la Euro 2024 ({evaluacion['tiros']} tiros)

| Modelo | Log loss | Brier | AUC |
| --- | --- | --- | --- |
{_fila('xG propio (todos los tiros)', evaluacion['propio'])}
{_fila('xG propio (tiros con xG de StatsBomb)', evaluacion['propio_mismos_tiros'])}
{_fila('xG de StatsBomb', evaluacion['statsbomb'])}

El xG propio es peor que el de StatsBomb, que usa la posición de los defensas;
la comparación se muestra tal cual.

![Calibración del xG propio](img/xg-calibracion.png)

## xG por partido

| Partido | Goles | xG propio | xG StatsBomb |
| --- | --- | --- | --- |
{filas}
"""


def main(argv=None):
    parser = argparse.ArgumentParser(description="Entrena y evalúa el xG propio.")
    parser.add_argument("--base", default="data", help="carpeta base de datos")
    parser.add_argument("--sin-descarga", action="store_true", help="usa solo lo que hay en Bronze")
    parser.add_argument("--modelo", default=RUTA_MODELO)
    parser.add_argument("--doc", default="docs/xg-propio.md")
    parser.add_argument("--grafico", default="docs/img/xg-calibracion.png")
    args = parser.parse_args(argv)
    descargar = not args.sin_descarga

    lotes = []
    for nombre, (comp, temporada) in COMPETICIONES_ENTRENAMIENTO.items():
        print(f"{nombre}: tiros…")
        lotes.append(tiros_de_competicion(args.base, comp, temporada, descargar))
    entrenamiento = pd.concat(lotes, ignore_index=True)
    # Los match_id no se repiten entre torneos, pero se comprueba que no hay Euro dentro.
    euro = tiros_de_competicion(args.base, COMPETICION, TEMPORADA, descargar)
    assert not set(entrenamiento["partido"]) & set(euro["partido"]), "tiros de la Euro al entrenar"

    modelo, informe = entrenar_xg(entrenamiento)
    informe["fecha"] = date.today().isoformat()
    informe["torneos"] = {n: list(c) for n, c in COMPETICIONES_ENTRENAMIENTO.items()}
    evaluacion = evaluar_xg(modelo, euro)
    informe["euro_2024"] = {k: evaluacion[k] for k in ("tiros", "propio", "statsbomb")}

    guardar_modelo(modelo, informe, args.modelo)
    grafico_calibracion(evaluacion, args.grafico)
    Path(args.doc).write_text(informe_markdown(informe, evaluacion), encoding="utf-8")
    print(f"Modelo en {args.modelo}; informe en {args.doc}")


if __name__ == "__main__":
    main()
