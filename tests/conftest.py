import os

import pytest

from summit_window.warehouse import conectar_warehouse, crear_tablas_raw

SCHEMA_PRUEBAS = "pruebas_carga"


@pytest.fixture
def conexion(monkeypatch):
    if "WAREHOUSE_HOST" not in os.environ:
        pytest.skip("sin warehouse configurado")
    monkeypatch.setenv("WAREHOUSE_SCHEMA", SCHEMA_PRUEBAS)
    conexion = conectar_warehouse()
    with conexion, conexion.cursor() as cursor:
        cursor.execute(f"DROP SCHEMA IF EXISTS {SCHEMA_PRUEBAS} CASCADE; CREATE SCHEMA {SCHEMA_PRUEBAS}")
    crear_tablas_raw(conexion)
    yield conexion
    with conexion, conexion.cursor() as cursor:
        cursor.execute(f"DROP SCHEMA {SCHEMA_PRUEBAS} CASCADE")
    conexion.close()
