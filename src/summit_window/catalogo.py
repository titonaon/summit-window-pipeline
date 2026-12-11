"""Lectura del catálogo de cerros desde el Postgres auxiliar."""

import os
from typing import TypedDict

import pandas as pd
import psycopg2
from psycopg2.extensions import connection

COLUMNAS_CATALOGO = ["id_cerro", "nombre", "provincia", "altura_m", "latitud", "longitud", "activo"]


class Cerro(TypedDict):
    """Lo que el pipeline necesita saber de cada cerro para consultar la API."""

    nombre: str
    latitud: float
    longitud: float


def conectar_catalogo() -> connection:
    """Abre una conexión al Postgres auxiliar con los datos del .env."""
    return psycopg2.connect(
        host=os.environ["CATALOG_DB_HOST"],
        port=os.environ["CATALOG_DB_PORT"],
        dbname=os.environ["CATALOG_DB_NAME"],
        user=os.environ["CATALOG_DB_USER"],
        password=os.environ["CATALOG_DB_PASSWORD"],
    )


def leer_cerros_activos() -> list[Cerro]:
    """Devuelve los cerros marcados como activos en `catalogo.cerros`."""
    conexion = conectar_catalogo()
    try:
        with conexion.cursor() as cursor:
            cursor.execute(
                "SELECT nombre, latitud, longitud FROM catalogo.cerros WHERE activo ORDER BY id_cerro"
            )
            # Las coordenadas vienen como Decimal; las paso a float para la API y para guardarlas en XCom
            return [
                Cerro(nombre=nombre, latitud=float(latitud), longitud=float(longitud))
                for nombre, latitud, longitud in cursor.fetchall()
            ]
    finally:
        conexion.close()


def leer_catalogo() -> pd.DataFrame:
    """Todo el catálogo, activos o no, para armar la dimensión de cerros."""
    conexion = conectar_catalogo()
    try:
        with conexion.cursor() as cursor:
            cursor.execute(f"SELECT {', '.join(COLUMNAS_CATALOGO)} FROM catalogo.cerros ORDER BY id_cerro")
            catalogo = pd.DataFrame(cursor.fetchall(), columns=COLUMNAS_CATALOGO)
        return catalogo.astype({"latitud": float, "longitud": float})
    finally:
        conexion.close()
