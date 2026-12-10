CREATE SCHEMA IF NOT EXISTS catalogo;

CREATE TABLE IF NOT EXISTS catalogo.cerros (
    id_cerro   SERIAL        PRIMARY KEY,
    nombre     VARCHAR(50)   NOT NULL UNIQUE,
    provincia  VARCHAR(50)   NOT NULL,
    altura_m   INTEGER       NOT NULL,
    latitud    NUMERIC(8, 5) NOT NULL,
    longitud   NUMERIC(8, 5) NOT NULL,
    activo     BOOLEAN       NOT NULL DEFAULT TRUE
);

INSERT INTO catalogo.cerros (nombre, provincia, altura_m, latitud, longitud) VALUES
    ('Fitz Roy',  'Santa Cruz', 3405, -49.27140, -73.04310),
    ('Aconcagua', 'Mendoza',    6961, -32.65320, -70.01090),
    ('Lanín',     'Neuquén',    3747, -39.63720, -71.50020),
    ('Tronador',  'Río Negro',  3478, -41.15690, -71.88530),
    ('Champaquí', 'Córdoba',    2790, -31.98860, -64.93610)
ON CONFLICT (nombre) DO NOTHING;
