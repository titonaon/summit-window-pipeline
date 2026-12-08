"""Extracción del pronóstico de montaña desde Open-Meteo."""

from datetime import date
from typing import Any

import pandas as pd
import requests

URL_PRONOSTICO = "https://api.open-meteo.com/v1/forecast"
ZONA_HORARIA = "America/Argentina/Buenos_Aires"

VARIABLES_HORARIAS = {
    "temperature_2m": "temperatura",
    "wind_speed_10m": "viento",
    "wind_gusts_10m": "rafagas",
    "snowfall": "nevada",
    "visibility": "visibilidad",
    "freezing_level_height": "isoterma_0",
}

VARIABLES_DIARIAS = {
    "sunrise": "amanecer",
    "sunset": "atardecer",
    "daylight_duration": "horas_de_luz",
}


def consultar_pronostico(latitud: float, longitud: float, desde: date, hasta: date) -> dict[str, Any]:
    """Pide a Open-Meteo los datos horarios y diarios de un punto entre dos fechas."""
    parametros = {
        "latitude": latitud,
        "longitude": longitud,
        "hourly": ",".join(VARIABLES_HORARIAS),
        "daily": ",".join(VARIABLES_DIARIAS),
        # Pido hora argentina para que los días de la tabla diaria coincidan con las horas de la horaria
        "timezone": ZONA_HORARIA,
        "start_date": desde.isoformat(),
        "end_date": hasta.isoformat(),
    }
    respuesta = requests.get(URL_PRONOSTICO, params=parametros, timeout=30)
    respuesta.raise_for_status()
    return respuesta.json()


def tabla_horaria(pronostico: dict[str, Any], cerro: str) -> pd.DataFrame:
    """Una fila por hora con las variables de clima del cerro."""
    tabla = pd.DataFrame(pronostico["hourly"]).rename(columns={"time": "fecha_hora", **VARIABLES_HORARIAS})
    tabla["fecha_hora"] = pd.to_datetime(tabla["fecha_hora"])
    tabla.insert(0, "cerro", cerro)
    return tabla


def tabla_diaria(pronostico: dict[str, Any], cerro: str) -> pd.DataFrame:
    """Una fila por día con amanecer, atardecer y horas de luz del cerro."""
    tabla = pd.DataFrame(pronostico["daily"]).rename(columns={"time": "fecha", **VARIABLES_DIARIAS})
    tabla["fecha"] = pd.to_datetime(tabla["fecha"]).dt.date
    tabla["amanecer"] = pd.to_datetime(tabla["amanecer"])
    tabla["atardecer"] = pd.to_datetime(tabla["atardecer"])
    # La API devuelve la duración del día en segundos
    tabla["horas_de_luz"] = (tabla["horas_de_luz"] / 3600).round(2)
    tabla.insert(0, "cerro", cerro)
    return tabla
