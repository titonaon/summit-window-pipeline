# Plan de trabajo

Cómo voy a ir armando el proyecto. Voy por partes: cada parte tiene su rama y entra a `main` por Pull Request, así cada cambio queda revisado y con los tests pasando.

## Forma de trabajo

- Una rama por parte (`feat/...`, `docs/...`).
- Commits chicos, uno por cada cosa que funciona.
- El PR lleva una descripción de qué cambia y cómo probarlo.
- No se mergea nada con el CI en rojo.
- Nada de credenciales en el repo: todo va en el `.env`, que no se sube.

## Partes

### 1. Extracción
- [x] Función para consultar Open-Meteo por coordenadas y rango de fechas
- [x] Pasar los datos horarios a un DataFrame
- [x] Pasar los datos diarios (amanecer, atardecer, horas de luz) a otro DataFrame
- [x] Reintentos y manejo de errores en la consulta

### 2. Tests y CI
- [x] Tests unitarios de las transformaciones con pytest
- [x] Workflow de GitHub Actions que corre ruff, mypy y pytest en cada PR
- [x] gitleaks en el CI para no subir credenciales

### 3. Entorno con Docker
- [ ] `docker-compose.yml` con Airflow y Postgres
- [ ] Postgres auxiliar con la tabla de cerros (nombre, provincia, altura, coordenadas)
- [ ] Probar que todo levanta con `docker compose up`

### 4. Carga
- [ ] Guardar cada extracción en Parquet (staging)
- [ ] Cargar los datos crudos en la capa raw del warehouse
- [ ] Borrar la ventana antes de insertar, para poder correr dos veces el mismo día sin duplicar

### 5. DAG
- [ ] DAG diario que lee los cerros, extrae, guarda en Parquet y carga en raw
- [ ] Usar `data_interval_start` / `data_interval_end` para la ventana de cada corrida
- [ ] Reintentos en las tareas
- [ ] Probar un backfill de varios días

### 6. Modelo
- [ ] `dim_cerro` y `dim_fecha`
- [ ] `fact_condiciones_diarias`: un registro por cerro y día, con las métricas del día
- [ ] Índice de día apto para trekking
- [ ] Vista `vw_mejores_dias`

### 7. Calidad y configuración
- [ ] Checks de nulos, rangos y duplicados antes de cargar
- [ ] Umbrales del índice en Airflow Variables
- [ ] Makefile con los comandos más usados

### 8. Redshift
- [ ] Crear el warehouse en Redshift Serverless
- [ ] Apuntar el pipeline desde el `.env`
- [ ] Correr el DAG de punta a punta

### 9. Cierre
- [ ] Completar el README con cómo correrlo y las decisiones tomadas
- [ ] Revisar que todo funcione desde un clone limpio
- [ ] Grabar la demo y sumar el link al README
