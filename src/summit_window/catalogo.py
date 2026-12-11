"""Lectura del catálogo de cerros desde el Postgres auxiliar."""

import os
from typing import TypedDict

import psycopg2


class Cerro(TypedDict):
    """Lo que el pipeline necesita saber de cada cerro para consultar la API."""

    nombre: str
    latitud: float
    longitud: float


def leer_cerros_activos() -> list[Cerro]:
    """Devuelve los cerros marcados como activos en `catalogo.cerros`."""
    conexion = psycopg2.connect(
        host=os.environ["CATALOG_DB_HOST"],
        port=os.environ["CATALOG_DB_PORT"],
        dbname=os.environ["CATALOG_DB_NAME"],
        user=os.environ["CATALOG_DB_USER"],
        password=os.environ["CATALOG_DB_PASSWORD"],
    )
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
