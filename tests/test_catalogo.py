import os
from pathlib import Path

import psycopg2
import pytest

from summit_window.catalogo import leer_cerros_activos

SCRIPT_CATALOGO = Path(__file__).parents[1] / "sql" / "catalogo" / "01_cerros.sql"


@pytest.fixture
def catalogo():
    if "CATALOG_DB_HOST" not in os.environ:
        pytest.skip("sin catálogo configurado")
    conexion = psycopg2.connect(
        host=os.environ["CATALOG_DB_HOST"],
        port=os.environ["CATALOG_DB_PORT"],
        dbname=os.environ["CATALOG_DB_NAME"],
        user=os.environ["CATALOG_DB_USER"],
        password=os.environ["CATALOG_DB_PASSWORD"],
    )
    # El script es idempotente, así que se puede correr aunque el catálogo ya exista
    with conexion, conexion.cursor() as cursor:
        cursor.execute(SCRIPT_CATALOGO.read_text(encoding="utf-8"))
    conexion.close()


def test_lee_los_cerros_con_coordenadas_numericas(catalogo):
    cerros = {cerro["nombre"]: cerro for cerro in leer_cerros_activos()}

    assert cerros["Aconcagua"] == {"nombre": "Aconcagua", "latitud": -32.6532, "longitud": -70.0109}
