from tests.test_estatico import *  # noqa: F401,F403


def test_tamano(exportado):
    destino, manifiesto = exportado
    for ruta, tam in sorted(manifiesto["ficheros"].items(), key=lambda x: -x[1]):
        print(tam, ruta)
    print("TOTAL", manifiesto["tamano_total"], len(manifiesto["ficheros"]))
