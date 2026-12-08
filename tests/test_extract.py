from datetime import date

import pandas as pd
import pytest

from summit_window.extract import tabla_diaria, tabla_horaria

# Recorte de una respuesta real de Open-Meteo para el Fitz Roy
PRONOSTICO = {
    "hourly": {
        "time": ["2026-12-07T00:00", "2026-12-07T01:00"],
        "temperature_2m": [-6.0, -6.9],
        "wind_speed_10m": [4.3, 4.4],
        "wind_gusts_10m": [20.2, 18.0],
        "snowfall": [0.0, 0.2],
        "visibility": [400.0, 260.0],
        "freezing_level_height": [2170.0, 2240.0],
    },
    "daily": {
        "time": ["2026-12-07"],
        "sunrise": ["2026-12-07T05:41"],
        "sunset": ["2026-12-07T21:46"],
        "daylight_duration": [57866.38],
    },
}


def test_tabla_horaria_tiene_una_fila_por_hora():
    tabla = tabla_horaria(PRONOSTICO, "Fitz Roy")

    assert list(tabla.columns) == [
        "cerro", "fecha_hora", "temperatura", "viento", "rafagas", "nevada", "visibilidad", "isoterma_0",
    ]
    assert len(tabla) == 2
    assert (tabla["cerro"] == "Fitz Roy").all()
    assert tabla.loc[1, "fecha_hora"] == pd.Timestamp("2026-12-07 01:00")
    assert tabla.loc[1, "rafagas"] == 18.0


def test_tabla_diaria_pasa_las_horas_de_luz_a_horas():
    tabla = tabla_diaria(PRONOSTICO, "Fitz Roy")

    assert list(tabla.columns) == ["cerro", "fecha", "amanecer", "atardecer", "horas_de_luz"]
    assert tabla.loc[0, "fecha"] == date(2026, 12, 7)
    assert tabla.loc[0, "amanecer"] == pd.Timestamp("2026-12-07 05:41")
    assert tabla.loc[0, "horas_de_luz"] == pytest.approx(16.07)
