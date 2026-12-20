"""Reiniciar una obra de demo a un punto conocido («Reiniciar demo»), con el MISMO id.

    GET  /licitaciones/{id}/reiniciar-demo           si tiene botón y a qué puntos vuelve
    POST /licitaciones/{id}/reiniciar-demo?punto=…   la deja en ese punto (por omisión
                                                     `antes_correo`; en Lota, `sin_licitacion`)

Solo para obras de demo registradas, así una obra real nunca se borra por aquí:
  - las demo de la carpeta (Mirador, Alto Maule) vuelven a su estado inicial con el mismo
    reinicio de `POST /licitaciones/{id}/reiniciar` (el `punto` no cambia nada: hay uno solo);
  - las obras base (`ejemplos/obras-base/*`) vuelven a su único punto, `inicial`;
  - las obras con respaldos en `ejemplos/<obra>/respaldos/` (hoy «Conjunto Los Coigües» y la
    obra real de Lota, 3017-14-LE26) se
    restauran desde el respaldo del punto (`respaldo.restaurar` en modo `reemplazar`, que
    conserva el id: los enlaces y el `[NB:<id>]` de los correos siguen sirviendo).
Cualquier otra licitación: 404 si no existe, 409 si existe pero no es de demo. Las obras con
respaldos responden aunque la licitación no exista (por ejemplo después de `sin_licitacion`).

Punto `sin_licitacion` (sin archivo en el manifiesto): BORRA la licitación y lo que cuelga de
ella (cotizaciones, versiones, decisiones, adjudicación, cierre, invitados) para crearla en vivo
mandando su itemizado por correo con `[NB:nueva]`. Ese correo no arma una licitación distinta:
si el adjunto es el itemizado de la demo (`crear_desde_correo`: mismo nombre de archivo que
`crear_por_correo.archivos` del manifiesto y los mismos códigos que el respaldo o, si el
itemizado no trae códigos como el de Lota, los mismos ítems, descripciones y cantidades), se restaura el
respaldo de `crear_por_correo.punto` (`cero`) con `origen = correo`. Así queda con el MISMO id,
nombre, obra, región, presupuesto e invitados, y las cotizaciones con `[NB:<id>]` le llegan.

Antes de restaurar se olvidan los sinónimos aprendidos con las partidas dudosas de la obra
(`servicio.reiniciar` y la lista `olvidar_sinonimos` del manifiesto), para que la partida
dudosa vuelva a salir. Los respaldos los generan `scripts/generar_respaldos_coigues.py` y
`scripts/generar_respaldos_lota.py`
(deterministas, con la marca de fecha `FECHA_RESPALDO`, que al restaurar pasa a ser «ahora»).
Repetirlo deja siempre lo mismo. No gasta modelo. Queda un evento `reiniciar_demo` en la
auditoría. La bandeja de correo no se toca: un correo nuevo trae otro message_id y se procesa.
"""

from __future__ import annotations

import json
import logging
import tempfile
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from nextbrick_estudio import auditoria, invitados, respaldo
from nextbrick_estudio import historico_lectura as hl
from nextbrick_estudio.config import RAIZ_ESTUDIO
from nextbrick_estudio.historico_carga import leer_proveedores
from nextbrick_estudio.historico_vigente import fusionar_proveedor
from nextbrick_estudio.itemizado_lectura import leer_itemizado
from nextbrick_estudio.repositorio import ahora_iso
from nextbrick_estudio.servicio import NoEncontrado, Servicio

logger = logging.getLogger("nextbrick.estudio.reinicio_demo")

Json = dict[str, Any]

PUNTO_POR_OMISION = "antes_correo"
PUNTO_INICIAL = "inicial"  # el único punto de las demo de la carpeta
PUNTO_SIN_LICITACION = "sin_licitacion"  # sin archivo: borra la licitación
FECHA_RESPALDO = "2026-12-01T12:00:00+00:00"  # marca fija de los respaldos (-> ahora)
MANIFIESTO = "demo.json"
OBRAS_BASE = RAIZ_ESTUDIO / "ejemplos" / "obras-base"  # una carpeta por obra base
# Obras con respaldos de demo: carpeta con `respaldos/demo.json` y un JSON por punto. Las obras
# base (`obras-base/*`, manifiesto con `base: true`) son obras protegidas: «Limpiar demo» las deja
# en su punto `inicial` (con todas sus cotizaciones) y nunca las borra.
CARPETAS_DEMO: tuple[Path, ...] = (
    RAIZ_ESTUDIO / "ejemplos" / "obra-coigues" / "respaldos",
    RAIZ_ESTUDIO / "ejemplos" / "obra-lota" / "respaldos",
    *sorted(c / "respaldos" for c in OBRAS_BASE.glob("*") if (c / "respaldos").is_dir()),
)


class NoEsDemo(RuntimeError):
    """La licitación existe pero no tiene «Reiniciar demo» (409)."""


class PuntoDesconocido(ValueError):
    """El punto no es uno de los de esa obra (422)."""


@dataclass(frozen=True)
class ObraDemo:
    licitacion_id: str
    carpeta: Path
    puntos: Mapping[str, str | None]  # punto -> archivo del respaldo (None: sin licitación)
    descripciones: Mapping[str, str]
    olvidar_sinonimos: tuple[str, ...]
    punto_correo: str | None = None  # respaldo que se restaura al crearla por correo
    archivos_correo: frozenset[str] = frozenset()  # nombres del itemizado de la demo
    nombre: str = ""
    base: bool = False  # obra base: «Limpiar demo» la reinicia a `inicial`, nunca la borra
    historial: Path | None = None  # CSV de proveedores que se suma (modo `sumar`) al reiniciarla

    @property
    def nombre_visible(self) -> str:
        """El nombre del manifiesto; la carpeta solo si el manifiesto no trae nombre."""
        return self.nombre or self.carpeta.parent.name

    @property
    def punto_limpiar(self) -> str:
        """Adónde la deja «Limpiar demo» (`reinicio_total`)."""
        return PUNTO_INICIAL if self.base else PUNTO_SIN_LICITACION


class CuerpoReinicioDemo(BaseModel):
    punto: str | None = Field(None, max_length=40)
    autor: str | None = Field(None, max_length=200)


def _leer_manifiesto(carpeta: Path) -> ObraDemo | None:
    try:
        datos = json.loads((carpeta / MANIFIESTO).read_text(encoding="utf-8"))
        puntos = {p["punto"]: p.get("archivo") for p in datos["puntos"]}
        por_correo = datos.get("crear_por_correo") or {}
        punto_correo = por_correo.get("punto")
        historial = datos.get("historial_proveedores")
        return ObraDemo(licitacion_id=datos["licitacion_id"], carpeta=carpeta, puntos=puntos,
                        descripciones={p["punto"]: p.get("descripcion", "")
                                       for p in datos["puntos"]},
                        olvidar_sinonimos=tuple(datos.get("olvidar_sinonimos", ())),
                        punto_correo=punto_correo if puntos.get(punto_correo) else None,
                        archivos_correo=frozenset(
                            str(a).lower() for a in por_correo.get("archivos", ())),
                        nombre=str(datos.get("nombre") or ""), base=bool(datos.get("base")),
                        historial=(carpeta.parent / historial).resolve() if historial else None)
    except (OSError, ValueError, KeyError, TypeError):
        logger.error("Manifiesto de demo ilegible en %s", carpeta, exc_info=True)
        return None


def obras_registradas(carpetas: tuple[Path, ...] = CARPETAS_DEMO) -> dict[str, ObraDemo]:
    obras = (_leer_manifiesto(c) for c in carpetas)
    return {o.licitacion_id: o for o in obras if o is not None}


def _punto_por_omision(obra: ObraDemo) -> str:
    return PUNTO_POR_OMISION if PUNTO_POR_OMISION in obra.puntos else next(iter(obra.puntos))


def _es_demo_incorporada(s: Servicio, licitacion_id: str) -> bool:
    return respaldo._es_demo(s, licitacion_id)  # de la carpeta, no creada


def _existe(s: Servicio, licitacion_id: str) -> bool:
    try:
        s.resultado_base(licitacion_id)
    except NoEncontrado:
        return False
    return True


def disponibilidad(s: Servicio, licitacion_id: str,
                   obras: Mapping[str, ObraDemo] | None = None) -> Json:
    """Si la licitación tiene el botón y a qué puntos vuelve (nunca lanza por no ser demo). El
    punto por omisión es `antes_correo` si la obra lo tiene; si no, el primero del manifiesto
    (Lota: `sin_licitacion`)."""
    obras = obras_registradas() if obras is None else obras
    obra = obras.get(licitacion_id)
    if obra is not None:
        return {"id": licitacion_id, "disponible": True, "tipo": "respaldo",
                "punto_por_omision": _punto_por_omision(obra),
                "puntos": [{"punto": p, "descripcion": obra.descripciones.get(p, "")}
                           for p in obra.puntos]}
    if not _existe(s, licitacion_id):
        raise NoEncontrado(f"No existe la licitación {licitacion_id}")
    if _es_demo_incorporada(s, licitacion_id):
        return {"id": licitacion_id, "disponible": True, "tipo": "demo_incorporada",
                "punto_por_omision": PUNTO_INICIAL,
                "puntos": [{"punto": PUNTO_INICIAL,
                            "descripcion": "Como viene la demo: sus cotizaciones, sin "
                                           "decisiones ni adjudicación."}]}
    return {"id": licitacion_id, "disponible": False, "tipo": None,
            "punto_por_omision": None, "puntos": []}


def _con_fecha_de_hoy(valor: Any, ahora: str) -> Any:
    """Copia del respaldo con la marca `FECHA_RESPALDO` cambiada por ahora."""
    if isinstance(valor, str):
        return ahora if valor == FECHA_RESPALDO else valor
    if isinstance(valor, Mapping):
        return {k: _con_fecha_de_hoy(v, ahora) for k, v in valor.items()}
    if isinstance(valor, list):
        return [_con_fecha_de_hoy(v, ahora) for v in valor]
    return valor


def _leer_respaldo(obra: ObraDemo, punto: str) -> Json:
    archivo = obra.puntos[punto]
    if not archivo:
        raise respaldo.RespaldoInvalido(f"El punto «{punto}» no tiene respaldo.")
    datos = json.loads((obra.carpeta / archivo).read_text(encoding="utf-8"))
    if datos.get("licitacion", {}).get("id") != obra.licitacion_id:
        raise respaldo.RespaldoInvalido(
            f"El respaldo «{punto}» no es de la licitación {obra.licitacion_id}.")
    return _con_fecha_de_hoy(datos, ahora_iso())


def _olvidar_lo_aprendido(s: Servicio, obra: ObraDemo) -> None:
    """Sinónimos de sus partidas dudosas (las del estado actual y las del manifiesto) y el
    estado de la licitación (si existe): así la partida dudosa vuelve a salir."""
    if _existe(s, obra.licitacion_id):
        s.reiniciar(obra.licitacion_id)
    s.repo.olvidar_sinonimos(obra.olvidar_sinonimos)


def _borrar(s: Servicio, obra: ObraDemo) -> None:
    """La licitación y todo lo que cuelga de ella (igual que `respaldo` al reemplazar)."""
    _olvidar_lo_aprendido(s, obra)
    if s.repo.licitacion_creada(obra.licitacion_id) is not None:
        s.borrar_licitacion(obra.licitacion_id)
    s.cierres.borrar(obra.licitacion_id)
    invitados.reiniciar(s, obra.licitacion_id)


def _reiniciar_desde_respaldo(s: Servicio, obra: ObraDemo, punto: str, autor: str) -> Json:
    if punto not in obra.puntos:
        raise PuntoDesconocido(f"Punto desconocido: {punto[:40]}. Usa uno de "
                               f"{', '.join(obra.puntos)}.")
    if not obra.puntos[punto]:
        antes = auditoria._estado_licitacion(s, obra.licitacion_id)
        _borrar(s, obra)
        return {"ok": True, "id": obra.licitacion_id, "punto": punto, "tipo": "respaldo",
                "antes": antes, "despues": auditoria._estado_licitacion(s, obra.licitacion_id),
                "secciones": None}
    datos = _leer_respaldo(obra, punto)  # antes de borrar nada
    antes = auditoria._estado_licitacion(s, obra.licitacion_id)
    _olvidar_lo_aprendido(s, obra)
    restaurado = respaldo.restaurar(s, datos, autor, reemplazar=True)
    cargar_historial(s, obra)
    return {"ok": True, "id": obra.licitacion_id, "punto": punto, "tipo": "respaldo",
            "antes": antes, "despues": auditoria._estado_licitacion(s, obra.licitacion_id),
            "secciones": restaurado["secciones"]}


def cargar_historial(s: Servicio, obra: ObraDemo) -> int:
    """Suma el historial de proveedores de la obra (modo `sumar`, como
    `POST /historico/proveedores?modo=sumar`: no duplica, se puede repetir). Devuelve los
    proveedores cargados (0 si la obra no trae historial)."""
    if obra.historial is None:
        return 0
    contenido = obra.historial.read_bytes()
    extension = hl.validar_archivo(obra.historial.name, contenido)
    previos = {p.rut: p for p in s.historico.proveedores()}
    conocidos = frozenset(s.recursos_demo.proveedores) | frozenset(previos)
    lectura = leer_proveedores(hl.grillas(extension, contenido), obra.historial.name, conocidos)
    fusionados = tuple(fusionar_proveedor(previos.get(p.rut), p) for p in lectura.cargadas)
    s.historico.guardar_proveedores(fusionados, "sumar")
    return len(fusionados)


def _reiniciar_incorporada(s: Servicio, licitacion_id: str, punto: str, autor: str) -> Json:
    if punto not in (PUNTO_INICIAL, PUNTO_POR_OMISION, "cero"):
        raise PuntoDesconocido(f"Punto desconocido: {punto[:40]}. Esta demo vuelve a "
                               f"«{PUNTO_INICIAL}».")
    antes = auditoria._estado_licitacion(s, licitacion_id)
    auditoria.reiniciar(s, licitacion_id, autor)
    invitados.reiniciar(s, licitacion_id)
    return {"ok": True, "id": licitacion_id, "punto": PUNTO_INICIAL, "tipo": "demo_incorporada",
            "antes": antes, "despues": auditoria._estado_licitacion(s, licitacion_id),
            "secciones": None}


def reiniciar_demo(s: Servicio, licitacion_id: str, punto: str | None, autor: str,
                   obras: Mapping[str, ObraDemo] | None = None) -> Json:
    """Deja la obra de demo en `punto`. Lanza `NoEncontrado`, `NoEsDemo` o `PuntoDesconocido`."""
    obras = obras_registradas() if obras is None else obras
    punto = (punto or "").strip().lower()
    obra = obras.get(licitacion_id)
    if obra is not None:
        respuesta = _reiniciar_desde_respaldo(s, obra, punto or _punto_por_omision(obra), autor)
    elif not _existe(s, licitacion_id):
        raise NoEncontrado(f"No existe la licitación {licitacion_id}")
    elif _es_demo_incorporada(s, licitacion_id):
        respuesta = _reiniciar_incorporada(s, licitacion_id, punto or PUNTO_INICIAL, autor)
    else:
        raise NoEsDemo(f"{licitacion_id} no es una obra de demo: «Reiniciar demo» solo sirve "
                       "para las demo (Mirador, Alto Maule, Conjunto Los Coigües, Lota y las "
                       "obras base). Para "
                       "volver atrás una obra real usa su respaldo.")
    auditoria.registrar(s.repo, licitacion_id=licitacion_id, accion="reiniciar_demo",
                        objetivo=licitacion_id, antes=respuesta["antes"],
                        despues={"punto": respuesta["punto"], "tipo": respuesta["tipo"],
                                 **respuesta["despues"]}, autor=autor)
    return respuesta


Firma = frozenset[tuple[str, ...]]


def _firma_lineas(lineas: Any) -> Firma:
    """Lo que identifica un itemizado: sus códigos declarados o, si no trae códigos (como el de
    Lota, que solo numera ítems), el número de ítem, la descripción y la cantidad de cada fila.
    Recibe líneas crudas (`leer_itemizado` o `cruda` del respaldo, como mapeo)."""
    def campo(l: Any, nombre: str) -> Any:
        return l.get(nombre) if isinstance(l, Mapping) else getattr(l, nombre, None)

    codigos = frozenset((str(c),) for l in lineas if (c := campo(l, "codigo_declarado")))
    if codigos:
        return codigos
    return frozenset((str(campo(l, "item") or ""), str(campo(l, "descripcion") or ""),
                      str(campo(l, "cantidad"))) for l in lineas)


def _firma_itemizado(archivo: str, contenido: bytes) -> Firma:
    """Firma del itemizado adjunto (vacía si no se puede leer)."""
    try:
        with tempfile.TemporaryDirectory(prefix="nb-demo-") as tmp:
            ruta = Path(tmp) / Path(archivo).name
            ruta.write_bytes(contenido)
            lineas = leer_itemizado(ruta)
    except Exception:
        logger.info("No se pudo leer %s para ver si es el itemizado de la demo", archivo,
                    exc_info=True)
        return frozenset()
    return _firma_lineas(lineas)


def _firma_respaldo(datos: Json) -> Firma:
    itemizado = datos["licitacion"]["definicion"].get("itemizado") or ()
    return _firma_lineas([p.get("cruda") or {} for p in itemizado])


def obra_del_itemizado(archivo: str, contenido: bytes,
                       obras: Mapping[str, ObraDemo] | None = None) -> tuple[ObraDemo, Json] | None:
    """La obra de demo cuyo itemizado es este adjunto (mismo nombre de archivo y misma firma
    que su respaldo de `crear_por_correo`), con ese respaldo; None si no es de demo."""
    obras = obras_registradas() if obras is None else obras
    nombre = Path(archivo).name.lower()
    candidatas = [o for o in obras.values() if o.punto_correo and nombre in o.archivos_correo]
    if not candidatas:
        return None
    firma = _firma_itemizado(archivo, contenido)
    for obra in candidatas:
        datos = _leer_respaldo(obra, obra.punto_correo or "")
        if firma and firma == _firma_respaldo(datos):
            return obra, datos
    return None


def crear_desde_correo(s: Servicio, archivo: str, contenido: bytes, correo: Mapping[str, Any],
                       autor: str, obras: Mapping[str, ObraDemo] | None = None) -> Json | None:
    """Si el itemizado es el de una obra de demo, la crea restaurando su respaldo (mismo id y
    datos) con `origen = correo`. None si no es de demo o no se pudo (se crea como siempre).
    Si la licitación ya existe no la toca: devuelve `ya_existia`."""
    try:
        encontrada = obra_del_itemizado(archivo, contenido, obras)
    except (OSError, ValueError, KeyError, TypeError, respaldo.RespaldoInvalido):
        logger.error("No se pudo comparar %s con el itemizado de la demo", archivo, exc_info=True)
        return None
    if encontrada is None:
        return None
    obra, datos = encontrada
    partidas = len(datos["licitacion"]["definicion"].get("itemizado") or ())
    if _existe(s, obra.licitacion_id):
        return {"id": obra.licitacion_id, "partidas": partidas, "ya_existia": True}
    lic = datos["licitacion"]
    definicion = {**lic["definicion"], "origen": "correo", "correo": dict(correo)}
    try:
        s.repo.olvidar_sinonimos(obra.olvidar_sinonimos)
        respaldo.restaurar(s, {**datos, "licitacion": {**lic, "definicion": definicion}}, autor,
                           reemplazar=True)
    except (respaldo.RespaldoInvalido, respaldo.VersionDesconocida, respaldo.DatosInvalidos,
            respaldo.ConflictoRestauracion):
        logger.error("No se pudo crear la demo %s por correo", obra.licitacion_id, exc_info=True)
        return None
    auditoria.registrar(s.repo, licitacion_id=obra.licitacion_id, accion="crear_licitacion",
                        objetivo=obra.licitacion_id, antes=None,
                        despues={"nombre": lic.get("nombre"), "archivo_itemizado": archivo,
                                 "partidas": partidas, "origen": "correo",
                                 "demo_punto": obra.punto_correo}, autor=autor)
    return {"id": obra.licitacion_id, "partidas": partidas, "ya_existia": False}


def registrar(router: APIRouter, obtener: Callable[[], Servicio]) -> None:
    """Agrega `GET` y `POST /licitaciones/{id}/reiniciar-demo`."""

    @router.get("/licitaciones/{licitacion_id}/reiniciar-demo")
    def get_reiniciar_demo(licitacion_id: str) -> Json:
        try:
            return disponibilidad(obtener(), licitacion_id)
        except NoEncontrado as e:
            raise HTTPException(status_code=404, detail=str(e).strip("'")) from e

    @router.post("/licitaciones/{licitacion_id}/reiniciar-demo")
    def post_reiniciar_demo(licitacion_id: str, request: Request, punto: str | None = None,
                            cuerpo: CuerpoReinicioDemo | None = None) -> Json:
        autor = auditoria.autor_de(request, cuerpo.autor if cuerpo else None)
        elegido = punto or (cuerpo.punto if cuerpo else None)
        try:
            return reiniciar_demo(obtener(), licitacion_id, elegido, autor)
        except NoEncontrado as e:
            raise HTTPException(status_code=404, detail=str(e).strip("'")) from e
        except NoEsDemo as e:
            raise HTTPException(status_code=409, detail=str(e)) from e
        except PuntoDesconocido as e:
            raise HTTPException(status_code=422, detail=str(e)) from e
        except (respaldo.RespaldoInvalido, respaldo.VersionDesconocida,
                respaldo.DatosInvalidos, respaldo.ConflictoRestauracion) as e:
            logger.error("No se pudo reiniciar la demo %s", licitacion_id, exc_info=True)
            raise HTTPException(status_code=409, detail=(
                f"No se pudo reiniciar la demo: {e}")) from e
