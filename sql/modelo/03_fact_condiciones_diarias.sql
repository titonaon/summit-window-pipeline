DELETE FROM fact_condiciones_diarias WHERE fecha BETWEEN %(desde)s AND %(hasta)s;

INSERT INTO fact_condiciones_diarias (
    id_cerro, fecha, temperatura_min, temperatura_max, viento_promedio, rafaga_max, nevada_total,
    visibilidad_promedio, isoterma_0_min, horas_de_luz, criterios_cumplidos, indice
)
WITH por_dia AS (
    SELECT
        cerro,
        CAST(fecha_hora AS DATE) AS fecha,
        MIN(temperatura) AS temperatura_min,
        MAX(temperatura) AS temperatura_max,
        AVG(viento) AS viento_promedio,
        MAX(rafagas) AS rafaga_max,
        SUM(nevada) AS nevada_total,
        -- El promedio y no el mínimo: casi todos los días hay alguna hora con niebla
        AVG(visibilidad) AS visibilidad_promedio,
        MIN(isoterma_0) AS isoterma_0_min
    FROM raw_clima_horario
    WHERE CAST(fecha_hora AS DATE) BETWEEN %(desde)s AND %(hasta)s
    GROUP BY cerro, CAST(fecha_hora AS DATE)
),

con_criterios AS (
    SELECT
        p.*,
        d.horas_de_luz,
        -- Un dato faltante cuenta como criterio no cumplido
        CASE WHEN p.rafaga_max <= %(rafaga_max)s THEN 1 ELSE 0 END
        + CASE WHEN p.nevada_total <= %(nevada_max)s THEN 1 ELSE 0 END
        + CASE WHEN p.visibilidad_promedio >= %(visibilidad_min)s THEN 1 ELSE 0 END
        + CASE WHEN p.temperatura_min >= %(temperatura_min)s THEN 1 ELSE 0 END AS criterios_cumplidos
    FROM por_dia p
    LEFT JOIN raw_clima_diario d ON d.cerro = p.cerro AND d.fecha = p.fecha
)

SELECT
    c.id_cerro,
    k.fecha,
    k.temperatura_min,
    k.temperatura_max,
    k.viento_promedio,
    k.rafaga_max,
    k.nevada_total,
    k.visibilidad_promedio,
    k.isoterma_0_min,
    k.horas_de_luz,
    k.criterios_cumplidos,
    CASE
        WHEN k.criterios_cumplidos = 4 THEN 'apto'
        WHEN k.criterios_cumplidos = 3 THEN 'dudoso'
        ELSE 'no apto'
    END
FROM con_criterios k
JOIN dim_cerro c ON c.nombre = k.cerro;
