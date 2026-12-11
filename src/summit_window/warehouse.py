"""Conexión al warehouse y carga de la capa raw."""

import os
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pandas as pd
import psycopg2
from psycopg2 import sql
from psycopg2.extensions import connection
from psycopg2.extras import execute_values

CARPETA_SQL_RAW = Path(__file__).resolve().parents[2] / "sql" / "raw"


def conectar_warehouse() -> connection:
    """Abre una conexión con los datos del .env y deja fijado el schema de trabajo."""
    conexion = psycopg2.connect(
        host=os.environ["WAREHOUSE_HOST"],
        port=os.environ["WAREHOUSE_PORT"],
        dbname=os.environ["WAREHOUSE_DB"],
        user=os.environ["WAREHOUSE_USER"],
        password=os.environ["WAREHOUSE_PASSWORD"],
    )
    # En Redshift tenemos un único schema asignado, así que las tablas no llevan schema en el SQL
    with conexion.cursor() as cursor:
        cursor.execute(
            sql.SQL("SET search_path TO {}").format(sql.Identifier(os.environ["WAREHOUSE_SCHEMA"]))
        )
    conexion.commit()
    return conexion


def crear_tablas_raw(conexion: connection) -> None:
    """Corre los scripts de `sql/raw` en orden; las tablas que ya existen no se tocan."""
    with conexion, conexion.cursor() as cursor:
        for script in sorted(CARPETA_SQL_RAW.glob("*.sql")):
            cursor.execute(script.read_text(encoding="utf-8"))


def cargar_ventana(
    conexion: connection,
    tabla: pd.DataFrame,
    destino: str,
    columna_fecha: str,
    desde: date,
    hasta: date,
) -> int:
    """Reemplaza en `destino` los datos de los cerros de `tabla` entre `desde` y `hasta` inclusive."""
    if tabla.empty:
        return 0

    filas = tabla.assign(cargado_en=datetime.now(UTC).replace(tzinfo=None))
    # psycopg2 no entiende los NaN/NaT de pandas: los paso a None para que queden como NULL
    filas = filas.astype(object).where(filas.notna(), None)
    cerros = tuple(filas["cerro"].unique())

    borrar = sql.SQL("DELETE FROM {tabla} WHERE cerro IN %s AND {fecha} >= %s AND {fecha} < %s").format(
        tabla=sql.Identifier(destino), fecha=sql.Identifier(columna_fecha)
    )
    insertar = sql.SQL("INSERT INTO {tabla} ({columnas}) VALUES %s").format(
        tabla=sql.Identifier(destino),
        columnas=sql.SQL(", ").join(map(sql.Identifier, filas.columns)),
    )

    # Borro e inserto en la misma transacción: si algo falla no queda la ventana a medio cargar
    with conexion, conexion.cursor() as cursor:
        cursor.execute(borrar, (cerros, desde, hasta + timedelta(days=1)))
        execute_values(cursor, insertar, list(filas.itertuples(index=False, name=None)))
    return len(filas)
