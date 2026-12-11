"""Chequeos de calidad de las tablas extraídas, antes de cargarlas."""

import logging

import pandas as pd

logger = logging.getLogger(__name__)

Rango = tuple[float, float]

CLAVES = {
    "horaria": ["cerro", "fecha_hora"],
    "diaria": ["cerro", "fecha"],
}

# Rangos amplios a propósito: buscan valores imposibles, no días raros
RANGOS: dict[str, dict[str, Rango]] = {
    "horaria": {
        "temperatura": (-60, 50),
        "viento": (0, 300),
        "rafagas": (0, 400),
        "nevada": (0, 50),
        "visibilidad": (0, 100_000),
        "isoterma_0": (0, 10_000),
    },
    "diaria": {"horas_de_luz": (0, 24)},
}


class DatosInvalidos(Exception):
    """La tabla tiene problemas que no deberían llegar al warehouse."""


def buscar_problemas(tabla: pd.DataFrame, claves: list[str], rangos: dict[str, Rango]) -> list[str]:
    """Lista legible de los problemas encontrados; vacía si la tabla está bien."""
    if tabla.empty:
        return ["la tabla está vacía"]

    problemas = []
    sin_clave = int(tabla[claves].isna().any(axis=1).sum())
    if sin_clave:
        problemas.append(f"{sin_clave} filas sin {' o '.join(claves)}")

    duplicadas = int(tabla.duplicated(subset=claves).sum())
    if duplicadas:
        problemas.append(f"{duplicadas} filas repetidas por {' y '.join(claves)}")

    for columna, (minimo, maximo) in rangos.items():
        fuera = int((tabla[columna].notna() & ~tabla[columna].between(minimo, maximo)).sum())
        if fuera:
            problemas.append(f"{fuera} valores de {columna} fuera de [{minimo}, {maximo}]")
    return problemas


def validar(tabla: pd.DataFrame, nombre: str) -> None:
    """Corta con `DatosInvalidos` si hay claves nulas, filas repetidas o valores imposibles."""
    problemas = buscar_problemas(tabla, CLAVES[nombre], RANGOS[nombre])
    if problemas:
        raise DatosInvalidos(f"Tabla {nombre}: " + "; ".join(problemas))

    # Un faltante suelto en una medición no frena la carga: el índice ya lo toma como criterio no cumplido
    faltantes = tabla[list(RANGOS[nombre])].isna().sum()
    for columna, cantidad in faltantes[faltantes > 0].items():
        logger.warning("Tabla %s: %d valores faltantes en %s", nombre, cantidad, columna)
