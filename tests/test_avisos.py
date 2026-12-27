"""Avisos por Telegram (T2904, ADR 0015) con un cliente HTTP falso: sin red."""

from pizarra.agentes.observador import Alerta
from pizarra.avisos import Avisos, desde_entorno, limpiar, texto_alerta, vigilar


class Respuesta:
    def __init__(self, identificador):
        self._identificador = identificador

    def raise_for_status(self):
        pass

    def json(self):
        return {"ok": True, "result": {"message_id": self._identificador}}


class ClienteFalso:
    def __init__(self, falla=False):
        self.llamadas = []
        self.falla = falla

    def post(self, url, json=None, timeout=None):
        self.llamadas.append((url, json))
        if self.falla:
            raise RuntimeError(f"fallo en {url}")  # el texto lleva la URL, con el token
        return Respuesta(100 + len(self.llamadas))


def _alerta(descripcion="Racha de 3 tiros del Barça"):
    return Alerta(34, 0, "racha_tiros_directo", "Barça", descripcion, {"tiros": 3}, periodo=1)


def test_formato_del_mensaje_marcador_minuto_y_descripcion():
    cliente = ClienteFalso()
    Avisos("TOKEN", "42", cliente).alerta(_alerta(), "Barça 1-0 Madrid")
    [(url, carga)] = cliente.llamadas
    assert url == "https://api.telegram.org/botTOKEN/sendMessage"
    assert carga["chat_id"] == "42"
    assert carga["text"] == "Barça 1-0 Madrid · min 34\nRacha de 3 tiros del Barça"
    assert "parse_mode" not in carga
    assert "reply_to_message_id" not in carga


def test_texto_de_los_datos_va_limpio_y_como_texto_plano():
    sucio = "<b>gol</b>\x00\x1b[31m [enlace](http://x)\u202e" + "a" * 5000
    texto = limpiar(sucio)
    assert "\x00" not in texto and "\x1b" not in texto and "\u202e" not in texto
    assert len(texto) <= 4096
    assert texto.startswith("<b>gol</b>")  # no se interpreta: sin parse_mode no hace falta quitarlo
    assert texto_alerta(_alerta("línea\x07 uno"), None) == "min 34\nlínea  uno"


def test_la_explicacion_verificada_responde_al_mismo_mensaje():
    cliente = ClienteFalso()
    avisos = Avisos("T", "1", cliente)
    avisos.alerta(_alerta(), "A 0-0 B")
    avisos.explicacion(_alerta(), {"texto": "Dominó por la banda.", "verificada": True})
    aviso, explicacion = cliente.llamadas
    assert explicacion[1]["reply_to_message_id"] == 101
    assert explicacion[1]["text"] == "Dominó por la banda."


def test_una_explicacion_sin_verificar_no_se_manda():
    cliente = ClienteFalso()
    avisos = Avisos("T", "1", cliente)
    avisos.alerta(_alerta(), None)
    assert avisos.explicacion(_alerta(), {"texto": "Inventada", "verificada": False}) is None
    assert len(cliente.llamadas) == 1


def test_si_telegram_falla_no_rompe_nada_ni_registra_el_token(caplog):
    avisos = Avisos("SECRETO", "1", ClienteFalso(falla=True))
    assert avisos.alerta(_alerta(), "A 0-0 B") is None
    assert avisos.explicacion(_alerta(), {"texto": "Algo", "verificada": True}) is None
    assert "SECRETO" not in caplog.text


def test_sin_variables_no_hay_avisos():
    assert desde_entorno({}.get) is None
    assert desde_entorno({"TELEGRAM_BOT_TOKEN": "t"}.get) is None
    assert isinstance(desde_entorno({"TELEGRAM_BOT_TOKEN": "t", "TELEGRAM_CHAT_ID": "c"}.get), Avisos)


class ObservadorFalso:
    def procesar(self, evento):
        return [_alerta()] if evento["id"] == "e2" else []

    def procesar_estadisticas(self, instantanea):
        return []


class ExplicadorFalso:
    def __init__(self):
        self.pedidas = []

    def pedir(self, partido_id, alerta):
        self.pedidas.append(alerta)

    def lista(self, partido_id, alerta):
        return {"texto": "Explicación", "verificada": True}


def test_vigilar_avisa_de_la_alerta_y_luego_responde_con_la_explicacion():
    cliente = ClienteFalso()
    entregas = [("evento", {"id": "e1"}), ("evento", {"id": "e2"}), ("estado", {"estado": "FT"})]
    vistas = vigilar(
        entregas, ObservadorFalso(), Avisos("T", "1", cliente), 7,
        marcador=lambda: "A 1-0 B", explicador=ExplicadorFalso(),
    )
    assert vistas == 1
    assert [c[1]["text"] for c in cliente.llamadas] == [
        "A 1-0 B · min 34\nRacha de 3 tiros del Barça",
        "Explicación",
    ]
    assert cliente.llamadas[1][1]["reply_to_message_id"] == 101
