# Summit Window Pipeline

Pipeline de datos que todos los días junta el pronóstico de clima de montaña para varios cerros de Argentina y calcula qué días son aptos para hacer trekking en cada uno.

La pregunta que busca responder es simple: **¿qué día conviene salir a cada cerro?**

## Demo

Video recorriendo el proyecto, con una corrida del DAG de punta a punta contra Redshift: [ver en Google Drive](https://drive.google.com/file/d/1oOts-_suznRTvQvMRh-zcHj2Gz5N93WD/view?usp=drive_link).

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

## Modelo de datos

Esquema estrella armado en SQL a partir de la capa raw (`sql/modelo/`):

| Tabla | Granularidad | De dónde sale |
|---|---|---|
| `dim_cerro` | un registro por cerro | copia del catálogo, que hace Python porque el catálogo vive en otra base |
| `dim_fecha` | un registro por día | fechas de los datos horarios, con día de la semana y fin de semana |
| `fact_condiciones_diarias` | un registro por cerro y día | resumen de las 24 horas: temperatura mínima y máxima, viento promedio, ráfaga máxima, nevada total, visibilidad promedio, isoterma 0 mínima y horas de luz, más el índice |
| `vw_mejores_dias` | vista | los días aptos y dudosos de cada cerro, con nombre, provincia y día de la semana |

Para cada ventana, `dim_fecha` solo suma fechas nuevas, y los hechos de esas fechas se borran y se recalculan. Así se puede reprocesar un día sin duplicar nada.

### Índice de día apto

Un semáforo según cuántos de estos cuatro criterios cumple el día:

| Criterio | Umbral |
|---|---|
| Ráfaga máxima | hasta 60 km/h |
| Nevada total | hasta 2 cm |
| Visibilidad promedio | desde 5 km |
| Temperatura mínima | desde -15 °C |

- **apto**: cumple los cuatro.
- **dudoso**: cumple tres.
- **no apto**: cumple dos o menos. Un dato faltante cuenta como criterio no cumplido.

La visibilidad se toma como promedio y no como mínimo porque casi todos los días tienen alguna hora de niebla, y con el mínimo ningún día salía apto.

Los umbrales se cambian sin tocar código con la Airflow Variable `umbrales_indice`. Alcanza con poner los que cambian; el resto queda con su valor por defecto:

```
docker compose exec airflow airflow variables set umbrales_indice '{"rafaga_max": 40}'
```

Los nombres son `rafaga_max`, `nevada_max`, `visibilidad_min` (en metros) y `temperatura_min`. Si alguno está mal escrito, la tarea falla en lugar de ignorarlo. El cambio vale para las corridas siguientes; para aplicarlo a días ya procesados hay que hacer un backfill.

## Calidad de datos

Antes de cargar en raw, cada tabla pasa por `calidad.py`:

- **Claves nulas**: ninguna fila puede venir sin cerro o sin fecha.
- **Duplicados**: una sola fila por cerro y hora (o por cerro y día, en la tabla diaria).
- **Rangos**: valores imposibles, como ráfagas negativas o más de 24 horas de luz. Los rangos son amplios a propósito: buscan errores, no días raros.
- **Tabla vacía**: si la API no devolvió nada, no se carga.

Si algo falla, la tarea corta antes de conectarse al warehouse, así que no se carga ninguna de las dos tablas. Un valor faltante suelto en una medición no frena la carga: queda un aviso en el log y el índice lo toma como criterio no cumplido.

## DAG

`dags/clima_cerros.py` corre todos los días a las 3 de la mañana (hora argentina) y tiene cuatro tareas:

```
leer_cerros -> extraer -> cargar -> modelar_ventana
```

1. **leer_cerros**: trae del catálogo los cerros activos.
2. **extraer**: consulta Open-Meteo para cada cerro y deja las tablas horaria y diaria en Parquet.
3. **cargar**: lee esos Parquet y los carga en la capa raw.
4. **modelar_ventana**: actualiza las dimensiones y recalcula los hechos del día.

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
dags/clima_cerros.py                       DAG diario: define las tareas y la ventana de cada corrida
src/summit_window/
    extract.py                             consulta a Open-Meteo y armado de las tablas horaria y diaria
    retry.py                               decorador que reintenta los errores pasajeros de la API
    catalogo.py                            lectura de los cerros desde el Postgres auxiliar
    staging.py                             guardado de cada extracción en Parquet
    calidad.py                             chequeos de nulos, duplicados y rangos antes de cargar
    warehouse.py                           conexión al warehouse y carga idempotente de la capa raw
    modelo.py                              dimensiones, hechos y umbrales del índice
    pipeline.py                            los pasos que llama el DAG, sin depender de Airflow
sql/catalogo/01_cerros.sql                 tabla de cerros del Postgres auxiliar, con los cinco iniciales
sql/raw/01_tablas_raw.sql                  tablas de la capa raw
sql/modelo/01_tablas_modelo.sql            dimensiones, tabla de hechos y vista de consumo
sql/modelo/02_dim_fecha.sql                suma a dim_fecha las fechas nuevas de la ventana
sql/modelo/03_fact_condiciones_diarias.sql recalcula los hechos y el índice de la ventana
tests/                                     un archivo de tests por módulo de src/
.github/workflows/ci.yml                   CI: ruff, mypy, pytest y gitleaks
docker-compose.yml                         Airflow, su base y el Postgres de datos
Makefile                                   atajos para los comandos más usados
.env.example                               variables a completar (el .env real no se versiona)
data/                                      Parquet de staging (no se versiona)
```

## Qué incluye

| Qué | Dónde |
|---|---|
| Esquema estrella con granularidad definida (cerro y día) | `sql/modelo/`, sección [Modelo de datos](#modelo-de-datos) |
| ELT en capas: raw tal como llega, después modelo y consumo | `sql/raw/`, `sql/modelo/` |
| Postgres auxiliar con el catálogo de cerros que lee el pipeline | `sql/catalogo/`, `catalogo.py` |
| Vista de consumo con los mejores días | `vw_mejores_dias` en `sql/modelo/01_tablas_modelo.sql` |
| Checks de calidad propios que frenan la carga | `calidad.py`, sección [Calidad de datos](#calidad-de-datos) |
| Umbrales del índice en una Airflow Variable | `umbrales_indice`, leída en `dags/clima_cerros.py` |
| Decorador propio de reintentos | `retry.py`, usado en `extract.py` |
| Docstrings en todo `src/`, chequeados por ruff | regla `D` en `pyproject.toml` |
| Tipado chequeado con mypy en modo estricto | `pyproject.toml`, CI |
| Linter en el CI | ruff en `.github/workflows/ci.yml` |
| Búsqueda de credenciales en todo el historial | gitleaks en `.github/workflows/ci.yml` |
| Makefile | `Makefile`, sección [Makefile](#makefile) |
| Un Pull Request por parte, con descripción y CI en verde | sección [Cómo se construyó](#cómo-se-construyó) |

## Cómo se construyó

Cada parte se hizo en su propia rama y entró a `main` por Pull Request, con el CI en verde:

1. Extracción de Open-Meteo a DataFrames (#1).
2. Tests y CI con GitHub Actions (#2).
3. Entorno con Docker Compose (#3).
4. Carga: staging en Parquet y capa raw (#4).
5. DAG diario incremental e idempotente (#5).
6. Modelo estrella e índice de día apto (#6).
7. Calidad de datos, umbrales configurables y Makefile (#7).
8. Conexión a Redshift y prueba de punta a punta (#8).
9. Cierre de la documentación (#9).

## Cómo correrlo

Hace falta Docker con Docker Compose.

```
cp .env.example .env      # completar las contraseñas
docker compose up -d
```

En Linux, antes de levantar, crear la carpeta de logs y poner tu usuario en `AIRFLOW_UID`, como pide la documentación de Airflow para Docker:

```
mkdir -p logs
echo "AIRFLOW_UID=$(id -u)" >> .env
```

El DAG arranca activo: apenas Airflow lo carga, procesa el día anterior. Para procesar otros días, ver [Backfill](#backfill).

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

### Apuntar a Redshift

El warehouse se elige con las variables `WAREHOUSE_*` del `.env`. Para usar Redshift alcanza con reemplazar ese bloque por el comentado en `.env.example` (host del cluster, puerto 5439, base, usuario, contraseña y schema) y recrear los contenedores con `docker compose up -d`, para que Airflow tome el `.env` nuevo.

El catálogo de cerros sigue en `postgres-datos`: las variables `CATALOG_DB_*` no cambian. Con eso el DAG lee los cerros del Postgres local y carga raw, dimensiones, hechos y vista en el schema de Redshift. Las tablas se crean solas en la primera corrida.

Para comprobar la conexión antes de correr el DAG:

```
make probar-warehouse
```

## Makefile

Atajos para los comandos más usados (`make ayuda` los lista):

| Comando | Qué hace |
|---|---|
| `make levantar` / `make bajar` | levanta o apaga los contenedores |
| `make chequeos` | ruff, mypy y pytest |
| `make tests-db` | pytest contra el Postgres de Docker, aunque el warehouse sea Redshift |
| `make probar-warehouse` | muestra la base y el schema del warehouse configurado |
| `make backfill DESDE=2026-12-07 HASTA=2026-12-10` | reprocesa un rango de fechas |
| `make mejores-dias` | consulta la vista de mejores días en el warehouse configurado |
| `make psql` | consola en el Postgres local |

En Windows, `make` se instala con `choco install make` y los comandos se corren desde Git Bash.

## Desarrollo

```
python -m venv .venv
pip install -e ".[dev]"

ruff check .   # linter y docstrings
mypy           # tipos
pytest         # tests
```

Los tests de carga y del catálogo necesitan un Postgres y se saltean si no encuentran las variables `WAREHOUSE_*` y `CATALOG_DB_*`. Para correrlos contra el de Docker:

```
docker compose up -d postgres-datos
make tests-db
```

Trabajan en un schema propio (`pruebas_carga`) que borran al terminar. Por eso `make tests-db` los apunta siempre al Postgres local con el usuario del catálogo, aunque el `.env` tenga Redshift como warehouse: en Redshift no hay permiso para crear schemas.

El CI de GitHub Actions corre estos mismos chequeos en cada PR (con un Postgres descartable para los tests de carga) y además pasa gitleaks por todo el historial, para que no se cuele ninguna credencial.
