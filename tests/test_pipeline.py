from datetime import date

import pandas as pd
import pytest
from test_extract import PRONOSTICO

from summit_window import pipeline
from summit_window.calidad import DatosInvalidos
from summit_window.catalogo import Cerro
from summit_window.pipeline import cargar_staging, extraer_a_staging

DIA = date(2026, 12, 7)
CERROS = [
    Cerro(nombre="Fitz Roy", latitud=-49.2714, longitud=-73.0431),
    Cerro(nombre="Lanín", latitud=-39.6372, longitud=-71.5002),
]


def simular_api(monkeypatch):
    consultas = []

    def consultar_falso(latitud, longitud, desde, hasta):
        consultas.append((latitud, longitud, desde, hasta))
        return PRONOSTICO

    monkeypatch.setattr(pipeline, "consultar_pronostico", consultar_falso)
    return consultas


def test_extraer_consulta_cada_cerro_y_junta_todo_en_un_parquet_por_tabla(monkeypatch, tmp_path):
    consultas = simular_api(monkeypatch)

    rutas = extraer_a_staging(CERROS, DIA, DIA, tmp_path)

    assert consultas == [(-49.2714, -73.0431, DIA, DIA), (-39.6372, -71.5002, DIA, DIA)]
    horaria = pd.read_parquet(rutas["horaria"])
    assert horaria["cerro"].tolist() == ["Fitz Roy", "Fitz Roy", "Lanín", "Lanín"]
    assert pd.read_parquet(rutas["diaria"])["cerro"].tolist() == ["Fitz Roy", "Lanín"]


def test_correr_el_pipeline_dos_veces_deja_los_mismos_datos(monkeypatch, tmp_path, conexion):
    simular_api(monkeypatch)

    for _ in range(2):
        filas = cargar_staging(extraer_a_staging(CERROS, DIA, DIA, tmp_path), DIA, DIA)

    assert filas == {"raw_clima_horario": 4, "raw_clima_diario": 2}
    with conexion.cursor() as cursor:
        cursor.execute("SELECT count(*) FROM raw_clima_horario")
        assert cursor.fetchone() == (4,)
        cursor.execute("SELECT count(*) FROM raw_clima_diario")
        assert cursor.fetchone() == (2,)


def test_si_una_tabla_no_pasa_los_chequeos_no_se_carga_ninguna(monkeypatch, tmp_path, conexion):
    simular_api(monkeypatch)
    rutas = extraer_a_staging(CERROS, DIA, DIA, tmp_path)
    diaria = pd.read_parquet(rutas["diaria"]).assign(horas_de_luz=30.0)
    diaria.to_parquet(rutas["diaria"], index=False)

    with pytest.raises(DatosInvalidos):
        cargar_staging(rutas, DIA, DIA)

    with conexion.cursor() as cursor:
        cursor.execute("SELECT count(*) FROM raw_clima_horario")
        assert cursor.fetchone() == (0,)
