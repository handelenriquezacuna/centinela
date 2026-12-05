"""H-18 · El detalle de alerta contra MongoDB de verdad.

Base desechable armada con las colecciones sembradas de `antifraude` (clientes, cuentas,
perfiles, transacciones, agentes, catalogo de reglas, politica y ALR-001), los
validadores reales de `alertas` y `casos`, y la migracion 001 corrida tal cual.
Sostiene:

- el detalle de ALR-001 tras migrar muestra las 3 reglas con su explicacion, la suma 75 y
  el corte CRITICA, el perfil y la transaccion con hora de Costa Rica;
- una transicion completa nueva -> en_revision -> escalada por la API crea el caso
  en la misma transaccion y el historial queda agregado, en orden.
"""

from __future__ import annotations

import asyncio
import os
import shutil
import subprocess
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import pytest
import pytest_asyncio
from asgi_lifespan import LifespanManager
from httpx import ASGITransport, AsyncClient

from app.main import crear_aplicacion
from app.nucleo.config import Ajustes, obtener_ajustes
from app.repos.esquemas import obtener_validadores, recrear_con_validador
from pruebas.conftest import BASE_SEMILLA, saltar_o_fallar
from pruebas.sesiones import encabezados_de

pytestmark = pytest.mark.mongo

RAIZ = Path(__file__).resolve().parents[2]
SCRIPT = RAIZ / "scripts" / "migraciones" / "001-alertas-v1-a-v2.js"
BASE_DE_TRABAJO = BASE_SEMILLA  # semilla propia de las pruebas, no `antifraude`
BASE_DETALLE = "antifraude_pruebas_detalle"
COPIADAS = (
    "clientes",
    "cuentas",
    "perfiles_comportamiento",
    "transacciones",
    "agentes",
    "reglas_deteccion",
    "politica_deteccion",
)


@pytest_asyncio.fixture
async def base_detalle(base_mongo: Any) -> AsyncIterator[Any]:
    cliente = base_mongo.client
    trabajo = cliente[BASE_DE_TRABAJO]
    validadores = await obtener_validadores(trabajo)
    if not {"alertas", "casos"} <= set(validadores):
        saltar_o_fallar("sin validador de alertas y casos en antifraude; correr 01-colecciones.js")

    await cliente.drop_database(BASE_DETALLE)
    base = cliente[BASE_DETALLE]
    for nombre in ("alertas", "casos"):
        await recrear_con_validador(base, nombre, validadores[nombre])
    for nombre in COPIADAS:
        documentos = await trabajo[nombre].find({}).to_list(length=None)
        if not documentos:
            saltar_o_fallar(f"{BASE_DE_TRABAJO}.{nombre} vacia: la semilla de pruebas no cargo")
        await base[nombre].insert_many(documentos)
    alerta = await trabajo["alertas"].find_one({"_id": "ALR-001"})
    if alerta is None or alerta["esquema_version"] != 1:
        saltar_o_fallar("ALR-001 sembrada en v1 no esta en antifraude")
    # Una segunda alerta, sin resolver, para recorrer la maquina de estados.
    nueva = {
        **alerta,
        "_id": "ALR-002",
        "estado": "nueva",
        "historial": [
            {
                "accion": "nueva",
                "agente_id": None,
                "fecha": alerta["fecha_creacion"],
                "nota": "Alerta creada por el motor de deteccion",
            }
        ],
    }
    del nueva["agente_id"]
    await base["alertas"].insert_many([alerta, nueva])
    try:
        yield base
    finally:
        await cliente.drop_database(BASE_DETALLE)


async def _migrar(ajustes: Ajustes) -> None:
    mongosh = shutil.which("mongosh")
    if mongosh is None:
        saltar_o_fallar("mongosh no esta en el PATH; la migracion se corre con mongosh")
    resultado = await asyncio.to_thread(
        subprocess.run,
        [
            mongosh,
            ajustes.mongo.uri,
            "--quiet",
            "--eval",
            f'var BASE_MIGRACION="{BASE_DETALLE}"',
            "--file",
            str(SCRIPT),
        ],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert resultado.returncode == 0, resultado.stderr + resultado.stdout


@pytest_asyncio.fixture
async def http(ajustes: Ajustes, base_detalle: Any) -> AsyncIterator[AsyncClient]:
    await _migrar(ajustes)
    os.environ["CENTINELA_MONGO__BASE"] = BASE_DETALLE
    obtener_ajustes.cache_clear()
    try:
        async with LifespanManager(crear_aplicacion()) as gestionada, AsyncClient(
            headers=encabezados_de(),
            transport=ASGITransport(app=gestionada.app), base_url="http://pruebas"
        ) as cliente_http:
            yield cliente_http
    finally:
        os.environ.pop("CENTINELA_MONGO__BASE", None)
        obtener_ajustes.cache_clear()


@pytest.mark.asyncio
async def prueba_detalle_de_alr_001_tras_migrar(http: AsyncClient) -> None:
    respuesta = await http.get("/api/v1/alertas/ALR-001/detalle")
    assert respuesta.status_code == 200
    detalle = respuesta.json()
    assert detalle["es_v2"] is True and detalle["aviso_v1"] is None
    puntaje = detalle["puntaje"]
    assert {f["codigo"] for f in puntaje["filas"]} >= {"R-01", "R-03", "R-05"}
    assert puntaje["suma"] == 75
    alcanzado = [c for c in puntaje["cortes"] if c["alcanzado"]]
    assert [c["severidad"] for c in alcanzado] == ["CRITICA"]
    assert detalle["politica"]["politica_id"] == "POL-001"
    assert detalle["transaccion"]["monto_crc"] == 280_000
    assert detalle["cliente"]["nombre"] == "María Rodríguez Vargas"
    # 04:47Z; la SPA lo presenta como 22:47 del dia anterior en Costa Rica.
    assert detalle["transaccion"]["fecha"].startswith("2026-09-25T04:47")
    assert detalle["perfil"] is not None
    assert detalle["nombres_agentes"]["AGT-001"] == "José Solís"
    assert detalle["alerta"]["estado"] == "confirmada" and detalle["caso_id"] is None
    assert detalle["acciones"] == []  # terminal: sin acciones


@pytest.mark.asyncio
async def prueba_nueva_en_revision_escalada_crea_el_caso(
    http: AsyncClient, base_detalle: Any
) -> None:
    ruta = "/api/v1/alertas/ALR-002/transiciones"
    tomada = await http.post(
        ruta,
        json={"destino": "en_revision", "estado_esperado": "nueva"},
        headers=encabezados_de("agente", "AGT-002"),
    )
    assert tomada.status_code == 200
    assert tomada.json()["alerta"]["estado"] == "en_revision"

    # Otro agente no la resuelve: 409, sin caso.
    ajeno = await http.post(
        ruta,
        json={"destino": "escalada", "estado_esperado": "en_revision"},
        headers=encabezados_de("agente", "AGT-001"),
    )
    assert ajeno.status_code == 409 and "AGT-002" in ajeno.text
    assert await base_detalle["casos"].find_one({"_id": "CAS-002"}) is None

    escalada = await http.post(
        ruta,
        json={"destino": "escalada", "nota": "sospecha de mula", "estado_esperado": "en_revision"},
        headers=encabezados_de("agente", "AGT-002"),
    )
    assert escalada.status_code == 200
    assert escalada.json()["caso_id"] == "CAS-002"

    caso = await base_detalle["casos"].find_one({"_id": "CAS-002"})
    assert caso is not None and caso["alertas"] == ["ALR-002"]
    alerta = await base_detalle["alertas"].find_one({"_id": "ALR-002"})
    assert alerta["estado"] == "escalada"
    assert [h["accion"] for h in alerta["historial"]] == ["nueva", "en_revision", "escalada"]

    detalle = (await http.get("/api/v1/alertas/ALR-002/detalle")).json()
    assert detalle["caso_id"] == "CAS-002"
    assert detalle["alerta"]["historial"][-1]["nota"] == "sospecha de mula"
    assert detalle["acciones"] == []
