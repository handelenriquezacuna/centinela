"""Aprobar propuestas de la red y dar de baja (T-51, D-41): contrato HTTP con dobles. Sin Mongo.

El detalle contra Mongo de verdad (la entrada vigente, el borrado real, R-07 en la
siguiente transaccion) esta en `pruebas/integracion/prueba_listas_riesgo_mongo.py`.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any

import pytest
import pytest_asyncio
from asgi_lifespan import LifespanManager
from httpx import ASGITransport, AsyncClient

from app.api.dependencias import dep_repo_red_mulas_portal
from app.api.rutas.listas_riesgo import dep_repo_listas_riesgo
from app.main import crear_aplicacion
from app.modelos.alertas import RolAgente
from pruebas.dobles.repo_tablero_falso import (
    RepoListasRiesgoFalso,
    RepoRedMulasFalso,
    red_de_cuatro_saltos,
)
from pruebas.sesiones import encabezados_de

APROBAR = "/api/v1/red-mulas/8712-4455/propuestas/6033-9002"


def _entrada(riesgo_id: str = "RSK-001", cuenta: str = "6033-9001") -> dict[str, Any]:
    return {
        "_id": riesgo_id,
        "cuenta": cuenta,
        "motivo": "Primer salto de una cadena de fragmentacion",
        "fecha_reporte": datetime(2026, 9, 25, 15, tzinfo=UTC),
        "vigente": True,
        "esquema_version": 1,
    }


@pytest_asyncio.fixture
async def listas() -> RepoListasRiesgoFalso:
    return RepoListasRiesgoFalso([_entrada()])


@pytest_asyncio.fixture
async def http(listas: RepoListasRiesgoFalso) -> AsyncIterator[AsyncClient]:
    creada = crear_aplicacion()
    creada.dependency_overrides[dep_repo_listas_riesgo] = lambda: listas
    creada.dependency_overrides[dep_repo_red_mulas_portal] = lambda: RepoRedMulasFalso(
        red_de_cuatro_saltos(), listas
    )
    async with LifespanManager(creada) as gestionada, AsyncClient(
        transport=ASGITransport(app=gestionada.app), base_url="http://pruebas"
    ) as cliente:
        yield cliente


def _como(rol: RolAgente, agente: str = "AGT-002") -> dict[str, str]:
    return encabezados_de(rol, agente)


# ---------------------------------------------------------------------------
# Permisos: el agente recibe 403 y no se escribe nada
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def prueba_el_agente_recibe_403_al_aprobar_y_al_borrar(
    http: AsyncClient, listas: RepoListasRiesgoFalso
) -> None:
    aprobar = await http.post(APROBAR, headers=_como(RolAgente.AGENTE))
    borrar = await http.delete("/api/v1/listas-riesgo/RSK-001", headers=_como(RolAgente.AGENTE))

    for respuesta in (aprobar, borrar):
        assert respuesta.status_code == 403
        assert respuesta.json()["error"]["codigo"] == "prohibido"
    assert [e["_id"] for e in listas.entradas] == ["RSK-001"]
    assert listas.bajas == []


# ---------------------------------------------------------------------------
# Aprobar
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
@pytest.mark.parametrize("rol", [RolAgente.SUPERVISOR, RolAgente.ADMINISTRADOR])
async def prueba_aprobar_crea_la_entrada_con_el_motivo_y_la_fecha_de_ahora(
    http: AsyncClient, listas: RepoListasRiesgoFalso, rol: RolAgente
) -> None:
    antes = datetime.now(UTC)
    respuesta = await http.post(APROBAR, headers=_como(rol, "AGT-003"))

    assert respuesta.status_code == 201
    cuerpo = respuesta.json()
    assert cuerpo["creada"] is True
    entrada = cuerpo["entrada"]
    assert entrada["cuenta"] == "6033-9002" and entrada["vigente"] is True
    assert entrada["motivo"] == "red de mulas desde 8712-4455"
    assert datetime.fromisoformat(entrada["fecha_reporte"]) >= antes
    assert listas.entradas[-1]["aprobo"] == "AGT-003"  # quien aprobo sale de la sesion


@pytest.mark.asyncio
async def prueba_aprobar_dos_veces_no_duplica(
    http: AsyncClient, listas: RepoListasRiesgoFalso
) -> None:
    primera = await http.post(APROBAR, headers=_como(RolAgente.SUPERVISOR))
    segunda = await http.post(APROBAR, headers=_como(RolAgente.SUPERVISOR))

    assert (primera.status_code, segunda.status_code) == (201, 200)
    assert segunda.json()["creada"] is False
    assert segunda.json()["entrada"]["_id"] == primera.json()["entrada"]["_id"]
    assert len([e for e in listas.entradas if e["cuenta"] == "6033-9002"]) == 1


@pytest.mark.asyncio
async def prueba_aprobar_con_una_cuenta_mal_formada_es_422_en_la_forma_unica(
    http: AsyncClient,
) -> None:
    respuesta = await http.post(
        "/api/v1/red-mulas/8712-4455/propuestas/no-es-sinpe", headers=_como(RolAgente.SUPERVISOR)
    )

    assert respuesta.status_code == 422
    assert set(respuesta.json()["error"]) == {"codigo", "mensaje", "detalles"}


# ---------------------------------------------------------------------------
# Dar de baja
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def prueba_dar_de_baja_borra_y_deja_rastro_en_el_log(
    http: AsyncClient, listas: RepoListasRiesgoFalso
) -> None:
    respuesta = await http.delete(
        "/api/v1/listas-riesgo/RSK-001", headers=_como(RolAgente.SUPERVISOR, "AGT-002")
    )

    assert respuesta.status_code == 204 and respuesta.content == b""
    assert listas.entradas == []
    assert listas.bajas == [("RSK-001", "AGT-002")]


@pytest.mark.asyncio
async def prueba_dar_de_baja_algo_que_no_existe_es_404_en_la_forma_unica(
    http: AsyncClient,
) -> None:
    respuesta = await http.delete(
        "/api/v1/listas-riesgo/RSK-777", headers=_como(RolAgente.ADMINISTRADOR)
    )

    assert respuesta.status_code == 404
    error = respuesta.json()["error"]
    assert error["codigo"] == "no_encontrado" and "RSK-777" in error["mensaje"]
    assert set(error) == {"codigo", "mensaje", "detalles"}


@pytest.mark.asyncio
async def prueba_un_identificador_mal_formado_es_422(http: AsyncClient) -> None:
    respuesta = await http.delete("/api/v1/listas-riesgo/xx", headers=_como(RolAgente.SUPERVISOR))

    assert respuesta.status_code == 422


# ---------------------------------------------------------------------------
# Marcar como mula (T-55)
# ---------------------------------------------------------------------------

MARCAR = "/api/v1/listas-riesgo"


@pytest.mark.asyncio
async def prueba_el_agente_no_puede_marcar_por_la_api(
    http: AsyncClient, listas: RepoListasRiesgoFalso
) -> None:
    api = await http.post(
        MARCAR,
        json={"cuenta": "6033-9002", "motivo": "Recibio el dinero"},
        headers=_como(RolAgente.AGENTE),
    )

    assert api.status_code == 403
    assert [e["cuenta"] for e in listas.entradas] == ["6033-9001"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "cuerpo",
    [
        {"cuenta": "6033-9002"},
        {"cuenta": "6033-9002", "motivo": ""},
        {"cuenta": "6033-9002", "motivo": "    "},
        {"cuenta": "6033-9002", "motivo": "x" * 201},
        {"cuenta": "no-es-sinpe", "motivo": "Recibio el dinero"},
        {"cuenta": "6033-9002", "motivo": "Recibio el dinero", "vigente": False},
    ],
)
async def prueba_marcar_por_la_api_con_cuerpo_invalido_es_422(
    http: AsyncClient, listas: RepoListasRiesgoFalso, cuerpo: dict[str, Any]
) -> None:
    respuesta = await http.post(MARCAR, json=cuerpo, headers=_como(RolAgente.SUPERVISOR))

    assert respuesta.status_code == 422
    assert set(respuesta.json()["error"]) == {"codigo", "mensaje", "detalles"}
    assert len(listas.entradas) == 1


@pytest.mark.asyncio
async def prueba_marcar_por_la_api_crea_201_y_es_idempotente(
    http: AsyncClient, listas: RepoListasRiesgoFalso
) -> None:
    cuerpo = {"cuenta": "6033-9002", "motivo": "  Recibio el dinero  "}
    primera = await http.post(MARCAR, json=cuerpo, headers=_como(RolAgente.SUPERVISOR, "AGT-003"))
    segunda = await http.post(MARCAR, json=cuerpo, headers=_como(RolAgente.ADMINISTRADOR))

    assert (primera.status_code, segunda.status_code) == (201, 200)
    assert primera.json()["entrada"]["motivo"] == "Recibio el dinero"
    assert primera.json()["creada"] is True and segunda.json()["creada"] is False
    assert listas.entradas[-1]["aprobo"] == "AGT-003"
    assert len([e for e in listas.entradas if e["cuenta"] == "6033-9002"]) == 1
