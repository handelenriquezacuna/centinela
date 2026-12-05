"""Formatos de Costa Rica del portal: un filtro por concepto, probado sin servidor."""

from __future__ import annotations

import pytest

from app.api.formatos import colones, decimal


@pytest.mark.parametrize(
    ("valor", "esperado"),
    [(750_000, "₡750.000"), (0, "₡0"), (999, "₡999"), (1_234_567, "₡1.234.567"), (-5_000, "-₡5.000")],
)
def prueba_colones_usa_simbolo_y_punto_de_miles(valor: int, esperado: str) -> None:
    assert colones(valor) == esperado


@pytest.mark.parametrize("valor", [None, "750000", 12.5, True])
def prueba_colones_solo_acepta_enteros(valor: object) -> None:
    assert colones(valor) == ""


def prueba_los_decimales_llevan_coma() -> None:
    assert decimal(11.2, 1) == "11,2"
    assert decimal(16.59) == "16,6"
    assert decimal(3, 0) == "3"

