from datetime import date

import pytest
import requests

from summit_window import extract
from summit_window.extract import ApiNoDisponible, consultar_pronostico
from summit_window.retry import reintentar


@pytest.fixture(autouse=True)
def sin_esperas(monkeypatch):
    monkeypatch.setattr("summit_window.retry.time.sleep", lambda segundos: None)


class RespuestaFalsa:
    def __init__(self, status_code, cuerpo=None):
        self.status_code = status_code
        self.cuerpo = cuerpo or {}

    def json(self):
        return self.cuerpo

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"Error {self.status_code}")


def simular_respuestas(monkeypatch, respuestas):
    llamadas = []

    def get_falso(*args, **kwargs):
        llamadas.append(kwargs)
        return respuestas[len(llamadas) - 1]

    monkeypatch.setattr(extract.requests, "get", get_falso)
    return llamadas


def test_reintentar_devuelve_el_resultado_cuando_un_reintento_funciona():
    intentos = []

    @reintentar((ConnectionError,), intentos=3)
    def inestable():
        intentos.append(1)
        if len(intentos) < 3:
            raise ConnectionError("sin conexión")
        return "ok"

    assert inestable() == "ok"
    assert len(intentos) == 3


def test_reintentar_relanza_el_error_al_agotar_los_intentos():
    @reintentar((ConnectionError,), intentos=2)
    def siempre_falla():
        raise ConnectionError("sin conexión")

    with pytest.raises(ConnectionError):
        siempre_falla()


def test_consulta_reintenta_si_la_api_responde_500(monkeypatch):
    llamadas = simular_respuestas(monkeypatch, [RespuestaFalsa(500), RespuestaFalsa(200, {"hourly": {}})])

    assert consultar_pronostico(-32.65, -70.01, date(2026, 12, 7), date(2026, 12, 7)) == {"hourly": {}}
    assert len(llamadas) == 2


def test_consulta_falla_al_toque_si_los_parametros_son_invalidos(monkeypatch):
    llamadas = simular_respuestas(monkeypatch, [RespuestaFalsa(400, {"reason": "Latitude must be in range"})])

    with pytest.raises(ValueError, match="Latitude"):
        consultar_pronostico(200, 0, date(2026, 12, 7), date(2026, 12, 7))
    assert len(llamadas) == 1


def test_consulta_se_rinde_si_la_api_sigue_caida(monkeypatch):
    simular_respuestas(monkeypatch, [RespuestaFalsa(503)] * 3)

    with pytest.raises(ApiNoDisponible):
        consultar_pronostico(-32.65, -70.01, date(2026, 12, 7), date(2026, 12, 7))
