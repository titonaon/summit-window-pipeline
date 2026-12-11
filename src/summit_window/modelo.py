"""Armado del modelo estrella a partir de la capa raw."""

from datetime import date
from pathlib import Path

import pandas as pd
from psycopg2.extensions import connection
from psycopg2.extras import execute_values

CARPETA_SQL_MODELO = Path(__file__).resolve().parents[2] / "sql" / "modelo"

UMBRALES: dict[str, float] = {
    "rafaga_max": 60,
    "nevada_max": 2,
    "visibilidad_min": 5000,
    "temperatura_min": -15,
}


def combinar_umbrales(cambios: dict[str, float]) -> dict[str, float]:
    """Pisa los umbrales por defecto con `cambios`, rechazando nombres que no existen."""
    # Sin este chequeo, un nombre mal escrito se ignoraría en silencio y quedaría el valor por defecto
    desconocidos = set(cambios) - set(UMBRALES)
    if desconocidos:
        raise ValueError(f"Umbrales desconocidos: {', '.join(sorted(desconocidos))}")
    return {**UMBRALES, **cambios}


def leer_script(nombre: str) -> str:
    """Contenido de un script de `sql/modelo`."""
    return (CARPETA_SQL_MODELO / nombre).read_text(encoding="utf-8")


def crear_tablas_modelo(conexion: connection) -> None:
    """Crea las dimensiones, la tabla de hechos y la vista si todavía no existen."""
    with conexion, conexion.cursor() as cursor:
        cursor.execute(leer_script("01_tablas_modelo.sql"))


def actualizar_dim_cerro(conexion: connection, catalogo: pd.DataFrame) -> None:
    """Reemplaza `dim_cerro` entera por el catálogo actual."""
    # El catálogo vive en otra base (en Redshift no está), así que la copia la hace Python y no el SQL
    with conexion, conexion.cursor() as cursor:
        cursor.execute("DELETE FROM dim_cerro")
        execute_values(
            cursor,
            "INSERT INTO dim_cerro (id_cerro, nombre, provincia, altura_m, latitud, longitud, activo)"
            " VALUES %s",
            list(catalogo.astype(object).itertuples(index=False, name=None)),
        )


def actualizar_ventana(
    conexion: connection, desde: date, hasta: date, umbrales: dict[str, float] = UMBRALES
) -> None:
    """Agrega las fechas nuevas a `dim_fecha` y recalcula los hechos de la ventana."""
    parametros = {"desde": desde, "hasta": hasta, **umbrales}
    with conexion, conexion.cursor() as cursor:
        cursor.execute(leer_script("02_dim_fecha.sql"), parametros)
        cursor.execute(leer_script("03_fact_condiciones_diarias.sql"), parametros)
