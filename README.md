# Summit Window Pipeline

Pipeline de datos que todos los días junta el pronóstico de clima de montaña para varios cerros de Argentina y calcula qué días son aptos para hacer trekking en cada uno.

La pregunta que busca responder es simple: **¿qué día conviene salir a cada cerro?**

## Estado

En construcción. Ya están la extracción, el entorno con Docker, la carga en la capa raw y el DAG diario. El plan de trabajo está más abajo.

## Fuente de datos

[Open-Meteo](https://open-meteo.com/en/docs), API de clima gratuita y sin API key. Se consulta por coordenadas y por rango de fechas (`start_date` / `end_date`), lo que permite pedir solo la ventana de cada corrida y reprocesar días pasados.

Datos que usamos de cada cerro:

| Granularidad | Variables |
|---|---|
| Horaria | temperatura, viento, ráfagas, nevadas, visibilidad, isoterma 0 (`freezing_level_height`) |
| Diaria | amanecer, atardecer, horas de luz |

Cerros iniciales: Fitz Roy, Aconcagua, Lanín, Tronador y Champaquí. La lista vive en una tabla de Postgres, así que se pueden agregar cerros sin tocar el código.

## Arquitectura

```
Open-Meteo API
     |
     v
Extracción (Python + requests)   -> una ventana de fechas por corrida
     |
     v
Staging en Parquet               -> volumen local
     |
     v
Capa raw en el warehouse         -> datos tal como llegan
     |
     v
Modelo en SQL                    -> esquema estrella + vista de consumo
```

Todo corre con Docker Compose y lo orquesta un DAG de Airflow que se ejecuta una vez por día.

## Decisiones de diseño

- **pandas para las transformaciones.** El volumen es chico (unos pocos cerros por 24 horas por día), así que no hace falta nada más pesado.
- **Warehouse:** un cluster de Redshift como destino final. Para desarrollar se usa un Postgres local en Docker, porque el SQL es casi el mismo y no tiene costo. El destino y el schema se cambian desde el `.env`.
- **Un solo schema.** En Redshift el pipeline trabaja dentro de un único schema, así que las capas se distinguen por prefijo en el nombre de la tabla (`raw_...`) en lugar de usar un schema por capa. El SQL no menciona el schema: se fija al conectarse con `search_path`.
- **Postgres auxiliar** con el catálogo de cerros (nombre, provincia, altura y coordenadas). El pipeline lo lee para saber qué consultar.
- **Airflow 3** con `CronDataIntervalTimetable`. Cada corrida procesa el día anterior completo usando `data_interval_start` y `data_interval_end`, nunca la fecha actual.
- **Idempotencia:** antes de cargar una ventana se borran los datos de esa misma ventana. Correr dos veces el mismo día no duplica filas.
- **Transformaciones en SQL** dentro del warehouse, separadas en capas: raw, modelo y consumo.
- **Staging en Parquet.** Cada extracción se guarda en `data/staging/<tabla>/<desde>_<hasta>.parquet` antes de cargarla. Si la carga falla, los datos ya bajados no se pierden, y reprocesar una ventana pisa su archivo.
- **Parámetros del índice en Airflow Variables** (por ejemplo, la ráfaga máxima aceptable), para ajustarlos sin tocar código.

## Modelo de datos (borrador)

- `dim_cerro`: un registro por cerro, sale del catálogo.
- `dim_fecha`: un registro por día.
- `fact_condiciones_diarias`: un registro por cerro y día, con las métricas resumidas (ráfaga máxima, nevada total, visibilidad mínima, horas de luz) y el índice de aptitud.
- `vw_mejores_dias`: vista de consumo con los días aptos de cada cerro.

## DAG

`dags/clima_cerros.py` corre todos los días a las 3 de la mañana (hora argentina) y tiene tres tareas:

```
leer_cerros -> extraer -> cargar
```

1. **leer_cerros**: trae del catálogo los cerros activos.
2. **extraer**: consulta Open-Meteo para cada cerro y deja las tablas horaria y diaria en Parquet.
3. **cargar**: lee esos Parquet y los carga en la capa raw.

Cada corrida procesa el día de su intervalo de datos (`data_interval_start` / `data_interval_end`): la del 11 a las 3 procesa el 10. Así, una re-ejecución o un backfill vuelven a pedir siempre el mismo día, y como la carga borra antes de insertar, no se duplica nada.

Las tareas se reintentan dos veces, con cinco minutos de espera. Aparte, la consulta a la API reintenta sola los errores pasajeros.

La lógica vive en `src/summit_window/pipeline.py` y el DAG solo la llama, así se puede testear sin Airflow.

### Backfill

```
docker compose exec airflow airflow backfill create --dag-id clima_cerros \
    --from-date 2026-12-07 --to-date 2026-12-10 --reprocess-behavior completed
```

Las fechas se refieren a cuándo le toca correr a cada corrida, así que este ejemplo procesa del 7 al 9. Con `--reprocess-behavior completed` también vuelve a correr los días que ya estaban hechos.

## Capa raw

Dos tablas con los datos tal como llegan de la API, más la columna `cargado_en` con la hora de carga (UTC):

- `raw_clima_horario`: una fila por cerro y hora.
- `raw_clima_diario`: una fila por cerro y día.

Las crea `sql/raw/01_tablas_raw.sql`. La carga de una ventana borra primero las filas de esos cerros entre esas fechas y después inserta, todo en una misma transacción. Así, correr dos veces el mismo día deja los mismos datos, y si algo falla a la mitad no queda nada a medio cargar.

## Estructura del repo

```
dags/                 DAG de Airflow
src/summit_window/    código de extracción y transformación
sql/                  scripts de creación de tablas y modelo
tests/                tests unitarios
data/                 salida local de Parquet (no se versiona)
```

## Plan de trabajo

Cada paso se hace en su propia rama y entra por Pull Request.

1. Extracción: consultar Open-Meteo y llevar la respuesta a un DataFrame.
2. Tests unitarios y CI con GitHub Actions (tests y linter).
3. Docker Compose con Airflow, Postgres de desarrollo y Postgres auxiliar.
4. Carga: Parquet en staging y capa raw en el warehouse.
5. DAG incremental e idempotente.
6. Modelo en SQL: dimensiones, hechos y vista de consumo.
7. Checks de calidad (nulos, rangos y duplicados).
8. Conexión a Redshift y prueba de punta a punta.
9. Revisión final del README y video de defensa.

## Cómo correrlo

Hace falta Docker con Docker Compose.

```
cp .env.example .env      # completar las contraseñas
docker compose up -d
```

Levanta tres contenedores:

| Servicio | Qué es | Acceso desde la máquina |
|---|---|---|
| `airflow` | Airflow en modo standalone con `LocalExecutor` | http://localhost:8080 |
| `airflow-db` | Postgres con los metadatos de Airflow | no se expone |
| `postgres-datos` | Postgres con el catálogo de cerros y el warehouse de desarrollo | `localhost:5433` |

La primera vez que arranca, `postgres-datos` crea la tabla `catalogo.cerros` con los cinco cerros iniciales. Ese script corre solo con el volumen vacío; para volver a crearla desde cero: `docker compose down -v`.

Para revisar los cerros:

```
docker compose exec postgres-datos psql -U summit -d summit -c "SELECT * FROM catalogo.cerros"
```

## Desarrollo

```
python -m venv .venv
pip install -e ".[dev]"

ruff check .   # linter y docstrings
mypy           # tipos
pytest         # tests
```

Los tests de carga y del catálogo necesitan un Postgres y se saltean si no encuentran las variables `WAREHOUSE_*` y `CATALOG_DB_*`. Para correrlos contra el de Docker hay que cargar el `.env` y apuntar al puerto expuesto:

```
docker compose up -d postgres-datos
set -a; . ./.env; set +a
WAREHOUSE_HOST=localhost WAREHOUSE_PORT=5433 CATALOG_DB_HOST=localhost CATALOG_DB_PORT=5433 pytest
```

Trabajan en un schema propio (`pruebas_carga`) que borran al terminar.

El CI de GitHub Actions corre estos mismos chequeos en cada PR (con un Postgres descartable para los tests de carga) y además pasa gitleaks por todo el historial, para que no se cuele ninguna credencial.
