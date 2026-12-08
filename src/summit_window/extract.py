"""Extracción del pronóstico de montaña desde Open-Meteo."""

from datetime import date
from typing import Any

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
