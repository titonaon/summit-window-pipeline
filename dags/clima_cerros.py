"""DAG diario que baja el clima de cada cerro, lo carga en raw y actualiza el modelo."""

from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pendulum
from airflow.sdk import Variable, dag, task
from airflow.timetables.interval import CronDataIntervalTimetable

from summit_window.catalogo import Cerro, leer_cerros_activos
from summit_window.modelo import combinar_umbrales
from summit_window.pipeline import cargar_staging, extraer_a_staging, modelar

ZONA = "America/Argentina/Buenos_Aires"
CARPETA_STAGING = Path(__file__).resolve().parents[1] / "data" / "staging"


def ventana(inicio: datetime, fin: datetime) -> tuple[date, date]:
    """Días (hora argentina) que cubre el intervalo de la corrida, con `fin` excluido."""
    zona = ZoneInfo(ZONA)
    return inicio.astimezone(zona).date(), (fin - timedelta(days=1)).astimezone(zona).date()


@dag(
    # Con intervalos de datos cada corrida tiene su día fijo: la de las 3 de hoy procesa ayer,
    # y un backfill o una re-ejecución vuelve a pedir exactamente el mismo día
    schedule=CronDataIntervalTimetable("0 3 * * *", timezone=ZONA),
    start_date=pendulum.datetime(2026, 12, 1, tz=ZONA),
    catchup=False,
    # Airflow pausa los DAGs nuevos por defecto: en un entorno recién levantado no correría nada
    is_paused_upon_creation=False,
    max_active_runs=1,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=5)},
    tags=["clima"],
)
def clima_cerros() -> None:
    """Catálogo de cerros, extracción a Parquet, carga en raw y modelo para el día del intervalo."""

    @task
    def leer_cerros() -> list[Cerro]:
        return leer_cerros_activos()

    @task
    def extraer(
        cerros: list[Cerro], data_interval_start: datetime, data_interval_end: datetime
    ) -> dict[str, str]:
        desde, hasta = ventana(data_interval_start, data_interval_end)
        return extraer_a_staging(cerros, desde, hasta, CARPETA_STAGING)

    @task
    def cargar(
        rutas: dict[str, str], data_interval_start: datetime, data_interval_end: datetime
    ) -> dict[str, int]:
        desde, hasta = ventana(data_interval_start, data_interval_end)
        return cargar_staging(rutas, desde, hasta)

    @task
    def modelar_ventana(data_interval_start: datetime, data_interval_end: datetime) -> None:
        desde, hasta = ventana(data_interval_start, data_interval_end)
        # Se lee dentro de la tarea y no al definir el DAG, para no consultar la base cada vez que se parsea
        cambios = Variable.get("umbrales_indice", default={}, deserialize_json=True)
        modelar(desde, hasta, combinar_umbrales(cambios))

    cargar(extraer(leer_cerros())) >> modelar_ventana()


clima_cerros()
