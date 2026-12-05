"""Los formatos y la regla de destino del portal, iguales en Python y en la SPA (T-61).

Los casos viven en `frontend/src/formatos.casos.json`. Los montos y decimales los formatean
las dos implementaciones (`app/api/formatos.py` aqui, `frontend/src/formatos.ts` en
Vitest): si alguien cambia una sola, una de las dos compuertas falla. Fechas, porcentajes,
etiquetas y la regla de destino ya solo existen en la SPA y los prueba Vitest.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from app.api.formatos import colones, decimal

FRONTEND = Path(__file__).resolve().parents[2] / "frontend" / "src"
FORMATOS = json.loads((FRONTEND / "formatos.casos.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("caso", FORMATOS["colones"], ids=str)
def prueba_colones(caso: dict[str, Any]) -> None:
    assert colones(caso["entrada"]) == caso["salida"]


@pytest.mark.parametrize("caso", FORMATOS["decimal"], ids=str)
def prueba_decimal(caso: dict[str, Any]) -> None:
    assert decimal(caso["entrada"]) == caso["salida"]

