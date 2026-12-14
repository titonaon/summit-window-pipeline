.PHONY: ayuda levantar bajar logs chequeos tests tests-db probar-warehouse backfill mejores-dias psql

PSQL = docker compose exec postgres-datos psql -U summit -d summit
PYTHON_AIRFLOW = docker compose exec airflow python -c

ayuda:
	@echo "make levantar                       levanta Airflow y los Postgres"
	@echo "make bajar                          apaga los contenedores"
	@echo "make logs                           sigue los logs de Airflow"
	@echo "make chequeos                       ruff, mypy y pytest"
	@echo "make tests-db                       pytest contra el Postgres de Docker"
	@echo "make probar-warehouse               prueba la conexión al warehouse configurado"
	@echo "make backfill DESDE=... HASTA=...   reprocesa un rango de fechas (AAAA-MM-DD)"
	@echo "make mejores-dias                   consulta la vista de mejores días"
	@echo "make psql                           abre una consola en el Postgres local"

levantar:
	docker compose up -d

bajar:
	docker compose down

logs:
	docker compose logs -f airflow

chequeos:
	ruff check .
	mypy
	pytest

tests:
	pytest

# Siempre contra el Postgres local, aunque el .env apunte a Redshift: los tests crean y borran schemas
tests-db:
	set -a; . ./.env; set +a; \
	WAREHOUSE_HOST=localhost WAREHOUSE_PORT=5433 WAREHOUSE_DB=$$CATALOG_DB_NAME \
	WAREHOUSE_USER=$$CATALOG_DB_USER WAREHOUSE_PASSWORD=$$CATALOG_DB_PASSWORD \
	CATALOG_DB_HOST=localhost CATALOG_DB_PORT=5433 pytest

probar-warehouse:
	$(PYTHON_AIRFLOW) "from summit_window.warehouse import conectar_warehouse; \
	cursor = conectar_warehouse().cursor(); cursor.execute('SELECT current_database(), current_schema()'); \
	print(cursor.fetchone())"

backfill:
	@test -n "$(DESDE)" -a -n "$(HASTA)" || (echo "Uso: make backfill DESDE=2026-12-07 HASTA=2026-12-10" && exit 1)
	docker compose exec airflow airflow backfill create --dag-id clima_cerros \
		--from-date $(DESDE) --to-date $(HASTA) --reprocess-behavior completed

# Pasa por Airflow para consultar el warehouse que diga el .env, sea el local o Redshift
mejores-dias:
	$(PYTHON_AIRFLOW) "import pandas as pd; from summit_window.warehouse import conectar_warehouse; \
	cursor = conectar_warehouse().cursor(); cursor.execute('SELECT * FROM vw_mejores_dias ORDER BY fecha, cerro'); \
	print(pd.DataFrame(cursor.fetchall(), columns=[c.name for c in cursor.description]).to_string())"

psql:
	$(PSQL)
