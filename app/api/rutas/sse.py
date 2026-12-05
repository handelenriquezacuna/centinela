"""El canal SSE de alertas: `GET /api/v1/alertas/eventos`.

Es una ruta delgada a proposito. Todo lo que decide el contrato del canal esta en
`app/api/canal.py` (nombres de evento, token como `id`, resincronizacion), el cuerpo JSON
en `app/api/canal_json.py` y lo que consulta la base en `app/repos/flujo_alertas.py`. Aqui
solo se envuelve el generador en una respuesta de tipo `text/event-stream`.

Por que SSE y no WebSocket: el flujo es de una sola direccion -el servidor empuja
alertas, el navegador no manda nada por ese canal- y SSE trae la reconexion y el
`Last-Event-ID` de serie en el navegador. Con WebSocket habria que escribir a mano la
reconexion, el reintento progresivo y la reanudacion, para una conexion que nunca
necesita hablar de vuelta.

La SPA (H-17) se conecta con `EventSource("/api/v1/alertas/eventos")` y, ante
`resincronizar`, vuelve a pedir su cola a `GET /api/v1/alertas`.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Header, Query, status
from sse_starlette import EventSourceResponse

from app.api.canal_json import eventos_json
from app.api.dependencias import AjustesDep, FlujoAlertasDep
from app.api.errores import respuestas_documentadas

enrutador = APIRouter(tags=["alertas"])


@enrutador.get(
    "/alertas/eventos",
    summary="Canal SSE de alertas, leyendo el change stream de la coleccion (eventos JSON)",
    response_class=EventSourceResponse,
    responses={
        status.HTTP_200_OK: {
            "description": (
                "Flujo `text/event-stream`, cambios de la coleccion `alertas`. "
                "Eventos: `alerta` (`{formato, operacion, alerta}`, con el "
                "token de reanudacion como `id`) y `resincronizar` (`{formato, motivo}`: "
                "pedir la lista de nuevo). Formato en docs/06-plataforma.md."
            ),
            "content": {"text/event-stream": {}},
        },
        **respuestas_documentadas(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            status.HTTP_500_INTERNAL_SERVER_ERROR,
        ),
    },
)
async def eventos_de_alertas_json(
    ajustes: AjustesDep,
    flujo: FlujoAlertasDep,
    last_event_id: Annotated[
        str | None,
        Header(
            alias="Last-Event-ID",
            description="Token de reanudacion del ultimo evento que el cliente recibio",
        ),
    ] = None,
    ultimo_evento: Annotated[
        str | None,
        Query(description="Mismo valor que la cabecera Last-Event-ID, para curl"),
    ] = None,
) -> EventSourceResponse:
    """Abre el canal y lo mantiene abierto hasta que el cliente se va.

    Sobre la reanudacion: el navegador guarda el `id` del ultimo evento que recibio y lo
    devuelve en `Last-Event-ID` al reconectar. El canal reabre el change stream con
    `resumeAfter` y ese token, con el mismo pipeline y las mismas opciones. Lo que se
    promete no es reproducir cada evento historico: es reconstruir el estado de la cola.
    Si el token ya no sirve llega `resincronizar` y la SPA vuelve a pedir su cola completa.

    El `ping` manda un comentario cada `canal.ping_segundos`, para que un proxy no cierre
    una conexion sin trafico cuando no hay alertas.
    """
    return EventSourceResponse(
        eventos_json(
            flujo,
            id_ultimo_evento=last_event_id or ultimo_evento,
            reintento_ms=ajustes.canal.reintento_ms,
        ),
        ping=ajustes.canal.ping_segundos,
    )
