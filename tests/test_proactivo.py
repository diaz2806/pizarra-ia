"""El Explicador del Analista proactivo: cola, hilo, fallos y precalentado de alertas."""

import threading
from dataclasses import dataclass
from types import SimpleNamespace

from pizarra.agentes.observador import Alerta
from pizarra.api.proactivo import Explicador, buscar_explicacion, clave_alerta, precalentar_alertas
from pizarra.api.respuestas import Respuestas

PARTIDO = 3943043


def una_alerta(minuto=46, segundo=9, tipo="gol", seleccion="Spain"):
    return Alerta(minuto, segundo, tipo, seleccion, "descripción", {}, periodo=2)


def esperar(condicion, segundos=5):
    """Espera a que se cumpla `condicion` (el hilo trabaja aparte)."""
    fin = threading.Event()
    for _ in range(int(segundos * 100)):
        if condicion():
            return True
        fin.wait(0.01)
    return condicion()


def test_la_clave_identifica_minuto_segundo_tipo_y_seleccion():
    assert clave_alerta(una_alerta()) == "alerta 46-9 gol Spain p2"
    assert clave_alerta(una_alerta(seleccion="England")) != clave_alerta(una_alerta())
    assert clave_alerta(una_alerta(tipo="presion_alta")) != clave_alerta(una_alerta())


def test_lista_es_none_si_aun_no_se_ha_explicado():
    explicador = Explicador(lambda *_: {"texto": "x"}, en_hilo=False)

    assert explicador.lista(PARTIDO, una_alerta()) is None


def test_la_explicacion_es_por_partido():
    explicador = Explicador(lambda partido, alerta: {"partido": partido}, en_hilo=False)
    alerta = una_alerta()

    explicador.pedir(1, alerta)
    explicador.pedir(2, alerta)  # misma alerta en otro partido: es otra petición

    assert explicador.lista(1, alerta) == {"partido": 1}
    assert explicador.lista(2, alerta) == {"partido": 2}
    assert explicador.lista(3, alerta) is None


def test_con_hilo_explica_en_segundo_plano_y_de_una_en_una():
    llamadas = []
    activas = []

    def explicar(partido_id, alerta):
        activas.append(threading.current_thread())
        llamadas.append(alerta.minuto)
        return {"texto": f"minuto {alerta.minuto}"}

    explicador = Explicador(explicar)
    primera, segunda = una_alerta(minuto=10), una_alerta(minuto=20)

    explicador.pedir(PARTIDO, primera)
    explicador.pedir(PARTIDO, segunda)
    explicador.pedir(PARTIDO, primera)  # repetida: no se encola otra vez

    assert esperar(lambda: explicador.lista(PARTIDO, segunda) is not None)
    assert explicador.lista(PARTIDO, primera) == {"texto": "minuto 10"}
    assert explicador.lista(PARTIDO, segunda) == {"texto": "minuto 20"}
    assert llamadas == [10, 20]
    # Un único hilo, distinto del que pide.
    assert len(set(activas)) == 1
    assert activas[0] is not threading.current_thread()
    assert activas[0].daemon


def test_con_hilo_un_fallo_no_para_las_demas_y_se_puede_repetir():
    intentos = []

    def explicar(partido_id, alerta):
        intentos.append(alerta.minuto)
        if alerta.minuto == 10 and intentos.count(10) == 1:
            raise RuntimeError("el modelo no responde")
        return {"texto": f"minuto {alerta.minuto}"}

    explicador = Explicador(explicar)
    mala, buena = una_alerta(minuto=10), una_alerta(minuto=20)

    explicador.pedir(PARTIDO, mala)
    explicador.pedir(PARTIDO, buena)

    assert esperar(lambda: explicador.lista(PARTIDO, buena) is not None)
    assert explicador.lista(PARTIDO, mala) is None

    # Tras el fallo la alerta vuelve a poder pedirse (y el hilo sigue vivo o se reinicia).
    explicador.pedir(PARTIDO, mala)
    assert esperar(lambda: explicador.lista(PARTIDO, mala) is not None)
    assert explicador.lista(PARTIDO, mala) == {"texto": "minuto 10"}
    assert intentos.count(10) == 2


def test_sin_hilo_una_excepcion_se_traga_y_registra(caplog):
    def explicar(partido_id, alerta):
        raise ValueError("mal")

    explicador = Explicador(explicar, en_hilo=False)
    alerta = una_alerta()

    with caplog.at_level("ERROR"):
        explicador.pedir(PARTIDO, alerta)  # no propaga

    assert explicador.lista(PARTIDO, alerta) is None
    assert "No se ha podido explicar la alerta" in caplog.text


@dataclass
class RespuestaFalsa:
    texto: str
    verificada: bool
    modelo: str = "m"


class AnalistaFalso:
    modelo = "m"

    def __init__(self, verificadas):
        self.verificadas = verificadas  # minuto -> bool
        self.explicadas = []

    def explicar(self, alerta, partido_id):
        self.explicadas.append(alerta.minuto)
        return RespuestaFalsa(f"minuto {alerta.minuto}", self.verificadas[alerta.minuto])


def test_precalentar_solo_guarda_las_verificadas_y_lo_cuenta(tmp_path):
    analista = AnalistaFalso({10: True, 20: False})
    explicadas = Respuestas(tmp_path)
    alertas = [una_alerta(minuto=10), una_alerta(minuto=20)]
    mensajes = []

    hechas = precalentar_alertas(PARTIDO, analista, explicadas, alertas, mensajes.append)

    assert hechas == 1
    assert explicadas.buscar(PARTIDO, clave_alerta(alertas[0]), "m")["texto"] == "minuto 10"
    assert explicadas.buscar(PARTIDO, clave_alerta(alertas[1]), "m") is None
    assert mensajes == [
        "[1/2] verificada: alerta 10-9 gol Spain p2",
        "[2/2] sin verificar, no se guarda: alerta 20-9 gol Spain p2",
    ]


def test_precalentar_no_vuelve_a_explicar_lo_ya_guardado(tmp_path):
    analista = AnalistaFalso({10: True})
    explicadas = Respuestas(tmp_path)
    alertas = [una_alerta(minuto=10)]
    mensajes = []

    precalentar_alertas(PARTIDO, analista, explicadas, alertas, lambda _: None)
    hechas = precalentar_alertas(PARTIDO, analista, explicadas, alertas, mensajes.append)

    assert hechas == 1
    assert analista.explicadas == [10]
    assert mensajes == ["[1/1] ya explicada: alerta 10-9 gol Spain p2"]


def test_precalentar_sin_alertas_devuelve_cero(tmp_path):
    assert precalentar_alertas(PARTIDO, SimpleNamespace(modelo="m"), Respuestas(tmp_path), []) == 0


def test_la_misma_alerta_en_dos_partes_tiene_claves_distintas():
    # Revisión del 25/12: el 45:30 de la primera parte y el de la segunda compartían caché.
    primera = Alerta(45, 30, "gol", "Spain", "", {}, periodo=1)
    segunda = Alerta(45, 30, "gol", "Spain", "", {}, periodo=2)

    assert clave_alerta(primera) != clave_alerta(segunda)


def test_una_explicacion_guardada_sin_parte_se_sigue_encontrando(tmp_path):
    explicadas = Respuestas(tmp_path)
    vieja = Alerta(46, 9, "gol", "Spain", "", {})  # guardada antes de que hubiera parte
    explicadas.guardar(PARTIDO, clave_alerta(vieja), {"texto": "x", "verificada": True})

    assert buscar_explicacion(explicadas, PARTIDO, una_alerta(), None) is not None
