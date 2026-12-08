"""Decorador para reintentar funciones que fallan por errores pasajeros."""

import logging
import time
from collections.abc import Callable
from functools import wraps
from typing import Any

logger = logging.getLogger(__name__)


def reintentar(
    excepciones: tuple[type[Exception], ...],
    intentos: int = 3,
    espera: float = 2.0,
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Vuelve a llamar a la función si lanza alguna de `excepciones`, duplicando la espera cada vez."""

    def decorador(funcion: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(funcion)
        def envoltura(*args: Any, **kwargs: Any) -> Any:
            for intento in range(1, intentos + 1):
                try:
                    return funcion(*args, **kwargs)
                except excepciones as error:
                    if intento == intentos:
                        raise
                    pausa = espera * 2 ** (intento - 1)
                    logger.warning(
                        "%s falló (%s). Intento %d de %d, reintento en %.0f s",
                        funcion.__name__, error, intento, intentos, pausa,
                    )
                    time.sleep(pausa)

        return envoltura

    return decorador
