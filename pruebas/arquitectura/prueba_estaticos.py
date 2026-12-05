"""Los estaticos: que esten los compartidos con la SPA y que nada venga de un CDN.

Desde T-68 no hay bibliotecas vendorizadas: se retiro HTMX y la SPA lleva sus dependencias
dentro del bundle (`npm ci` desde el lock). Lo que queda en `app/estaticos/` son las hojas de
estilo que la SPA enlaza (`centinela.css`, `detalle.css`, ...) y su build (`spa/`, generado).

La regla del CDN no es estetica. El dia de la defensa puede no haber internet, y una
pantalla que se queda sin su biblioteca porque no cargo de unpkg es un error en tiempo de
ejecucion delante del profesor. Por eso todo lo que el navegador necesita vive en el repo.
"""

from __future__ import annotations

from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
ESTATICOS = RAIZ / "app" / "estaticos"

# Las hojas de estilo que la SPA enlaza desde `/estaticos/` (index.html y sus paginas).
HOJAS_DE_LA_SPA = (
    "centinela.css",
    "cliente.css",
    "detalle.css",
    "sankey.css",
    "tablero.css",
)

# Dominios de los que NO se carga nada. Si aparece uno en `app/`, alguien cambio un
# archivo local por una etiqueta con `src` a internet.
CDN_PROHIBIDOS = ("unpkg.com", "jsdelivr.net", "cdnjs.cloudflare.com", "cdn.")

# Extensiones que se revisan buscando referencias a CDN.
EXTENSIONES_REVISADAS = (".py", ".js", ".css", ".html", ".ts", ".tsx")

# El build de la SPA (T-61) es generado e ignorado por git: la regla se aplica a su
# fuente, `frontend/`, que es lo que alguien edita. Sus dependencias se instalan con
# `npm ci` desde el lock y quedan dentro del bundle; ninguna se carga de internet.
SPA_GENERADA = ESTATICOS / "spa"
FUENTE_SPA = (RAIZ / "frontend" / "src", RAIZ / "frontend" / "index.html")


def prueba_la_carpeta_de_estaticos_existe() -> None:
    assert ESTATICOS.is_dir(), f"falta la carpeta {ESTATICOS}"


@pytest.mark.parametrize("nombre", HOJAS_DE_LA_SPA)
def prueba_la_hoja_de_estilo_que_enlaza_la_spa_existe(nombre: str) -> None:
    archivo = ESTATICOS / nombre
    assert archivo.is_file(), f"falta {nombre} en app/estaticos/: la SPA lo enlaza"
    assert archivo.stat().st_size > 0, f"{nombre} esta vacio"


def prueba_la_spa_solo_enlaza_hojas_que_existen() -> None:
    """Cada `/estaticos/*.css` que nombra la fuente de la SPA tiene su archivo."""
    import re

    faltan: list[str] = []
    for fuente in FUENTE_SPA:
        archivos = [fuente] if fuente.is_file() else list(fuente.rglob("*"))
        for archivo in archivos:
            if not archivo.is_file() or archivo.suffix not in (".tsx", ".ts", ".html"):
                continue
            texto = archivo.read_text(encoding="utf-8", errors="ignore")
            for nombre in re.findall(r"/estaticos/([\w.-]+\.css)", texto):
                if not (ESTATICOS / nombre).is_file():
                    faltan.append(f"{archivo.relative_to(RAIZ)} enlaza {nombre}")
    assert not faltan, "\n  ".join(faltan)


def prueba_no_quedan_bibliotecas_de_htmx() -> None:
    """T-68: el portal HTMX se retiro; su biblioteca no debe volver a `app/estaticos/`."""
    assert not list(ESTATICOS.glob("htmx*")), "HTMX se retiro en T-68"


def _revisados() -> list[Path]:
    archivos = [a for a in (RAIZ / "app").rglob("*") if SPA_GENERADA not in a.parents]
    for fuente in FUENTE_SPA:
        archivos += [fuente] if fuente.is_file() else list(fuente.rglob("*"))
    return sorted(archivos)


def prueba_la_fuente_de_la_spa_se_revisa() -> None:
    """Contraprueba: la regla del CDN no pasa en verde por no mirar `frontend/`."""
    revisados = {a.relative_to(RAIZ).as_posix() for a in _revisados()}
    assert "frontend/index.html" in revisados
    assert "frontend/src/main.tsx" in revisados


def prueba_nada_de_app_carga_desde_un_cdn() -> None:
    culpables: list[str] = []
    for archivo in _revisados():
        if not archivo.is_file() or archivo.suffix not in EXTENSIONES_REVISADAS:
            continue
        texto = archivo.read_text(encoding="utf-8", errors="ignore").lower()
        for dominio in CDN_PROHIBIDOS:
            if dominio in texto:
                culpables.append(f"{archivo.relative_to(RAIZ)} menciona {dominio}")
    assert not culpables, (
        "todo lo que el navegador necesita se vendoriza; el dia de la defensa puede "
        "no haber internet:\n  " + "\n  ".join(culpables)
    )
