"""Pasos del pipeline diario, separados de Airflow para poder probarlos solos."""

import logging
from datetime import date
from pathlib import Path

import pandas as pd

from summit_window.calidad import validar
from summit_window.catalogo import Cerro, leer_catalogo
from summit_window.extract import consultar_pronostico, tabla_diaria, tabla_horaria
from summit_window.modelo import UMBRALES, actualizar_dim_cerro, actualizar_ventana, crear_tablas_modelo
from summit_window.staging import guardar_parquet
from summit_window.warehouse import cargar_ventana, conectar_warehouse, crear_tablas_raw

logger = logging.getLogger(__name__)

DESTINOS = {
    "horaria": ("raw_clima_horario", "fecha_hora"),
    "diaria": ("raw_clima_diario", "fecha"),
}


def extraer_a_staging(cerros: list[Cerro], desde: date, hasta: date, carpeta: Path) -> dict[str, str]:
    """Consulta la API para cada cerro y guarda las tablas horaria y diaria en Parquet."""
    horarias, diarias = [], []
    for cerro in cerros:
        pronostico = consultar_pronostico(cerro["latitud"], cerro["longitud"], desde, hasta)
        horarias.append(tabla_horaria(pronostico, cerro["nombre"]))
        diarias.append(tabla_diaria(pronostico, cerro["nombre"]))
        logger.info("%s: %d horas y %d días", cerro["nombre"], len(horarias[-1]), len(diarias[-1]))

    tablas = {"horaria": pd.concat(horarias), "diaria": pd.concat(diarias)}
    # Devuelvo rutas como texto porque es lo que viaja por XCom entre tareas
    return {
        nombre: str(guardar_parquet(tabla, carpeta, nombre, desde, hasta)) for nombre, tabla in tablas.items()
    }


def cargar_staging(rutas: dict[str, str], desde: date, hasta: date) -> dict[str, int]:
    """Lee los Parquet de la ventana, los valida y los carga en las tablas raw."""
    tablas = {nombre: pd.read_parquet(ruta) for nombre, ruta in rutas.items()}
    # Valido todo antes de conectarme, así una tabla con problemas no deja la otra cargada a medias
    for nombre, tabla in tablas.items():
        validar(tabla, nombre)

    conexion = conectar_warehouse()
    try:
        crear_tablas_raw(conexion)
        filas = {}
        for nombre, tabla in tablas.items():
            destino, columna_fecha = DESTINOS[nombre]
            filas[destino] = cargar_ventana(conexion, tabla, destino, columna_fecha, desde, hasta)
            logger.info("%s: %d filas cargadas", destino, filas[destino])
        return filas
    finally:
        conexion.close()


def modelar(desde: date, hasta: date, umbrales: dict[str, float] = UMBRALES) -> None:
    """Actualiza las dimensiones y recalcula los hechos de la ventana a partir de raw."""
    conexion = conectar_warehouse()
    try:
        crear_tablas_modelo(conexion)
        actualizar_dim_cerro(conexion, leer_catalogo())
        actualizar_ventana(conexion, desde, hasta, umbrales)
    finally:
        conexion.close()
