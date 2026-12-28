"""Modo directo (ADR 0015): lee un partido en juego de API-Football y lo graba en Gold.

    python scripts/directo.py --fixture 1208397
    python scripts/directo.py --buscar "Barcelona"      # gasta 1 petición en fixtures?live=all

Pregunta cada 80 s (`--cada`, mínimo 60), cada 5 min en el descanso, y para en FT, AET o PEN.
Cuenta las peticiones del día en `data/directo/cupo-<fecha UTC>.json` y para al llegar a
`API_FOOTBALL_MAX_DIA` (por defecto 95). Con `--avisos` manda cada alerta a Telegram
(`TELEGRAM_BOT_TOKEN` y `TELEGRAM_CHAT_ID`) y, después, la explicación verificada. Necesita `API_FOOTBALL_KEY` y la base de datos
(`PIZARRA_DB_URL_ESCRITURA`, o `PIZARRA_DB_URL`) en el entorno o en `.env`.
"""

import argparse
import os
import sys
import time
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from sqlalchemy import create_engine  # noqa: E402

from pizarra.avisos import desde_entorno  # noqa: E402
from pizarra.gold import modelo  # noqa: E402
from pizarra.ingesta import directo  # noqa: E402


def _ahora():
    return datetime.utcnow()


def _variable(nombre):
    """Una variable del entorno o, si no está, de `.env` en la raíz."""
    if os.environ.get(nombre):
        return os.environ[nombre]
    env = RAIZ / ".env"
    if env.exists():
        for linea in env.read_text(encoding="utf-8-sig").splitlines():
            clave, _, valor = linea.partition("=")
            if clave.strip() == nombre:
                return valor.strip().strip('"').strip("'")
    return None


def _explicador(consultas):
    """Un `Explicador` con el Analista local, o `None` si el modelo no está disponible."""
    from dataclasses import asdict

    from pizarra.agentes.analista import Analista
    from pizarra.agentes.llm import crear_llm
    from pizarra.api.proactivo import Explicador

    try:
        llm = crear_llm()
    except Exception as error:  # noqa: BLE001
        print(f"Sin Analista ({type(error).__name__}): los avisos irán sin explicación.")
        return None

    def explicar(partido_id, alerta):
        respuesta = asdict(Analista(llm, consultas).explicar(alerta, partido_id))
        return respuesta if respuesta["verificada"] else None

    return Explicador(explicar)


def _iniciar_avisos(engine, fixture, avisos, base):
    """Arranca en un hilo la vigilancia que manda las alertas a Telegram (T2904)."""
    import threading

    from pizarra.agentes.observador import Observador
    from pizarra.avisos import vigilar
    from pizarra.consultas import Consultas
    from pizarra.ingesta.pipeline import leer_eventos_silver
    from pizarra.replay.fuente import FuenteDirecto

    consultas = Consultas(engine)
    partido_id = directo.partido_id_de(fixture)

    def leer_eventos():
        try:
            return leer_eventos_silver(base, partido_id)
        except FileNotFoundError:  # aún no se ha grabado la primera lectura
            return None

    def leer_estado():
        try:
            return consultas.estado_directo(partido_id)
        except ValueError:
            return {"estado": "NS", "minuto": None}

    def leer_estadisticas():
        try:
            return consultas.ultima_lectura_directo(partido_id)
        except ValueError:
            return None

    def marcador():
        for fila in consultas.partidos_directo():
            if fila["id"] == partido_id:
                return (
                    f"{fila['local']} {fila['goles_local']}-{fila['goles_visitante']} "
                    f"{fila['visitante']}"
                )
        return None

    fuente = FuenteDirecto(leer_eventos, leer_estado, leer_estadisticas)

    def correr():
        try:
            vigilar(
                fuente.entregas(), Observador(), avisos, partido_id, marcador,
                _explicador(consultas), espera_final=300,
            )
        except Exception as error:  # noqa: BLE001  (los avisos no paran el directo)
            print(f"Los avisos se han parado ({type(error).__name__}).")

    hilo = threading.Thread(target=correr, daemon=True)
    hilo.start()
    return hilo


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    grupo = parser.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--fixture", type=int, help="id de partido de API-Football")
    grupo.add_argument("--buscar", help="equipo de un partido que se juega ahora (1 petición)")
    parser.add_argument("--cada", type=int, default=directo.CADA_POR_DEFECTO,
                        help="segundos entre lecturas en juego (mínimo 60)")
    parser.add_argument("--avisos", action="store_true",
                        help="manda cada alerta a Telegram (TELEGRAM_BOT_TOKEN y TELEGRAM_CHAT_ID)")
    args = parser.parse_args(argv)

    avisos = None
    if args.avisos:
        avisos = desde_entorno(_variable)
        if avisos is None:
            sys.exit("--avisos necesita TELEGRAM_BOT_TOKEN y TELEGRAM_CHAT_ID en el entorno o en .env.")

    try:
        directo.clave(RAIZ)
    except directo.ErrorClave as error:
        sys.exit(f"{error} El modo directo no arranca sin ella; el resto de TacticFox no cambia.")
    url = _variable("PIZARRA_DB_URL_ESCRITURA") or _variable("PIZARRA_DB_URL")
    if not url:
        sys.exit("Falta PIZARRA_DB_URL_ESCRITURA (o PIZARRA_DB_URL) en el entorno o en .env.")
    maximo = int(_variable("API_FOOTBALL_MAX_DIA") or directo.MAX_DIA_POR_DEFECTO)
    base = RAIZ / "data"

    engine = modelo.preparar_engine(create_engine(url))
    modelo.crear_tablas(engine)
    try:
        fixture = args.fixture
        if fixture is None:
            fixture = directo.buscar_partido(args.buscar, directo.pedir, directo.Cupo(base, _ahora, maximo))
            print(f"Partido elegido: {fixture}")
        hilo = _iniciar_avisos(engine, fixture, avisos, base) if avisos else None
        resumen = directo.bucle(
            engine, base, fixture, pedir=directo.pedir, dormir=time.sleep, ahora=_ahora,
            cada=args.cada, max_dia=maximo,
        )
        if hilo is not None:
            hilo.join(timeout=360)  # deja que salgan los últimos avisos y explicaciones
    except (directo.ErrorBusqueda, directo.ErrorApi, directo.ErrorRed) as error:
        sys.exit(str(error))
    except KeyboardInterrupt:
        sys.exit("Interrumpido.")
    print(
        f"Terminado ({resumen.motivo}): {resumen.peticiones} peticiones, "
        f"{resumen.lecturas} lecturas grabadas, {resumen.fallos} fallos de red."
    )


if __name__ == "__main__":
    main()
