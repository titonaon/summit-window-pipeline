"""Staging en Parquet de cada extracción."""

from datetime import date
from pathlib import Path

import pandas as pd


def guardar_parquet(tabla: pd.DataFrame, carpeta: Path, nombre: str, desde: date, hasta: date) -> Path:
    """Guarda la tabla en `carpeta/nombre/` con la ventana de fechas en el nombre del archivo."""
    destino = carpeta / nombre / f"{desde.isoformat()}_{hasta.isoformat()}.parquet"
    destino.parent.mkdir(parents=True, exist_ok=True)
    # Si la ventana se vuelve a procesar, el archivo se pisa en lugar de sumar uno nuevo
    tabla.to_parquet(destino, index=False)
    return destino
