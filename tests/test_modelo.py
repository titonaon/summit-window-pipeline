from datetime import date

import pandas as pd
import pytest

from summit_window.modelo import (
    UMBRALES,
    actualizar_dim_cerro,
    actualizar_ventana,
    combinar_umbrales,
    crear_tablas_modelo,
)
from summit_window.warehouse import cargar_ventana

VIERNES = date(2026, 12, 11)
SABADO = date(2026, 12, 12)

CATALOGO = pd.DataFrame({
    "id_cerro": [1, 2],
    "nombre": ["Champaquí", "Aconcagua"],
    "provincia": ["Córdoba", "Mendoza"],
    "altura_m": [2790, 6961],
    "latitud": [-31.9886, -32.6532],
    "longitud": [-64.9361, -70.0109],
    "activo": [True, True],
})


def horas(cerro, dia, rafagas=30.0, nevada=0.0, visibilidad=20000.0, temperatura=5.0):
    return pd.DataFrame({
        "cerro": cerro,
        "fecha_hora": [pd.Timestamp(dia), pd.Timestamp(dia) + pd.Timedelta(hours=12)],
        "temperatura": [temperatura, temperatura + 6],
        "viento": 10.0,
        "rafagas": [rafagas / 2, rafagas],
        "nevada": nevada / 2,
        "visibilidad": visibilidad,
        "isoterma_0": 3000.0,
    })


def cargar_horas(conexion, tabla, desde=VIERNES, hasta=SABADO):
    cargar_ventana(conexion, tabla, "raw_clima_horario", "fecha_hora", desde, hasta)


def consultar(conexion, consulta):
    with conexion.cursor() as cursor:
        cursor.execute(consulta)
        return cursor.fetchall()


@pytest.fixture
def modelo(conexion):
    crear_tablas_modelo(conexion)
    actualizar_dim_cerro(conexion, CATALOGO)
    return conexion


def test_el_indice_depende_de_cuantos_criterios_se_cumplen(modelo):
    cargar_horas(modelo, pd.concat([
        horas("Champaquí", VIERNES),
        horas("Champaquí", SABADO, rafagas=90.0),
        horas("Aconcagua", VIERNES, rafagas=100.0, temperatura=-25.0),
    ]))

    actualizar_ventana(modelo, VIERNES, SABADO)

    assert consultar(modelo, """
        SELECT c.nombre, f.fecha, f.rafaga_max, f.criterios_cumplidos, f.indice
        FROM fact_condiciones_diarias f JOIN dim_cerro c USING (id_cerro)
        ORDER BY c.nombre, f.fecha
    """) == [
        ("Aconcagua", VIERNES, 100.0, 2, "no apto"),
        ("Champaquí", VIERNES, 30.0, 4, "apto"),
        ("Champaquí", SABADO, 90.0, 3, "dudoso"),
    ]


def test_dim_fecha_marca_el_dia_de_la_semana(modelo):
    cargar_horas(modelo, pd.concat([horas("Champaquí", VIERNES), horas("Champaquí", SABADO)]))

    actualizar_ventana(modelo, VIERNES, SABADO)

    assert consultar(modelo, "SELECT fecha, dia_semana, es_fin_de_semana FROM dim_fecha ORDER BY fecha") == [
        (VIERNES, "viernes", False),
        (SABADO, "sábado", True),
    ]


def test_recalcular_la_ventana_reemplaza_los_hechos_sin_duplicar(modelo):
    cargar_horas(modelo, horas("Champaquí", VIERNES), VIERNES, VIERNES)
    actualizar_ventana(modelo, VIERNES, VIERNES)

    cargar_horas(modelo, horas("Champaquí", VIERNES, nevada=10.0), VIERNES, VIERNES)
    actualizar_ventana(modelo, VIERNES, VIERNES)

    hechos = consultar(modelo, "SELECT nevada_total, indice FROM fact_condiciones_diarias")
    assert hechos == [(10.0, "dudoso")]
    assert consultar(modelo, "SELECT count(*) FROM dim_fecha") == [(1,)]


def test_los_umbrales_se_pueden_cambiar(modelo):
    cargar_horas(modelo, horas("Champaquí", VIERNES, rafagas=50.0), VIERNES, VIERNES)

    actualizar_ventana(modelo, VIERNES, VIERNES, {**UMBRALES, "rafaga_max": 40})

    assert consultar(modelo, "SELECT indice FROM fact_condiciones_diarias") == [("dudoso",)]


def test_la_vista_muestra_solo_los_dias_aptos_y_dudosos(modelo):
    cargar_horas(modelo, pd.concat([
        horas("Champaquí", VIERNES),
        horas("Aconcagua", VIERNES, rafagas=100.0, temperatura=-25.0),
    ]))

    actualizar_ventana(modelo, VIERNES, SABADO)

    assert consultar(modelo, "SELECT cerro, dia_semana, indice FROM vw_mejores_dias") == [
        ("Champaquí", "viernes", "apto"),
    ]


def test_combinar_umbrales_pisa_solo_los_que_cambian():
    assert combinar_umbrales({"rafaga_max": 40}) == {**UMBRALES, "rafaga_max": 40}


def test_combinar_umbrales_rechaza_nombres_mal_escritos():
    with pytest.raises(ValueError, match="rafagas_max"):
        combinar_umbrales({"rafagas_max": 40})
