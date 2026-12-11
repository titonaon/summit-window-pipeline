CREATE TABLE IF NOT EXISTS dim_cerro (
    id_cerro   INTEGER           NOT NULL PRIMARY KEY,
    nombre     VARCHAR(50)       NOT NULL,
    provincia  VARCHAR(50)       NOT NULL,
    altura_m   INTEGER           NOT NULL,
    latitud    DOUBLE PRECISION  NOT NULL,
    longitud   DOUBLE PRECISION  NOT NULL,
    activo     BOOLEAN           NOT NULL
);

CREATE TABLE IF NOT EXISTS dim_fecha (
    fecha             DATE         NOT NULL PRIMARY KEY,
    anio              SMALLINT     NOT NULL,
    mes               SMALLINT     NOT NULL,
    dia               SMALLINT     NOT NULL,
    dia_semana        VARCHAR(10)  NOT NULL,
    es_fin_de_semana  BOOLEAN      NOT NULL
);

CREATE TABLE IF NOT EXISTS fact_condiciones_diarias (
    id_cerro              INTEGER           NOT NULL,
    fecha                 DATE              NOT NULL,
    temperatura_min       DOUBLE PRECISION,
    temperatura_max       DOUBLE PRECISION,
    viento_promedio       DOUBLE PRECISION,
    rafaga_max            DOUBLE PRECISION,
    nevada_total          DOUBLE PRECISION,
    visibilidad_promedio  DOUBLE PRECISION,
    isoterma_0_min        DOUBLE PRECISION,
    horas_de_luz          DOUBLE PRECISION,
    criterios_cumplidos   SMALLINT          NOT NULL,
    indice                VARCHAR(10)       NOT NULL,
    PRIMARY KEY (id_cerro, fecha)
);

CREATE OR REPLACE VIEW vw_mejores_dias AS
SELECT
    c.nombre AS cerro,
    c.provincia,
    f.fecha,
    d.dia_semana,
    d.es_fin_de_semana,
    f.indice,
    f.criterios_cumplidos,
    f.rafaga_max,
    f.nevada_total,
    f.visibilidad_promedio,
    f.temperatura_min,
    f.temperatura_max,
    f.horas_de_luz
FROM fact_condiciones_diarias f
JOIN dim_cerro c ON c.id_cerro = f.id_cerro
JOIN dim_fecha d ON d.fecha = f.fecha
WHERE f.indice IN ('apto', 'dudoso');
