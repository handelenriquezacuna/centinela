"""Tablero (H-20): el resumen del rollup y la geometria de sus graficos. Sin Mongo.

Las pantallas las dibuja la SPA; lo que el servidor calcula y se prueba aqui es el resumen
(`app/repos/tablero.resumir`) y los graficos (`app/api/graficos`). La respuesta HTTP del
tablero esta en `prueba_lecturas_portal.py`.
"""

from __future__ import annotations

from app.api.graficos import barras_horizontales, columnas_por_hora
from app.repos.tablero import resumir
from pruebas.dobles.repo_tablero_falso import documentos_con_comparacion


def prueba_resumir_ancla_el_periodo_en_el_ultimo_rollup() -> None:
    resumen = resumir(documentos_con_comparacion(), 2)
    assert resumen["periodo_actual"] == {"desde": "2026-11-18", "hasta": "2026-11-19"}
    assert resumen["periodo_previo"] == {"desde": "2026-11-16", "hasta": "2026-11-17"}
    assert resumen["severidad"]["CRITICA"]["delta"] == 3  # 5 contra 2
    assert resumen["actual"]["por_agente"] == {"AGT-001": 9, "AGT-002": 6}
    assert resumir([], 7) == {"vacio": True, "dias": 7}


def prueba_las_barras_chicas_no_desaparecen() -> None:
    grafico = barras_horizontales([("a", 1000, "x"), ("b", 1, "x"), ("c", 0, "x")])
    assert [f["ancho"] for f in grafico["filas"]][1:] == [2, 0]
    assert columnas_por_hora({"00": 0, "01": 1})["columnas"][1]["alto"] == 120
