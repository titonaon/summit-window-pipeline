-- Sin schema: se crean en el que fija WAREHOUSE_SCHEMA con search_path, así el mismo script sirve en Postgres y en Redshift

CREATE TABLE IF NOT EXISTS raw_clima_horario (
    cerro        VARCHAR(50)       NOT NULL,
    fecha_hora   TIMESTAMP         NOT NULL,
    temperatura  DOUBLE PRECISION,
    viento       DOUBLE PRECISION,
    rafagas      DOUBLE PRECISION,
    nevada       DOUBLE PRECISION,
    visibilidad  DOUBLE PRECISION,
    isoterma_0   DOUBLE PRECISION,
    cargado_en   TIMESTAMP         NOT NULL
);

CREATE TABLE IF NOT EXISTS raw_clima_diario (
    cerro         VARCHAR(50)       NOT NULL,
    fecha         DATE              NOT NULL,
    amanecer      TIMESTAMP,
    atardecer     TIMESTAMP,
    horas_de_luz  DOUBLE PRECISION,
    cargado_en    TIMESTAMP         NOT NULL
);
