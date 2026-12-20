"""Cotizaciones que llegan por correo: rutear a la licitación, sacar el oferente y cargarlas.

Todo es código (sin modelo):
- Licitación: un código `[NB:<id>]` en el asunto o la dirección `cotizaciones+<id>@...`
  (o `<buzón>+<id>@cloudmailin.net`).
- Formatos: propio, Postmark y CloudMailin (`ADAPTADORES`; ver docs/correo.md).
- Oferente: el remitente comparado con los que ya cotizaron y los invitados de la licitación
  (por nombre, correo o dominio); si no calza con ninguno, la razón social escrita en el
  adjunto (`oferente_adjunto`), el nombre del remitente o, al final, su dominio bien escrito.
- Cada adjunto xlsx/csv/pdf pasa por `carga_cotizacion.cargar`, el mismo camino que la subida
  desde la web. Los adjuntos se agrupan por oferente con la razón social escrita en cada
  archivo (`_grupos_por_oferente`): si traen razones sociales distintas, cada oferente queda
  con su cotización (una empresa que porta su historia manda todo en un correo); si no, todo
  es del oferente del correo, como siempre. Los adjuntos de un mismo oferente se combinan en
  UNA versión (`union_cotizaciones`): una oferta partida por capítulo no deja omisiones falsas
  ni una versión por adjunto. El agente corre una sola vez por correo, después de cargar los
  adjuntos: enfocado en el oferente si hubo uno solo (`agente_foco`, como la subida web), o
  sobre la licitación si hubo varios.
- Un correo `[NB:nueva]` puede traer, además del itemizado, cotizaciones: el itemizado crea la
  licitación y cada adjunto con precios queda como cotización de ella (agrupados igual). Un
  adjunto que parece otro itemizado (sin precios) queda `omitido` («no reconocido»).
- Cada adjunto dice en `resultado` en qué quedó: «Licitación creada», «Cotización de X» o
  «No reconocido…» / «No se cargó…».

Antes de rutear se clasifica el correo (`clasificacion_correo`: regla, heurística y, si sigue
ambiguo, modelo): `cotizacion` sigue el camino de siempre. Una licitación se crea (con el
itemizado adjunto, `licitacion_correo`, `origen = correo`) SOLO si el correo la pide
explícitamente (`[NB:nueva]`, `[NB:licitacion]` o `+nueva`, es decir, la regla): el buzón es
público y nadie debe poder crear licitaciones por un adjunto que «parece» itemizado. Si la
heurística o el modelo dicen `licitacion` sin ese pedido, el correo queda `por_clasificar`
(sugerida) sin crear nada. `otro`, o sin modelo para decidir, también queda `por_clasificar`.
La decisión queda en `clasificacion` {etiqueta, metodo, razon} del registro.

Lo que no se puede rutear queda en la bandeja (`ingesta_bandeja`) para que una persona lo
asigne. Si la licitación está cerrada o adjudicada (la misma regla que da 409 en la subida web,
`invitados.exigir_abierta`), el correo queda en la bandeja como `error` con el motivo y no se
carga; al reabrirla se puede asignar. Cada correo deja un evento en la auditoría.
"""

from __future__ import annotations

import base64
import binascii
import re
import uuid
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parseaddr
from types import MappingProxyType
from typing import Any, Literal

from pydantic import BaseModel, Field

from nextbrick_estudio import (agente, auditoria, carga_cotizacion, clasificacion_correo,
                               invitados, licitacion_correo, subida, union_cotizaciones)
from nextbrick_estudio import licitaciones_creadas as creadas
from nextbrick_estudio.agente import FabricaMotor
from nextbrick_estudio.consultas import RedactorLLM
from nextbrick_estudio.ingesta_bandeja import Bandeja
from nextbrick_estudio.interprete import Interprete
from nextbrick_estudio.llm import ClienteLLM
from nextbrick_estudio.modelos import Cotizacion
from nextbrick_estudio.oferente_adjunto import (dominio_legible, proveedor_del_adjunto,
                                                sin_forma_legal)
from nextbrick_estudio.pipeline import clave_oferente
from nextbrick_estudio.repositorio import ahora_iso
from nextbrick_estudio.servicio import NoEncontrado, Servicio

Json = dict[str, Any]
Estado = Literal["procesado", "sin_licitacion", "sin_adjunto", "error", "descartado",
                 "por_clasificar", "procesando"]
# Un correo `procesando` más viejo que esto quedó a medias (la función se cortó): un reintento
# del proveedor lo vuelve a procesar en vez de tomarlo por duplicado.
PROCESANDO_VENCE_S = 300
MOTIVO_FALLA = "Falló el procesamiento del correo; reenvíalo o asígnalo a mano."
ASIGNABLES = ("sin_licitacion", "error", "por_clasificar")
MOTIVO_SUGERIDA = ("Parece una licitación; para crearla, reenvíala con [NB:nueva] en el "
                   "asunto.")
DESCARTABLES = ASIGNABLES  # lo que espera a una persona se puede asignar o descartar
MAX_MOTIVO_DESCARTE = 300
AUTOR_CORREO = "correo"
MAX_ADJUNTOS = 10
MAX_LARGO_CAMPO = 200
MIN_NOMBRE_EN_ARCHIVO = 6  # letras del oferente para reconocerlo en el nombre del archivo
MAX_BASE64 = subida.MAX_BYTES * 4 // 3 + 8

_CODIGO_ASUNTO = re.compile(r"\[\s*NB\s*:\s*([A-Za-z0-9][\w-]{0,79})\s*\]", re.IGNORECASE)
# `cotizaciones+<id>@` (dominio propio) o `<cualquiera>+<id>@cloudmailin.net` (dirección
# gratis de CloudMailin, que acepta lo que vaya después del `+`).
_CODIGO_DIRECCION = re.compile(
    r"(?:cotizaciones\+([A-Za-z0-9][\w-]{0,79})@"
    r"|[\w.-]+\+([A-Za-z0-9][\w-]{0,79})@cloudmailin\.net\b)", re.IGNORECASE)
_DOMINIOS_GENERICOS = frozenset({
    "gmail", "hotmail", "outlook", "live", "yahoo", "icloud", "me", "msn", "protonmail",
    "proton", "aol", "gmx", "mail", "zoho", "yandex",
})
_SUBDOMINIOS = frozenset({"mail", "correo", "email", "smtp", "ventas", "www"})


class AdjuntoEntrante(BaseModel):
    nombre: str = Field(max_length=255)
    tipo: str = Field(default="", max_length=120)
    contenido_base64: str


class CorreoEntrante(BaseModel):
    """Formato propio del webhook (ver README de estudio)."""

    de: str = Field(max_length=320)
    para: str = Field(default="", max_length=1000)
    asunto: str = Field(default="", max_length=1000)
    texto: str = ""  # se usa para clasificar y leer región/comuna, pero NO se guarda
    fecha: str | None = Field(default=None, max_length=80)
    id_mensaje: str | None = Field(default=None, max_length=300)
    adjuntos: list[AdjuntoEntrante] = Field(default_factory=list, max_length=MAX_ADJUNTOS)


class AsignacionCorreo(BaseModel):
    licitacion_id: str = Field(max_length=120)
    oferente: str = Field(max_length=200)
    autor: str | None = None


class DescarteCorreo(BaseModel):
    motivo: str | None = Field(default=None, max_length=MAX_MOTIVO_DESCARTE)
    autor: str | None = None


class Conflicto(ValueError):
    """El correo no se puede asignar en su estado actual (409)."""


def _sin_modelo() -> ClienteLLM | None:
    return None


@dataclass(frozen=True)
class Contexto:
    servicio: Servicio
    interprete: Interprete | None
    redactor: Callable[[], RedactorLLM | None]
    fabrica_motor: FabricaMotor
    # Cliente para clasificar correos ambiguos (`clasificacion_correo`); None: sin modelo.
    cliente_llm: Callable[[], ClienteLLM | None] = _sin_modelo


# --- adaptadores de formato --------------------------------------------------------------

def desde_postmark(datos: Mapping[str, Any]) -> CorreoEntrante:
    """Inbound de Postmark (JSON con `From`, `Subject`, `Attachments`...) al formato propio."""
    nombre, direccion = datos.get("FromName") or "", datos.get("From") or ""
    de = f"{nombre} <{direccion}>" if nombre and "<" not in direccion else direccion
    adjuntos = [AdjuntoEntrante(nombre=a.get("Name") or "adjunto", tipo=a.get("ContentType") or "",
                                contenido_base64=a.get("Content") or "")
                for a in datos.get("Attachments") or []]
    return CorreoEntrante(de=de, para=datos.get("OriginalRecipient") or datos.get("To") or "",
                          asunto=datos.get("Subject") or "", texto=_texto(datos.get("TextBody")),
                          fecha=datos.get("Date"), id_mensaje=datos.get("MessageID"),
                          adjuntos=adjuntos)


class FormatoInvalido(ValueError):
    """El JSON no trae lo mínimo del proveedor elegido (422)."""


def _texto(valor: Any) -> str:
    """Una cabecera de CloudMailin: texto, o lista si se repite (se toma la primera)."""
    if isinstance(valor, list):
        valor = valor[0] if valor else ""
    return valor if isinstance(valor, str) else ""


def desde_cloudmailin(datos: Mapping[str, Any]) -> CorreoEntrante:
    """«JSON Normalized» de CloudMailin (`envelope`, `headers` en minúscula, `attachments`
    con `content` en base64) al formato propio. `para` es el destinatario del sobre (la
    dirección que recibió este envío) y, si no viene, la cabecera `to`. Un adjunto que llega
    como `url` (attachment store) no trae `content`: queda vacío y se marca error al cargarlo."""
    sobre, cabeceras = datos.get("envelope"), datos.get("headers")
    if not isinstance(sobre, Mapping) or not isinstance(cabeceras, Mapping):
        raise FormatoInvalido("faltan `envelope` y `headers` de CloudMailin")
    adjuntos = [AdjuntoEntrante(nombre=a.get("file_name") or "adjunto",
                                tipo=a.get("content_type") or "",
                                contenido_base64=a.get("content") or "")
                for a in datos.get("attachments") or []]
    return CorreoEntrante(de=_texto(cabeceras.get("from")) or _texto(sobre.get("from")),
                          para=_texto(sobre.get("to")) or _texto(cabeceras.get("to")),
                          asunto=_texto(cabeceras.get("subject")), texto=_texto(datos.get("plain")),
                          fecha=_texto(cabeceras.get("date")) or None,
                          id_mensaje=_texto(cabeceras.get("message_id")) or None,
                          adjuntos=adjuntos)


# Para sumar un proveedor: una función `desde_<proveedor>` y una entrada aquí (y, si se
# quiere detectar solo, una regla en `detectar_proveedor`).
ADAPTADORES: Mapping[str, Callable[[Mapping[str, Any]], CorreoEntrante]] = MappingProxyType({
    "propio": CorreoEntrante.model_validate,
    "postmark": desde_postmark,
    "cloudmailin": desde_cloudmailin,
})


class ProveedorDesconocido(ValueError):
    """`?proveedor=` con un nombre que no está en `ADAPTADORES` (400)."""


def detectar_proveedor(datos: Mapping[str, Any]) -> str:
    """Por claves características: `de` -> propio; `From` -> Postmark; `envelope` y
    `headers` -> CloudMailin; si no, propio (y su validación dirá qué falta)."""
    if "de" in datos:
        return "propio"
    if "From" in datos:
        return "postmark"
    if isinstance(datos.get("envelope"), Mapping) and isinstance(datos.get("headers"), Mapping):
        return "cloudmailin"
    return "propio"


def leer_payload(datos: Mapping[str, Any], proveedor: str | None = None) -> CorreoEntrante:
    """El correo en el formato propio. `proveedor` fuerza el adaptador (`?proveedor=` en la
    URL); sin él se detecta por las claves. Lanza `ProveedorDesconocido` o `ValidationError`."""
    nombre = (proveedor or "").strip().lower() or detectar_proveedor(datos)
    adaptador = ADAPTADORES.get(nombre)
    if adaptador is None:
        raise ProveedorDesconocido(
            f"Proveedor «{nombre[:40]}» desconocido: usa {', '.join(ADAPTADORES)}.")
    return adaptador(datos)


# --- ruteo ---------------------------------------------------------------------------------

def codigo_licitacion(correo: CorreoEntrante) -> str | None:
    """El código del asunto manda; si no, el de la dirección `cotizaciones+<id>@`."""
    for patron, texto in ((_CODIGO_ASUNTO, correo.asunto), (_CODIGO_DIRECCION, correo.para)):
        encontrado = patron.search(texto or "")
        if encontrado:
            return next(g for g in encontrado.groups() if g).lower()
    return None


def _compacto(texto: str) -> str:
    return clave_oferente(texto).replace(" ", "")


def _raiz_dominio(direccion: str) -> str | None:
    """`ventas@mail.hidronorte.cl` -> `hidronorte`; None para gmail, hotmail, etc."""
    dominio = direccion.rpartition("@")[2].lower()
    partes = [p for p in dominio.split(".") if p and p not in _SUBDOMINIOS]
    if len(partes) < 2:
        return None
    raiz = partes[-3] if len(partes) >= 3 and partes[-2] in ("com", "co", "gob", "net") \
        else partes[-2]
    return None if raiz in _DOMINIOS_GENERICOS else raiz


def _por_contacto(direccion: str, raiz: str | None,
                  invitados_: Sequence[tuple[str, str | None]]) -> str | None:
    """El invitado cuyo contacto es esa dirección o, si no, tiene el mismo dominio raíz."""
    contactos = [(n, parseaddr(c or "")[1].lower()) for n, c in invitados_]
    exacto = next((n for n, c in contactos if c and c == direccion.lower()), None)
    if exacto or not raiz:
        return exacto
    return next((n for n, c in contactos if c and _raiz_dominio(c) == raiz), None)


def _mismo_nombre(nombre: str, candidatos: Sequence[str]) -> str | None:
    """El candidato que se llama igual (sin contar mayúsculas, tildes ni SpA/Ltda.)."""
    claves = {clave_oferente(nombre), clave_oferente(sin_forma_legal(nombre))} - {""}
    return next((c for c in candidatos if {clave_oferente(c),
                                           clave_oferente(sin_forma_legal(c))} & claves), None)


def oferente_de(de: str, conocidos: Sequence[str],
                invitados_: Sequence[tuple[str, str | None]] = (),
                del_adjunto: str | None = None) -> str:
    """Nombre del oferente. '' si no hay cómo saberlo. En orden: un conocido o invitado que
    calce por nombre del remitente, por correo o por dominio; el proveedor escrito en el
    adjunto (`del_adjunto`); el nombre del remitente; el dominio escrito como nombre.
    `conocidos`: los que ya cotizaron; `invitados_`: (nombre, contacto) de los invitados."""
    nombre, direccion = parseaddr(de)
    nombre = " ".join(nombre.split())
    raiz = _raiz_dominio(direccion)
    claves = {clave_oferente(c) for c in conocidos}
    candidatos = [*conocidos, *(n for n, _ in invitados_ if clave_oferente(n) not in claves)]
    por_nombre = _mismo_nombre(nombre, candidatos) if nombre else None
    if por_nombre:
        return por_nombre
    por_contacto = _por_contacto(direccion, raiz, invitados_)
    if por_contacto:
        return por_contacto
    if raiz and len(raiz) >= 4:
        for conocido in candidatos:
            compacto = _compacto(conocido)
            if raiz in compacto or (len(compacto) >= 4 and compacto in raiz):
                return conocido
    adjunto = " ".join((del_adjunto or "").split())
    if adjunto:
        return _mismo_nombre(adjunto, candidatos) or adjunto
    if nombre:
        return nombre
    return dominio_legible(raiz) if raiz else ""


# --- procesamiento -------------------------------------------------------------------------

def _corto(texto: str | None) -> str:
    return " ".join((texto or "").split())[:MAX_LARGO_CAMPO]


def _registro_base(correo: CorreoEntrante) -> Json:
    return {"id": uuid.uuid4().hex[:16], "id_mensaje": correo.id_mensaje,
            "recibido_en": ahora_iso(), "fecha": _corto(correo.fecha),
            "remitente": _corto(correo.de), "asunto": _corto(correo.asunto),
            "estado": None, "motivo": None, "licitacion_id": None, "oferente": None,
            "adjuntos": [], "corrida_agente_id": None, "procesado_en": None,
            "clasificacion": None}


def _aceptables(adjuntos: Sequence[AdjuntoEntrante]) -> tuple[list[Json], list[Json]]:
    """Separa los adjuntos con extensión de cotización (xlsx/csv/pdf) del resto (firmas,
    imágenes), que se anotan como `omitido`."""
    aceptados, omitidos = [], []
    for a in adjuntos:
        try:
            nombre = subida.nombre_seguro(a.nombre)
        except subida.SubidaInvalida:
            omitidos.append({"nombre": _corto(a.nombre), "tipo": _corto(a.tipo),
                             "estado": "omitido", "motivo": "No es xlsx, csv ni pdf."})
            continue
        aceptados.append({"nombre": nombre, "tipo": _corto(a.tipo),
                          "contenido_base64": a.contenido_base64})
    return aceptados, omitidos


def _decodificar(adjunto: Mapping[str, Any]) -> bytes:
    crudo = adjunto.get("contenido_base64") or ""
    if len(crudo) > MAX_BASE64:
        raise subida.ArchivoMuyGrande(
            f"El archivo pesa más de {subida.MAX_BYTES // (1024 * 1024)} MB.")
    try:
        contenido = base64.b64decode(crudo, validate=False)
    except (binascii.Error, ValueError) as e:
        raise subida.SubidaInvalida("El contenido no es base64 válido.") from e
    return subida.validar_tamano(contenido)


def _cargar_adjunto(ctx: Contexto, licitacion_id: str, oferente: str,
                    adjunto: Mapping[str, Any]) -> tuple[Json, str | None]:
    """(resumen del adjunto, oferente con que quedó cargada la cotización o None)."""
    resumen = {"nombre": adjunto["nombre"], "tipo": adjunto.get("tipo", "")}
    try:
        contenido = subida.validar_contenido(adjunto["nombre"], _decodificar(adjunto))
        respuesta = carga_cotizacion.cargar(ctx.servicio, licitacion_id, oferente,
                                            adjunto["nombre"], contenido, ctx.interprete,
                                            ctx.redactor, ctx.fabrica_motor, correr_agente=False,
                                            origen="correo")
    except (subida.SubidaInvalida, subida.ArchivoIlegible, carga_cotizacion.ErrorGuardado,
            invitados.LicitacionCerrada) as e:
        return {**resumen, "estado": "error", "motivo": str(e)}, None
    return {**resumen, "bytes": len(contenido), "estado": "cargado", "motivo": None,
            "partidas_leidas": respuesta["partidas_leidas"],
            "reemplazada": respuesta["reemplazada"],
            "version": respuesta["version"],
            "hallazgos_nuevos": len(respuesta["hallazgos_nuevos"])}, respuesta["oferente"]


def _leer_adjunto(ctx: Contexto, licitacion_id: str, oferente: str, adjunto: Mapping[str, Any]
                  ) -> tuple[Json, Cotizacion | None, str | None]:
    """(resumen, cotización leída o None si falló, RUT usado). No guarda nada."""
    resumen = {"nombre": adjunto["nombre"], "tipo": adjunto.get("tipo", "")}
    try:
        contenido = subida.validar_contenido(adjunto["nombre"], _decodificar(adjunto))
        cot, rut = carga_cotizacion.leer(ctx.servicio, licitacion_id, oferente,
                                         adjunto["nombre"], contenido, ctx.interprete)
    except (subida.SubidaInvalida, subida.ArchivoIlegible, invitados.LicitacionCerrada) as e:
        return {**resumen, "estado": "error", "motivo": str(e)}, None, None
    return {**resumen, "bytes": len(contenido)}, cot, rut


def _cargar_combinados(ctx: Contexto, licitacion_id: str, oferente: str,
                       adjuntos: Sequence[Mapping[str, Any]]) -> list[tuple[Json, str | None]]:
    """Varios adjuntos de cotización del mismo oferente en el mismo correo (oferta partida por
    capítulo): se leen todos, se combinan en UNA versión (`union_cotizaciones.unir`) y se
    guarda una vez. Cada adjunto leído queda `cargado` con sus `partidas_leidas` y la misma
    `version`; los `hallazgos_nuevos` de la versión van en el primero (los demás, 0)."""
    leidos = [_leer_adjunto(ctx, licitacion_id, oferente, a) for a in adjuntos]
    cots = [c for _, c, _ in leidos if c is not None]
    if not cots:
        return [(r, None) for r, _, _ in leidos]
    rut = next((r for _, c, r in leidos if c is not None and r), None)
    try:
        respuesta = carga_cotizacion.guardar_leida(
            ctx.servicio, licitacion_id, union_cotizaciones.unir(cots), rut, ctx.redactor,
            ctx.fabrica_motor, correr_agente=False, origen="correo")
    except (carga_cotizacion.ErrorGuardado, invitados.LicitacionCerrada) as e:
        return [({**r, "estado": "error", "motivo": str(e)} if c is not None else r, None)
                for r, c, _ in leidos]
    salida: list[tuple[Json, str | None]] = []
    primero = True
    for r, c, _ in leidos:
        if c is None:
            salida.append((r, None))
            continue
        salida.append(({**r, "estado": "cargado", "motivo": None,
                        "partidas_leidas": subida.partidas_leidas(c),
                        "reemplazada": respuesta["reemplazada"],
                        "version": respuesta["version"],
                        "hallazgos_nuevos": len(respuesta["hallazgos_nuevos"]) if primero else 0},
                       respuesta["oferente"]))
        primero = False
    return salida


def hallazgos_del_correo(correo: Mapping[str, Any]) -> int:
    """Hallazgos nuevos que dejó el correo entero. Los correos guardados antes de contarlo así
    solo traen el conteo por adjunto: se suma ese."""
    total = correo.get("hallazgos_nuevos_correo")
    if isinstance(total, int):
        return total
    return sum(int(a.get("hallazgos_nuevos") or 0) for a in correo.get("adjuntos") or []
               if a.get("estado") == "cargado")


def _cerrar(registro: Json, estado: Estado, motivo: str | None) -> Json:
    return {**registro, "estado": estado, "motivo": motivo}


def _auditar(ctx: Contexto, registro: Json, accion: str, autor: str,
             antes: Any = None) -> None:
    cargados = [a for a in registro["adjuntos"] if a.get("estado") == "cargado"]
    auditoria.registrar(
        ctx.servicio.repo, licitacion_id=registro.get("licitacion_id"), accion=accion,
        objetivo=registro["id"], antes=antes,
        despues={"estado": registro["estado"], "motivo": registro["motivo"],
                 "oferente": registro.get("oferente"), "adjuntos_cargados": len(cargados),
                 "partidas_leidas": sum(a["partidas_leidas"] for a in cargados),
                 "hallazgos_nuevos": hallazgos_del_correo(registro)},
        autor=autor)


Grupo = tuple[str, list[Json]]  # (oferente, sus adjuntos)


def _proveedor(adjunto: Mapping[str, Any]) -> str | None:
    try:
        contenido = subida.validar_contenido(adjunto["nombre"], _decodificar(adjunto))
    except (subida.SubidaInvalida, subida.ArchivoMuyGrande):
        return None
    encontrado = proveedor_del_adjunto(adjunto["nombre"], contenido)
    return encontrado[:MAX_LARGO_CAMPO] if encontrado else None


def _grupos_por_oferente(ctx: Contexto, de: str, licitacion_id: str,
                         adjuntos: Sequence[Json]) -> list[Grupo]:
    """Adjuntos agrupados por oferente. Con una sola razón social escrita (o ninguna), todo es
    del oferente del correo (`oferente_de`, como siempre). Con varias, cada adjunto va con la
    suya (comparada con los que cotizaron y los invitados) y los que no la traen, con el
    oferente del correo. Mismo oferente -> mismo grupo (se combinan en una versión)."""
    conocidos = [c.oferente for c in ctx.servicio.resultado(licitacion_id).cotizaciones]
    invitados_ = invitados.para_ingesta(ctx.servicio, licitacion_id)
    proveedores = [(_proveedor(a), a) for a in adjuntos]
    escritos = [p for p, _ in proveedores if p]
    if len({clave_oferente(p) for p in escritos}) <= 1:
        return [(oferente_de(de, conocidos, invitados_, escritos[0] if escritos else None),
                 list(adjuntos))]
    del_correo = oferente_de(de, conocidos, invitados_)
    candidatos = [*conocidos, *(n for n, _ in invitados_)]
    grupos: dict[str, Grupo] = {}
    for p, a in proveedores:
        nombre = (oferente_de("", conocidos, invitados_, p) if p
                  else _por_nombre_archivo(a["nombre"], candidatos) or del_correo)
        clave = clave_oferente(nombre)
        previo = grupos.get(clave)
        grupos = {**grupos, clave: (previo[0], [*previo[1], a]) if previo else (nombre, [a])}
    return list(grupos.values())


def _alfanumerico(texto: str) -> str:
    return re.sub(r"[^0-9a-z]", "", clave_oferente(texto))


def _por_nombre_archivo(nombre_archivo: str, candidatos: Sequence[str]) -> str | None:
    """El candidato cuyo nombre (sin SpA/Ltda.) aparece en el nombre del archivo, para los
    que no traen la razón social legible (PDF): `cot-e-envolventes-tolten.pdf` -> Toltén."""
    tronco = _alfanumerico(nombre_archivo.rsplit(".", 1)[0])
    return next((c for c in candidatos
                 if len(k := _alfanumerico(sin_forma_legal(c))) >= MIN_NOMBRE_EN_ARCHIVO
                 and k in tronco), None)


def _resultado(resumen: Mapping[str, Any], oferente: str) -> str:
    if resumen.get("estado") == "cargado":
        return f"Cotización de {oferente}"
    return f"No se cargó: {resumen.get('motivo') or 'sin motivo'}"[:MAX_LARGO_CAMPO]


def _ids_hallazgos(ctx: Contexto, licitacion_id: str) -> set[str]:
    return {h["id"] for h in ctx.servicio.hallazgos(licitacion_id)}


def _cargar_grupos(ctx: Contexto, licitacion_id: str,
                   grupos: Sequence[Grupo]) -> tuple[list[Json], list[str], int]:
    """(resumen de cada adjunto, oferentes con alguna cotización cargada, hallazgos nuevos del
    correo). Los hallazgos nuevos se cuentan sobre la licitación entera, antes y después de
    todos los adjuntos: la cotización de un oferente también levanta hallazgos de los otros
    (con tres ofertas recién se compara el precio), y por adjunto esos no se contaban."""
    antes = _ids_hallazgos(ctx, licitacion_id)
    resumenes: list[Json] = []
    focos: list[str] = []
    for oferente, adjuntos in grupos:
        try:
            nombre = subida.validar_oferente(oferente)
        except subida.SubidaInvalida as e:
            resumenes += [{"nombre": a["nombre"], "tipo": a["tipo"], "estado": "error",
                           "motivo": f"No se pudo saber el oferente: {e}",
                           "resultado": "No reconocido: no se supo el oferente."}
                          for a in adjuntos]
            continue
        cargas = (_cargar_combinados(ctx, licitacion_id, nombre, adjuntos)
                  if len(adjuntos) > 1 else
                  [_cargar_adjunto(ctx, licitacion_id, nombre, a) for a in adjuntos])
        foco = next((o for _, o in reversed(cargas) if o), nombre)
        if any(r["estado"] == "cargado" for r, _ in cargas):
            focos.append(foco)
        resumenes += [{**r, "oferente": foco, "resultado": _resultado(r, foco)}
                      for r, _ in cargas]
    nuevos = len(_ids_hallazgos(ctx, licitacion_id) - antes) if focos else 0
    return resumenes, focos, nuevos


def _motivo_errores(resumenes: Sequence[Json]) -> str | None:
    con_error = [r for r in resumenes if r.get("estado") == "error"]
    return ("; ".join(f"{r['nombre']}: {r['motivo']}" for r in con_error)[:1000]
            if con_error else None)


def _correr_agente(ctx: Contexto, licitacion_id: str, focos: Sequence[str]) -> Json:
    """Una corrida por correo: enfocada si hubo un solo oferente; si no, la licitación."""
    corrida = agente.correr_o_cache(ctx.servicio, licitacion_id, True, ctx.redactor,
                                    ctx.fabrica_motor,
                                    foco=focos[0] if len(focos) == 1 else None, canal="correo")
    auditoria.correr_agente(ctx.servicio, licitacion_id, corrida, AUTOR_CORREO)
    return corrida


def _procesar(ctx: Contexto, bandeja: Bandeja, registro: Json, licitacion_id: str,
              grupos: Sequence[Grupo], omitidos: list[Json]) -> Json:
    adjuntos = [a for _, del_grupo in grupos for a in del_grupo]
    registro = {**registro, "licitacion_id": licitacion_id, "oferente": grupos[0][0] or None}
    if len(grupos) == 1:
        try:
            subida.validar_oferente(grupos[0][0])
        except subida.SubidaInvalida as e:
            cerrado = _cerrar({**registro, "adjuntos": omitidos + [
                {"nombre": a["nombre"], "tipo": a["tipo"], "estado": "pendiente"}
                for a in adjuntos]}, "error", f"No se pudo saber el oferente: {e}")
            bandeja.guardar(cerrado, adjuntos)
            return cerrado
    resumenes, focos, nuevos = _cargar_grupos(ctx, licitacion_id, grupos)
    registro = {**registro, "oferente": "; ".join(focos)[:MAX_LARGO_CAMPO] or registro["oferente"],
                "adjuntos": omitidos + resumenes, "hallazgos_nuevos_correo": nuevos,
                "procesado_en": ahora_iso()}
    if not focos:
        motivos = "; ".join(f"{r['nombre']}: {r['motivo']}" for r in resumenes)
        cerrado = _cerrar(registro, "error", motivos[:1000])
        bandeja.guardar(cerrado, adjuntos)
        return cerrado
    corrida = _correr_agente(ctx, licitacion_id, focos)
    cerrado = _cerrar({**registro, "corrida_agente_id": corrida.get("corrida_id")},
                      "procesado", _motivo_errores(resumenes))
    bandeja.guardar(cerrado, None)  # ya cargado: no se guardan los archivos
    return cerrado


def _licitacion_existente(servicio: Servicio, codigo: str | None) -> tuple[str | None, str]:
    if codigo is None:
        return None, ("El correo no dice a qué licitación va: no trae el código de la "
                      "licitación en el asunto ni en la dirección.")
    try:
        servicio.resultado(codigo)
    except NoEncontrado:
        return None, f"El código «{codigo}» no corresponde a ninguna licitación."
    return codigo, ""


def _pendientes(registro: Json, adjuntos: Sequence[Json], omitidos: list[Json]) -> Json:
    return {**registro, "adjuntos": omitidos + [
        {"nombre": a["nombre"], "tipo": a["tipo"], "estado": "pendiente"} for a in adjuntos]}


def _motivo_cerrada(servicio: Servicio, licitacion_id: str) -> str | None:
    """El motivo si la licitación ya no recibe cotizaciones; None si está abierta."""
    try:
        invitados.exigir_abierta(servicio, licitacion_id)
    except invitados.LicitacionCerrada as e:
        return f"Licitación cerrada: {e}"
    return None


def _contenido_o_none(adjunto: Mapping[str, Any]) -> bytes | None:
    try:
        return subida.validar_contenido(adjunto["nombre"], _decodificar(adjunto))
    except (subida.SubidaInvalida, subida.ArchivoMuyGrande):
        return None


def _clasificar(ctx: Contexto, correo: CorreoEntrante, codigo: str | None,
                adjuntos: Sequence[Json]
                ) -> tuple[clasificacion_correo.Clasificacion,
                           list[clasificacion_correo.LecturaAdjunto]]:
    leidas: list[clasificacion_correo.LecturaAdjunto] = []

    def lecturas() -> list[clasificacion_correo.LecturaAdjunto]:
        leidas.extend(clasificacion_correo.lecturas_de(adjuntos, _contenido_o_none))
        return leidas
    clasif = clasificacion_correo.clasificar(codigo, correo.asunto, correo.texto, lecturas,
                                             ctx.cliente_llm)
    return clasif, leidas


def _crear_licitacion(ctx: Contexto, bandeja: Bandeja, registro: Json, correo: CorreoEntrante,
                      adjuntos: list[Json], omitidos: list[Json],
                      lecturas: Sequence[clasificacion_correo.LecturaAdjunto]) -> Json:
    """Correo `licitacion`: crea la licitación con el itemizado adjunto. Si no se puede, queda
    `error` con el motivo y sus adjuntos pendientes (no se crea nada)."""
    if len(adjuntos) > 1 and not lecturas:  # la regla no los leyó: hacen falta para elegir
        lecturas = clasificacion_correo.lecturas_de(adjuntos, _contenido_o_none)
    try:
        elegido = licitacion_correo.elegir_itemizado(adjuntos, lecturas)
        contenido = _decodificar(elegido)
        creada = licitacion_correo.crear(ctx.servicio, correo.asunto, correo.texto,
                                         correo.id_mensaje, registro["id"],
                                         elegido["nombre"], contenido)
    except (licitacion_correo.SinItemizado, creadas.ItemizadoIlegible,
            creadas.DemasiadasLicitaciones, subida.SubidaInvalida,
            subida.ArchivoMuyGrande) as e:
        cerrado = _cerrar(_pendientes(registro, adjuntos, omitidos), "error",
                          f"No se pudo crear la licitación: {e}"[:1000])
        bandeja.guardar(cerrado, adjuntos)
        return cerrado
    itemizado = {"nombre": elegido["nombre"], "tipo": elegido["tipo"], "estado": "cargado",
                 "motivo": None, "bytes": len(contenido), "partidas_leidas": creada.partidas,
                 "hallazgos_nuevos": 0, "resultado": "Licitación creada"}
    por_nombre = {l.nombre: l for l in lecturas}
    resto = [a for a in adjuntos if a is not elegido]
    otros_itemizados = [a for a in resto if _parece_itemizado(por_nombre.get(a["nombre"]))]
    no_reconocidos = [{"nombre": a["nombre"], "tipo": a["tipo"], "estado": "omitido",
                       "motivo": f"No se usó: parece otro itemizado (sin precios); la "
                                 f"licitación se creó con {creada.archivo}.",
                       "resultado": "No reconocido: parece otro itemizado, sin precios."}
                      for a in otros_itemizados]
    cotizaciones = [a for a in resto if a not in otros_itemizados]
    resumenes: list[Json] = []
    focos: list[str] = []
    nuevos = 0
    if cotizaciones:
        grupos = _grupos_por_oferente(ctx, correo.de, creada.licitacion_id, cotizaciones)
        resumenes, focos, nuevos = _cargar_grupos(ctx, creada.licitacion_id, grupos)
    corrida = _correr_agente(ctx, creada.licitacion_id, focos) if focos else {}
    cerrado = _cerrar({**registro, "licitacion_id": creada.licitacion_id,
                       "licitacion_creada": True,
                       "oferente": "; ".join(focos)[:MAX_LARGO_CAMPO] or None,
                       "corrida_agente_id": corrida.get("corrida_id"),
                       "adjuntos": omitidos + [itemizado] + no_reconocidos + resumenes,
                       "hallazgos_nuevos_correo": nuevos, "procesado_en": ahora_iso()},
                      "procesado", _motivo_errores(resumenes))
    bandeja.guardar(cerrado, None)
    return cerrado


def _parece_itemizado(lectura: clasificacion_correo.LecturaAdjunto | None) -> bool:
    """Planilla con partidas y sin precios (la misma vara que la heurística)."""
    return (lectura is not None and (lectura.partidas or 0) >= clasificacion_correo.MIN_PARTIDAS
            and lectura.proporcion_precio <= clasificacion_correo.MAX_PROPORCION_SIN_PRECIO)


def _por_clasificar(bandeja: Bandeja, registro: Json, adjuntos: list[Json],
                    omitidos: list[Json], motivo: str) -> Json:
    cerrado = _cerrar(_pendientes(registro, adjuntos, omitidos), "por_clasificar",
                      motivo[:1000])
    bandeja.guardar(cerrado, adjuntos)
    return cerrado


def _procesando_vencido(registro: Mapping[str, Any]) -> bool:
    if registro.get("estado") != "procesando":
        return False
    try:
        desde = datetime.fromisoformat(str(registro.get("recibido_en")))
    except ValueError:
        return True
    return (datetime.now(timezone.utc) - desde).total_seconds() > PROCESANDO_VENCE_S


def recibir(ctx: Contexto, bandeja: Bandeja, correo: CorreoEntrante) -> Json:
    """Procesa un correo entrante y lo deja en la bandeja con su estado.

    El correo entra a la bandeja como `procesando` apenas llega (crear la licitación, cargar
    las cotizaciones y correr el agente toma su tiempo, y la licitación aparece antes que el
    correo). Un reintento con el mismo Message-ID es duplicado, salvo que el registro anterior
    esté archivado («Limpiar demo») o haya quedado `procesando` a medias."""
    ya = bandeja.por_mensaje(correo.id_mensaje) if correo.id_mensaje else None
    if ya is not None and not ya.get("archivado") and not _procesando_vencido(ya):
        return {**ya, "duplicado": True}
    registro = _registro_base(correo)
    if ya is not None and not ya.get("archivado"):  # procesando a medias: mismo registro
        registro = {**registro, "id": ya["id"]}
    adjuntos, omitidos = _aceptables(correo.adjuntos)
    if adjuntos:
        bandeja.guardar(_cerrar(_pendientes(registro, adjuntos, omitidos), "procesando", None),
                        None)
    try:
        cerrado = _clasificar_y_cargar(ctx, bandeja, correo, registro, adjuntos, omitidos)
    except Exception:
        bandeja.guardar(_cerrar(_pendientes(registro, adjuntos, omitidos), "error", MOTIVO_FALLA),
                        adjuntos or None)
        raise
    _auditar(ctx, cerrado, "ingesta_correo", AUTOR_CORREO)
    return cerrado


def _clasificar_y_cargar(ctx: Contexto, bandeja: Bandeja, correo: CorreoEntrante,
                         registro: Json, adjuntos: list[Json], omitidos: list[Json]) -> Json:
    if not adjuntos:
        cerrado = _cerrar({**registro, "adjuntos": omitidos}, "sin_adjunto",
                          "El correo no trae adjuntos xlsx, csv ni pdf.")
        bandeja.guardar(cerrado, None)
        return cerrado
    codigo = codigo_licitacion(correo)
    clasif, lecturas = _clasificar(ctx, correo, codigo, adjuntos)
    registro = {**registro, "clasificacion": clasif.json()}
    if clasif.etiqueta == "licitacion" and clasif.metodo == "regla":
        cerrado = _crear_licitacion(ctx, bandeja, registro, correo, adjuntos, omitidos, lecturas)
    elif clasif.etiqueta == "licitacion":
        cerrado = _por_clasificar(bandeja, registro, adjuntos, omitidos, MOTIVO_SUGERIDA)
    elif clasif.etiqueta != "cotizacion":
        cerrado = _por_clasificar(bandeja, registro, adjuntos, omitidos,
                                  f"No se sabe si es licitación o cotización: {clasif.razon}")
    else:
        licitacion_id, motivo = _licitacion_existente(ctx.servicio, codigo)
        cerrada = _motivo_cerrada(ctx.servicio, licitacion_id) if licitacion_id else None
        if licitacion_id is None:
            cerrado = _cerrar(_pendientes(registro, adjuntos, omitidos), "sin_licitacion", motivo)
            bandeja.guardar(cerrado, adjuntos)
        elif cerrada is not None:
            cerrado = _cerrar({**_pendientes(registro, adjuntos, omitidos),
                               "licitacion_id": licitacion_id}, "error", cerrada)
            bandeja.guardar(cerrado, adjuntos)
        else:
            grupos = _grupos_por_oferente(ctx, correo.de, licitacion_id, adjuntos)
            cerrado = _procesar(ctx, bandeja, registro, licitacion_id, grupos, omitidos)
    return cerrado


def asignar(ctx: Contexto, bandeja: Bandeja, correo_id: str, asignacion: AsignacionCorreo,
            autor: str) -> Json:
    """Una persona dice a qué licitación y oferente va un correo que no se pudo rutear.
    Lanza `NoEncontrado` (correo o licitación), `Conflicto` (también si la licitación está
    cerrada o adjudicada) o `subida.SubidaInvalida`."""
    registro = bandeja.obtener(correo_id)
    if registro is None:
        raise NoEncontrado(f"No hay un correo {correo_id} en la bandeja")
    if registro["estado"] not in ASIGNABLES:
        raise Conflicto(f"El correo está «{registro['estado']}»: no hay nada que asignar.")
    adjuntos = bandeja.adjuntos_pendientes(correo_id)
    if not adjuntos:
        raise Conflicto("El correo no tiene adjuntos pendientes para cargar.")
    ctx.servicio.resultado(asignacion.licitacion_id)  # NoEncontrado -> 404
    cerrada = _motivo_cerrada(ctx.servicio, asignacion.licitacion_id)
    if cerrada is not None:
        raise Conflicto(cerrada)
    oferente = subida.validar_oferente(asignacion.oferente)
    omitidos = [a for a in registro["adjuntos"] if a.get("estado") == "omitido"]
    antes = {"estado": registro["estado"], "licitacion_id": registro.get("licitacion_id")}
    cerrado = _procesar(ctx, bandeja, {**registro, "motivo": None}, asignacion.licitacion_id,
                        [(oferente, list(adjuntos))], omitidos)
    _auditar(ctx, cerrado, "asignar_correo", autor, antes=antes)
    return cerrado


def descartar(ctx: Contexto, bandeja: Bandeja, correo_id: str, motivo: str | None,
              autor: str) -> Json:
    """Una persona descarta un correo `sin_licitacion`, `por_clasificar` o `error` (spam,
    duplicado, no era una cotización): queda `descartado` con cuándo y por qué (quién, en la auditoría), y se borran sus adjuntos
    pendientes. Lanza `NoEncontrado` o `Conflicto` (ya procesado, sin adjunto o descartado)."""
    registro = bandeja.obtener(correo_id)
    if registro is None:
        raise NoEncontrado(f"No hay un correo {correo_id} en la bandeja")
    if registro["estado"] not in DESCARTABLES:
        raise Conflicto(f"El correo está «{registro['estado']}»: solo se descartan los que "
                        "esperan asignación (sin_licitacion, por_clasificar o error).")
    nota = " ".join((motivo or "").split())[:MAX_MOTIVO_DESCARTE] or None
    antes = {"estado": registro["estado"], "motivo": registro.get("motivo")}
    descartado = {**_cerrar(registro, "descartado", nota or "Descartado por una persona."),
                  "estado_anterior": registro["estado"], "motivo_anterior": registro.get("motivo"),
                  "descartado_en": ahora_iso()}  # quién: en la auditoría (la bandeja es pública)
    bandeja.guardar(descartado, None)  # ya nadie lo va a asignar: fuera los adjuntos
    auditoria.registrar(ctx.servicio.repo, licitacion_id=registro.get("licitacion_id"),
                        accion="descartar_correo", objetivo=correo_id, antes=antes,
                        despues={"estado": "descartado", "motivo": descartado["motivo"]},
                        autor=autor)
    return descartado
