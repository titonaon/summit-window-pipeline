from datetime import date

import pandas as pd

from summit_window.staging import guardar_parquet

DESDE = date(2026, 12, 7)
HASTA = date(2026, 12, 8)


def tabla_de_prueba(rafagas):
    return pd.DataFrame({
        "cerro": ["Lanín", "Lanín"],
        "fecha_hora": pd.to_datetime(["2026-12-07 00:00", "2026-12-07 01:00"]),
        "rafagas": rafagas,
    })


def test_guarda_el_archivo_con_la_ventana_en_el_nombre(tmp_path):
    ruta = guardar_parquet(tabla_de_prueba([30.0, 35.5]), tmp_path, "horaria", DESDE, HASTA)

    assert ruta == tmp_path / "horaria" / "2026-12-07_2026-12-08.parquet"
    pd.testing.assert_frame_equal(pd.read_parquet(ruta), tabla_de_prueba([30.0, 35.5]))


def test_reprocesar_la_ventana_pisa_el_archivo(tmp_path):
    guardar_parquet(tabla_de_prueba([30.0, 35.5]), tmp_path, "horaria", DESDE, HASTA)
    ruta = guardar_parquet(tabla_de_prueba([10.0, 12.0]), tmp_path, "horaria", DESDE, HASTA)

    assert len(list((tmp_path / "horaria").iterdir())) == 1
    assert pd.read_parquet(ruta)["rafagas"].tolist() == [10.0, 12.0]
