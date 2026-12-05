"""Formatos de Costa Rica para el portal: un solo lugar, usado por la API JSON.

La base guarda dinero como entero y fechas en UTC; aca se traduce al presentar:

- montos: `₡750.000` (punto de miles, nunca centimos: SINPE Movil no los opera);
- decimales: coma decimal (`11,2`);
- antiguedad del rezago de D1 en palabras (`2 min`).

Las fechas y las etiquetas de estado las formatea la SPA (`frontend/src/formatos.ts`).
"""

from __future__ import annotations

from typing import Any


def colones(valor: Any) -> str:
    """Colones enteros como `₡750.000`. Vacio si no es un entero."""
    if not isinstance(valor, int) or isinstance(valor, bool):
        return ""
    signo = "-" if valor < 0 else ""
    return f"{signo}₡{abs(valor):,}".replace(",", ".")


def decimal(valor: Any, decimales: int = 1) -> str:
    """Un numero con coma decimal: `11,2`."""
    if not isinstance(valor, (int, float)) or isinstance(valor, bool):
        return ""
    return f"{valor:.{decimales}f}".replace(".", ",")


def antiguedad_legible(segundos: float | None) -> str:
    """`125.0` -> `2 min`; el aviso dice cuanto falta para que D1 se ponga al dia."""
    if segundos is None:
        return ""
    total = max(1, int(segundos))
    if total < 60:
        return f"{total} s"
    if total < 3600:
        return f"{total // 60} min"
    if total < 86400:
        return f"{total // 3600} h"
    return f"{total // 86400} d"
