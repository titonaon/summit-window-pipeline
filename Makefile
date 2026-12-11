.PHONY: ayuda levantar bajar logs chequeos tests tests-db backfill mejores-dias psql

PSQL = docker compose exec postgres-datos psql -U summit -d summit

ayuda:
	@echo "make levantar                       levanta Airflow y los Postgres"
	@echo "make bajar                          apaga los contenedores"
	@echo "make logs                           sigue los logs de Airflow"
	@echo "make chequeos                       ruff, mypy y pytest"
	@echo "make tests-db                       pytest contra el Postgres de Docker"
	@echo "make backfill DESDE=... HASTA=...   reprocesa un rango de fechas (AAAA-MM-DD)"
	@echo "make mejores-dias                   consulta la vista de mejores días"
	@echo "make psql                           abre una consola en el Postgres de datos"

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

# Los tests corren desde la máquina, así que apuntan al puerto que expone el contenedor
tests-db:
	set -a; . ./.env; set +a; \
	WAREHOUSE_HOST=localhost WAREHOUSE_PORT=5433 CATALOG_DB_HOST=localhost CATALOG_DB_PORT=5433 pytest

backfill:
	@test -n "$(DESDE)" -a -n "$(HASTA)" || (echo "Uso: make backfill DESDE=2026-12-07 HASTA=2026-12-10" && exit 1)
	docker compose exec airflow airflow backfill create --dag-id clima_cerros \
		--from-date $(DESDE) --to-date $(HASTA) --reprocess-behavior completed

mejores-dias:
	$(PSQL) -c "SELECT * FROM vw_mejores_dias ORDER BY fecha, cerro"

psql:
	$(PSQL)
