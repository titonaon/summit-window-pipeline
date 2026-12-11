import os
from datetime import date

import pandas as pd
import pytest

from summit_window.warehouse import cargar_ventana, conectar_warehouse, crear_tablas_raw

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


def horaria(cerro, horas, rafagas):
    return pd.DataFrame({
        "cerro": cerro,
        "fecha_hora": pd.to_datetime(horas),
        "temperatura": -5.0,
        "viento": 10.0,
        "rafagas": rafagas,
        "nevada": 0.0,
        "visibilidad": 20000.0,
        "isoterma_0": 2500.0,
    })


def consultar(conexion, consulta):
    with conexion.cursor() as cursor:
        cursor.execute(consulta)
        return cursor.fetchall()


def test_cargar_dos_veces_la_misma_ventana_no_duplica(conexion):
    tabla = horaria("Lanín", ["2026-12-07 00:00", "2026-12-07 01:00"], [30.0, 35.0])

    cargar_ventana(conexion, tabla, "raw_clima_horario", "fecha_hora", date(2026, 12, 7), date(2026, 12, 7))
    cargar_ventana(conexion, tabla, "raw_clima_horario", "fecha_hora", date(2026, 12, 7), date(2026, 12, 7))

    assert consultar(conexion, "SELECT count(*) FROM raw_clima_horario") == [(2,)]


def test_recargar_una_ventana_no_toca_otros_dias_ni_otros_cerros(conexion):
    cargar_ventana(
        conexion,
        pd.concat([
            horaria("Lanín", ["2026-12-07 10:00", "2026-12-08 10:00"], [30.0, 40.0]),
            horaria("Tronador", ["2026-12-07 10:00"], [50.0]),
        ]),
        "raw_clima_horario", "fecha_hora", date(2026, 12, 7), date(2026, 12, 8),
    )

    nueva = horaria("Lanín", ["2026-12-07 10:00"], [99.0])
    cargar_ventana(conexion, nueva, "raw_clima_horario", "fecha_hora", date(2026, 12, 7), date(2026, 12, 7))

    assert consultar(conexion, "SELECT cerro, rafagas FROM raw_clima_horario ORDER BY cerro, fecha_hora") == [
        ("Lanín", 99.0),
        ("Lanín", 40.0),
        ("Tronador", 50.0),
    ]


def test_los_valores_faltantes_quedan_como_null(conexion):
    diaria = pd.DataFrame({
        "cerro": ["Aconcagua"],
        "fecha": [date(2026, 12, 7)],
        "amanecer": pd.to_datetime([None]),
        "atardecer": pd.to_datetime(["2026-12-07 20:50"]),
        "horas_de_luz": [float("nan")],
    })

    cargar_ventana(conexion, diaria, "raw_clima_diario", "fecha", date(2026, 12, 7), date(2026, 12, 7))

    assert consultar(conexion, "SELECT amanecer, horas_de_luz FROM raw_clima_diario") == [(None, None)]
