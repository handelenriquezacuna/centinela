# Centinela — Monitoreo de fraude SINPE en tiempo real

> Plataforma donde un agente de fraude ve las transferencias SINPE Móvil según
> ocurren, y actúa sobre las que el motor marca como probable estafa de vishing
> antes de que el dinero salga del sistema.

**Estado para la entrega final (7 dic 2026).**

- **Datos:** 13 colecciones con validador `$jsonSchema` (11 de dominio y 2 de operación),
  3 vistas, índices verificados con `explain`, migraciones de esquema reejecutables y
  generador sintético. Replica set `rsfraude` de 3 nodos con autenticación por keyFile,
  usuarios de base de datos por rol y escrituras con `w: majority`.
- **Detección:** seis reglas que viven en la base, con política de severidad versionada.
  Tres disparadores sobre change streams: D1 detecta, D2 avisa por correo al equipo y por
  SMS al cliente ("¿Fuiste tú?") y D3 materializa indicadores con `$merge`. Red de
  cuentas mula con `$graphLookup`.
- **Portal:** SPA React con tiempo real por SSE y tres roles (agente, supervisor y
  administrador). Incluye panel, detalle con barra de decisión, búsqueda forense, red de
  mulas, tablero, reglas, notificaciones, respaldos, usuarios y bitácora de auditoría.
- **Procedimientos en mongosh:** `scripts/procedimientos/` 01 a 06, incluido el
  comparativo de map-reduce y la bitácora con `$unionWith`.
- **Pendiente:** H-27 (archivado del histórico).

Los contratos de datos y las reglas de arquitectura están en
[06 · Plataforma](docs/06-plataforma.md). **Leerlo antes de escribir un documento.**

## Cómo probarlo

Desde cero, en macOS o Windows. Hace falta **uv**, **Docker Desktop** y **Node 26.8.1**
(la versión de `frontend/.nvmrc`; Node solo construye el portal, no corre en ejecución).

```
python tareas.py instalar     # entorno con uv (Python 3.13, versiones del lock)
python tareas.py front        # portal: npm ci + build de la SPA en app/estaticos/spa/
python tareas.py arriba       # replica set rsfraude en Docker (construye la SPA si faltara)
python tareas.py datos-demo   # siembra y conjunto de demo
python tareas.py usuarios --agente AGT-001 --rol supervisor   # contraseña para entrar
python tareas.py dev          # uvicorn app.main:app en http://127.0.0.1:8000
```

Abrir **http://127.0.0.1:8000**: lleva al login y, al entrar, al panel en vivo. El portal
es la SPA React servida por el mismo proceso (panel, detalle, red de mulas, búsqueda,
tablero y reglas). `dev` vuelve a construirla si falta y avisa si quedó más vieja que
`frontend/`.

Todo dentro de Docker (nginx sirve la SPA, construida en una etapa de Node, y reenvia a la
API; son dos contenedores, `web` y `api`): `python tareas.py arriba --con-app`, y la misma URL.

**Respaldo HTMX** (hasta el 2 de diciembre, T-68): el portal anterior, Jinja + HTMX,
sigue disponible en un paso y sin tocar archivos:

```
CENTINELA_PORTAL__INTERFAZ=htmx python tareas.py dev          # macOS y Linux
$env:CENTINELA_PORTAL__INTERFAZ="htmx"; python tareas.py dev   # Windows (PowerShell)
```

Generador de datos sintéticos, como CLI aparte (con Mongo arriba):

```
uv run python -m app.generador --clientes 200 --transacciones 5000
```

## El problema en una frase

En una estafa de vishing la víctima **autoriza** la transferencia. El banco no ve
un acceso no autorizado que bloquear: ve una operación legítima hecha por el
cliente correcto desde su propio teléfono. La única señal disponible es que **esa
transferencia no se parece a lo que esa persona hace normalmente**, y la ventana
para actuar se mide en minutos.

## Documentación

| Documento | Qué responde |
|---|---|
| [01 · Visión y alcance](docs/01-vision-y-alcance.md) | Qué es el MVP, para quién, qué queda fuera |
| [02 · Casos de uso](docs/02-casos-de-uso.md) | Los 10 flujos del sistema, con datos de ejemplo |
| [03 · Historias de usuario](docs/03-historias-usuario.md) | El backlog: 27 historias listas para tomar |
| [04 · Arquitectura](docs/04-arquitectura.md) | Cómo se conecta todo y cómo evoluciona por etapas |
| [05 · Infraestructura](docs/05-infraestructura.md) | Replica set, arranque, por qué no un mongod suelto |
| [06 · Plataforma](docs/06-plataforma.md) | **Los contratos que comparten los cuatro**: dinero, fechas, identificadores, versión de esquema, estados de la alerta, configuración, comandos |
| [07 · Plan de equipo](docs/07-plan-de-equipo.md) | **Cómo trabajamos**: reglas, flujo de ramas, quién toma qué, las tres entregas y el reparto del Avance 1 |
| [08 · Calibración](docs/08-calibracion.md) | Cómo se calibraron los pesos y cortes de las reglas |
| [09 · Explain de índices](docs/09-explain-indices.md) | El plan de ejecución de cada consulta del panel |
| [10 · Demo en mongosh](docs/10-demo-mongosh.md) | Comandos y salidas reales para la demostración |
| [11 · UX por rol](docs/11-ux-por-rol.md) | Diseño de la interfaz para agente, supervisor y administrador |

## Arquitectura visual

La evolución del sistema por etapas, como página navegable:
[`docs/arquitectura/index.html`](docs/arquitectura/index.html). Un solo lienzo
donde los componentes se encienden conforme avanzan las etapas E0 → E5.

Se abre directo en el navegador. Para publicarla, GitHub Pages apuntado a la carpeta
`/docs` de `main` (ya está el `.nojekyll`).

Para regenerar la página después de editar el contenido:

```
python3 scripts/build-pagina.py     # macOS y Linux
python scripts/build-pagina.py      # Windows
```

El fuente es `docs/arquitectura/_contenido.html`; el script le agrega doctype,
`charset` y `viewport`, necesarios para que la pagina funcione servida como
archivo estatico.

## Contexto académico

Proyecto final de **SC-609 Base de Datos NoSQL**, Universidad Fidélitas,
cuatrimestre set–dic 2026. Alternativa A. Equipo de 4.

| Hito | Fecha |
|---|---|
| Avance 1 — documento IEEE | lun 26 oct 2026 |
| Avance 2 — pantallas ejecutando | lun 16 nov 2026 |
| Entrega final + defensa | lun 7 dic 2026 |

La trazabilidad entre lo que construimos y lo que se califica vive en cada
historia de usuario, no en un checklist aparte.
