import logging

import pandas as pd
import pytest

from summit_window.calidad import DatosInvalidos, validar


def horaria(**cambios):
    tabla = pd.DataFrame({
        "cerro": ["Lanín", "Lanín"],
        "fecha_hora": pd.to_datetime(["2026-12-07 00:00", "2026-12-07 01:00"]),
        "temperatura": [-5.0, -6.0],
        "viento": [10.0, 12.0],
        "rafagas": [30.0, 35.0],
        "nevada": [0.0, 0.2],
        "visibilidad": [20000.0, 18000.0],
        "isoterma_0": [2500.0, 2400.0],
    })
    for columna, valores in cambios.items():
        tabla[columna] = valores
    return tabla


def test_una_tabla_sana_pasa():
    validar(horaria(), "horaria")


def test_corta_si_falta_la_clave():
    with pytest.raises(DatosInvalidos, match="1 filas sin cerro o fecha_hora"):
        validar(horaria(cerro=["Lanín", None]), "horaria")


def test_corta_si_hay_horas_repetidas():
    repetida = pd.to_datetime(["2026-12-07 00:00", "2026-12-07 00:00"])

    with pytest.raises(DatosInvalidos, match="1 filas repetidas"):
        validar(horaria(fecha_hora=repetida), "horaria")


def test_corta_si_hay_valores_imposibles():
    with pytest.raises(DatosInvalidos, match="rafagas fuera de"):
        validar(horaria(rafagas=[30.0, -5.0]), "horaria")


def test_corta_si_la_tabla_esta_vacia():
    with pytest.raises(DatosInvalidos, match="vacía"):
        validar(horaria().iloc[0:0], "horaria")


def test_un_faltante_en_una_medicion_solo_avisa(caplog):
    with caplog.at_level(logging.WARNING):
        validar(horaria(visibilidad=[20000.0, None]), "horaria")

    assert "1 valores faltantes en visibilidad" in caplog.text


def test_horas_de_luz_de_mas_de_24_no_pasa():
    diaria = pd.DataFrame({
        "cerro": ["Lanín"],
        "fecha": [pd.Timestamp("2026-12-07").date()],
        "amanecer": pd.to_datetime(["2026-12-07 06:11"]),
        "atardecer": pd.to_datetime(["2026-12-07 21:03"]),
        "horas_de_luz": [25.0],
    })

    with pytest.raises(DatosInvalidos, match="horas_de_luz"):
        validar(diaria, "diaria")
