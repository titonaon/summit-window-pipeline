-- Solo agrega las fechas nuevas de la ventana: las que ya están no cambian nunca
INSERT INTO dim_fecha (fecha, anio, mes, dia, dia_semana, es_fin_de_semana)
SELECT
    fecha,
    EXTRACT(YEAR FROM fecha),
    EXTRACT(MONTH FROM fecha),
    EXTRACT(DAY FROM fecha),
    -- dow va de 0 (domingo) a 6 (sábado) tanto en Postgres como en Redshift
    CASE EXTRACT(DOW FROM fecha)
        WHEN 0 THEN 'domingo'
        WHEN 1 THEN 'lunes'
        WHEN 2 THEN 'martes'
        WHEN 3 THEN 'miércoles'
        WHEN 4 THEN 'jueves'
        WHEN 5 THEN 'viernes'
        ELSE 'sábado'
    END,
    EXTRACT(DOW FROM fecha) IN (0, 6)
FROM (
    -- Salen de los datos horarios, igual que los hechos, para que ningún hecho quede sin su fecha
    SELECT DISTINCT CAST(fecha_hora AS DATE) AS fecha
    FROM raw_clima_horario
    WHERE CAST(fecha_hora AS DATE) BETWEEN %(desde)s AND %(hasta)s
) nuevas
WHERE NOT EXISTS (SELECT 1 FROM dim_fecha d WHERE d.fecha = nuevas.fecha);
