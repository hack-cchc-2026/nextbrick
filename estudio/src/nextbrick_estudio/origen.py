"""De dónde vino cada licitación y cada cotización (`origen`), para mostrarlo en «Tus obras».

Valores (`ORIGENES`):
  - `correo`: llegó por la ingesta de correo (`ingesta_correo`).
  - `web`: la subió una persona desde la app.
  - `api`: la creó un script por la API (formulario con `origen=api`).
  - `ejemplo`: datos de demostración (las demo Mirador y Alto Maule, el kit, obra-coigues).

Es aditivo: nada se migra. Lo que se guardó antes de este campo se infiere al leer:
  - licitación creada sin `origen` en su JSON: `ejemplo` si su nombre es uno de los casos del
    kit u obra-coigues; si no, `web`. Las demo de la carpeta son siempre `ejemplo`.
  - cotización: la de la carpeta de una demo es `ejemplo`; una subida usa el `origen` guardado
    con ella o, si no lo trae (subidas antiguas o al volver a otra versión), el de su versión
    vigente (`correo` -> `correo`, `subida` -> `web`, `api` -> `api`); sin versión, `web`.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping
from typing import Any, Literal

from nextbrick_estudio.numeros import normalizar_texto
from nextbrick_estudio.pipeline import clave_oferente

Origen = Literal["correo", "web", "api", "ejemplo"]
ORIGENES: tuple[str, ...] = ("correo", "web", "api", "ejemplo")
# Lo que un cliente de la API puede declarar al crear o subir (correo lo pone solo la ingesta).
DECLARABLES_LICITACION: tuple[str, ...] = ("web", "api", "ejemplo")
DECLARABLES_COTIZACION: tuple[str, ...] = ("web", "api")
POR_DEFECTO: Origen = "web"
CLAVE = "origen"  # en el JSON de la licitación creada y de la cotización subida

# Origen de una versión de cotización (`versiones.Origen`) -> origen público.
DE_VERSION: Mapping[str, Origen] = {"correo": "correo", "subida": "web", "api": "api",
                                    "demo": "ejemplo"}
# Versión que se guarda para cada origen público declarable.
A_VERSION: Mapping[str, str] = {"web": "subida", "api": "api", "correo": "correo"}

# Nombres de las licitaciones de ejemplo que se crean por la API (kit y obra-coigues): las que
# se crearon antes de este campo no traen `origen` y se reconocen por el nombre.
NOMBRES_EJEMPLO: frozenset[str] = frozenset(normalizar_texto(n) for n in (
    "Instalaciones sanitarias y gas · Condominio Parque Los Boldos (kit)",
    "Instalaciones eléctricas · Condominio Parque Los Boldos (kit)",
    "Instalaciones sanitarias y gas · Edificio Mirador Los Aromos (kit)",
    "Terminaciones · Edificio Mirador Los Aromos (kit)",
    "Climatización y envolvente térmica · Conjunto Los Coigües",
))


def validar(valor: str | None, permitidos: Iterable[str]) -> Origen:
    """El origen que declara un cliente (vacío: `web`). Lanza `ValueError` si no se permite."""
    limpio = (valor or "").strip().lower() or POR_DEFECTO
    opciones = tuple(permitidos)
    if limpio not in opciones:
        raise ValueError(f"Origen desconocido: {limpio[:40]}. Usa uno de {', '.join(opciones)}.")
    return limpio  # type: ignore[return-value]


def de_licitacion_creada(datos: Mapping[str, Any]) -> Origen:
    """El guardado o, si no lo trae, el inferido por el nombre (`ejemplo`) o `web`."""
    guardado = datos.get(CLAVE)
    if guardado in ORIGENES:
        return guardado
    nombre = normalizar_texto(str((datos.get("licitacion") or {}).get("nombre") or ""))
    return "ejemplo" if nombre in NOMBRES_EJEMPLO else POR_DEFECTO


def de_version(origen_version: str | None) -> Origen:
    return DE_VERSION.get(origen_version or "", POR_DEFECTO)


def conteo(origenes: Iterable[str]) -> dict[str, int]:
    """`cotizaciones_por_origen`: solo los orígenes que aparecen, en el orden de `ORIGENES`."""
    cuenta = Counter(origenes)
    return {o: cuenta[o] for o in ORIGENES if cuenta[o]}


def de_subida(repo: Any, licitacion_id: str, subida: Mapping[str, Any]) -> Origen:
    """El origen de una cotización subida: el guardado con ella o el de su versión vigente."""
    guardado = subida.get(CLAVE)
    if guardado in ORIGENES:
        return guardado
    clave = clave_oferente(str((subida.get("recepcion") or {}).get("oferente") or ""))
    try:
        numero = repo.version_vigente(licitacion_id, clave)
        guardadas = repo.versiones_cotizacion(licitacion_id, clave)
    except Exception:  # sin versiones legibles no se frena el listado
        return POR_DEFECTO
    vigente = next((v for v in guardadas if v.get("numero") == numero),
                   guardadas[-1] if guardadas else None)
    return de_version(vigente.get("origen")) if vigente else POR_DEFECTO


def de_cotizaciones(repo: Any, licitacion_id: str, oferentes: Iterable[str],
                    subidas: Iterable[Mapping[str, Any]]) -> dict[str, Origen]:
    """Oferente -> origen de su cotización vigente. Las que no son subidas vienen de la
    carpeta de una demo (`ejemplo`)."""
    por_clave = {clave_oferente(str(s["recepcion"]["oferente"])): de_subida(repo, licitacion_id, s)
                 for s in subidas}
    return {o: por_clave.get(clave_oferente(o), "ejemplo") for o in oferentes}
