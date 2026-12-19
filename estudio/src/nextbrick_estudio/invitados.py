"""Ciclo de vida de la licitación: fecha de cierre, estado y oferentes invitados (sin enviar correos).

Estado derivado (`estado`):
  - `adjudicada` si la persona registró una adjudicación;
  - `cerrada` si la persona la cerró (`PATCH /licitaciones/{id}`);
  - `vencida` si pasó `fecha_cierre` y sigue abierta;
  - `abierta` en otro caso.
Con `cerrada` o `adjudicada` ya no se reciben cotizaciones (409).

Estado de cada invitado: `cotizó` si alguna cotización calza por nombre normalizado (o nombre
corto) o por RUT; si no, `declinó` si registró que declina; si no, `invitado`.

Las licitaciones demo se precargan la primera vez (y otra vez después de `reiniciar`): sus
oferentes como invitados, más uno ficticio que todavía no cotiza, y cierre en 7 días.
El reloj es `ahora` (los tests lo cambian).
"""

from __future__ import annotations

import logging
import re
import unicodedata
from collections.abc import Mapping, Sequence
from datetime import datetime, time, timedelta, timezone, tzinfo
from typing import Any, Literal

from nextbrick_estudio.invitados_almacen import AlmacenCiclo, almacen_de
from nextbrick_estudio.pipeline import clave_oferente, slug

logger = logging.getLogger("nextbrick.estudio.invitados")

Json = dict[str, Any]
EstadoLicitacion = Literal["abierta", "vencida", "cerrada", "adjudicada"]
EstadoManual = Literal["abierta", "cerrada"]
EstadoInvitado = Literal["invitado", "cotizó", "declinó"]

def _zona_chile() -> tzinfo:
    """Hora de Chile continental con su cambio de horario (-03:00 en verano, -04:00 en
    invierno). `tzdata` va en las dependencias (Vercel puede no traer la base del sistema); si
    igual faltara, -03:00 como antes."""
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo("America/Santiago")
    except Exception:  # noqa: BLE001 - sin base de zonas horarias
        return timezone(timedelta(hours=-3))


CHILE = _zona_chile()  # una fecha sin zona se lee en hora de Chile
DIAS_CIERRE_DEMO = 7
HORA_CIERRE = time(18, 0)
MAX_INVITADOS = 100
MAX_POR_PEDIDO = 50
MAX_NOMBRE = 120
MAX_CONTACTO = 200
MAX_MOTIVO = 300
_RUT = re.compile(r"^\d{1,2}\.?\d{3}\.?\d{3}-?[\dkK]$")

# Uno por licitación demo: invitado que todavía no cotiza (datos ficticios, dominio .example).
FALTANTE_DEMO: dict[str, Json] = {
    "mirador-sanitarias": {"nombre": "Montajes Quebrada Verde", "rut": "79.121.212-1",
                           "contacto": "estudios@quebradaverde.example"},
    "alto-maule-electricas": {"nombre": "Lumen Andes Eléctrica", "rut": "79.343.434-3",
                              "contacto": "cotizaciones@lumenandes.example"},
}


class DatoInvalido(ValueError):
    """Entrada que no se puede guardar (422)."""


class LicitacionCerrada(RuntimeError):
    """La licitación ya no recibe cotizaciones ni recordatorios (409)."""


class InvitadoNoEncontrado(LookupError):
    pass


class InvitadoYaRespondio(RuntimeError):
    """Recordatorio a quien ya cotizó o declinó (409)."""


def ahora() -> datetime:
    return datetime.now(timezone.utc)


def _ahora() -> datetime:
    return ahora()  # se resuelve en cada llamada: los tests reemplazan `ahora`


def _iso(fecha: datetime) -> str:
    return fecha.isoformat(timespec="seconds")


# --- validación -------------------------------------------------------------------------

def _texto(valor: Any, maximo: int) -> str:
    if valor is None:
        return ""
    if not isinstance(valor, str):
        raise DatoInvalido("Se esperaba texto")
    visibles = "".join(c for c in valor if unicodedata.category(c)[0] != "C")
    return " ".join(visibles.split())[:maximo].strip()


def leer_fecha(valor: Any) -> datetime | None:
    """ISO `2026-12-24` (cierra a las 18:00 de Chile) o `2026-12-24T15:00[-03:00]`."""
    if valor is None or valor == "":
        return None
    if not isinstance(valor, str):
        raise DatoInvalido("fecha_cierre debe ser una fecha ISO, p. ej. 2026-12-24T18:00-03:00")
    try:
        if len(valor.strip()) == 10:
            fecha = datetime.combine(datetime.fromisoformat(valor.strip()).date(), HORA_CIERRE)
        else:
            fecha = datetime.fromisoformat(valor.strip().replace("Z", "+00:00"))
    except ValueError as e:
        raise DatoInvalido(f"fecha_cierre no es una fecha ISO válida: {valor!r}") from e
    return fecha if fecha.tzinfo else fecha.replace(tzinfo=CHILE)


def normalizar_rut(rut: str | None) -> str:
    return re.sub(r"[^0-9K]", "", (rut or "").upper())


def formatear_rut(rut: str) -> str:
    """`76123456-7`, `76.123.456-7` o `761234567` -> `76.123.456-7` (como en el histórico)."""
    limpio = normalizar_rut(rut)
    cuerpo, dv = limpio[:-1], limpio[-1]
    return f"{int(cuerpo):,}".replace(",", ".") + f"-{dv}"


def digito_verificador(cuerpo: str) -> str:
    """Módulo 11 del RUT chileno: `76123456` -> `0`; 10 es `K` y 11 es `0`."""
    suma = sum(int(d) * (2 + i % 6) for i, d in enumerate(reversed(cuerpo)))
    resto = 11 - suma % 11
    return {11: "0", 10: "K"}.get(resto, str(resto))


def rut_valido(rut: str | None) -> bool | None:
    """Si el dígito verificador calza (None sin RUT o sin forma de RUT). Solo informa: un RUT
    con el dígito malo no se rechaza (los de la demo son ficticios); queda `rut_valido: false`."""
    limpio = normalizar_rut(rut)
    if not rut or not _RUT.match(str(rut).replace(" ", "")):
        return None
    return digito_verificador(limpio[:-1]) == limpio[-1]


def aviso_rut(rut: str | None) -> str | None:
    """Advertencia para mostrar si el dígito verificador no calza; None si calza o no hay."""
    if rut_valido(rut) is not False:
        return None
    return (f"El dígito verificador del RUT {rut} no calza: revisa que esté bien escrito "
            "(se guardó igual).")


def validar_rut(rut: str | None) -> str | None:
    """RUT opcional con el mismo formato que piden los invitados; lo devuelve formateado.
    Lanza `DatoInvalido` si no tiene forma de RUT."""
    limpio = _texto(rut, 20)
    if not limpio:
        return None
    if not _RUT.match(limpio.replace(" ", "")):
        raise DatoInvalido(f"RUT inválido: {limpio} (formato 76.123.456-7).")
    return formatear_rut(limpio)


def validar_invitado(crudo: Mapping[str, Any]) -> Json:
    nombre = _texto(crudo.get("nombre"), MAX_NOMBRE)
    if len(nombre) < 2:
        raise DatoInvalido("Cada invitado necesita «nombre» (la empresa, mínimo 2 letras).")
    rut = _texto(crudo.get("rut"), 20) or None
    if rut and not _RUT.match(rut.replace(" ", "")):
        raise DatoInvalido(f"RUT inválido para {nombre}: {rut} (formato 76.123.456-7).")
    contacto = _texto(crudo.get("contacto"), MAX_CONTACTO) or None
    return {"nombre": nombre, "rut": rut, "contacto": contacto}


# --- ciclo (fecha y estado) ---------------------------------------------------------------

def _almacen(servicio: Any) -> AlmacenCiclo:
    return almacen_de(servicio.repo)


def _es_demo(servicio: Any, licitacion_id: str) -> bool:
    try:
        return servicio.repo.licitacion_creada(licitacion_id) is None
    except Exception:
        logger.warning("No se pudo saber si la licitación es demo", exc_info=True)
        return False


def _semilla(servicio: Any, licitacion_id: str) -> tuple[Json, list[tuple[str, Json]]]:
    momento = _ahora()
    cierre = datetime.combine((momento.astimezone(CHILE) + timedelta(days=DIAS_CIERRE_DEMO))
                              .date(), HORA_CIERRE, CHILE)
    ciclo = {"fecha_cierre": _iso(cierre), "estado": "abierta", "sembrada": True}
    base = servicio.resultado_base(licitacion_id)
    crudos = [{"nombre": c.oferente, "rut": c.recepcion.rut, "contacto": None}
              for c in base.cotizaciones]
    faltante = FALTANTE_DEMO.get(licitacion_id)
    crudos = [*crudos, faltante] if faltante else crudos
    invitados: list[tuple[str, Json]] = []
    for crudo in crudos:
        iid = _nuevo_id(crudo["nombre"], {i for i, _ in invitados})
        invitados = [*invitados, (iid, _nuevo_invitado(iid, crudo, momento,
                                                        ficticio=crudo is faltante))]
    return ciclo, invitados


def asegurar_semilla(servicio: Any, licitacion_id: str) -> None:
    """En una demo sin ciclo, precarga invitados y fecha de cierre. Nunca lanza."""
    almacen = _almacen(servicio)
    try:
        if almacen.ciclo(licitacion_id) is not None or not _es_demo(servicio, licitacion_id):
            return
        ciclo, invitados = _semilla(servicio, licitacion_id)
        almacen.sembrar(licitacion_id, ciclo, invitados)
    except Exception:
        logger.warning("No se pudo precargar el ciclo de la demo", exc_info=True)


def _ciclo(servicio: Any, licitacion_id: str) -> Mapping[str, Any]:
    asegurar_semilla(servicio, licitacion_id)
    try:
        return _almacen(servicio).ciclo(licitacion_id) or {}
    except Exception:
        logger.warning("No se pudo leer el ciclo de la licitación", exc_info=True)
        return {}


def _adjudicada(servicio: Any, licitacion_id: str) -> bool:
    try:
        return servicio.repo.adjudicacion(licitacion_id) is not None
    except Exception:
        logger.warning("No se pudo leer la adjudicación", exc_info=True)
        return False


def dias_para(fecha: datetime | None, momento: datetime) -> int | None:
    """Días de calendario (hora de Chile) hasta el cierre: 0 = cierra hoy, negativo = pasó."""
    if fecha is None:
        return None
    return (fecha.astimezone(CHILE).date() - momento.astimezone(CHILE).date()).days


def derivar(ciclo: Mapping[str, Any], adjudicada: bool) -> Json:
    """Las tres claves nuevas de la licitación: `estado`, `fecha_cierre`, `dias_para_cierre`."""
    fecha = leer_fecha(ciclo.get("fecha_cierre"))
    momento = _ahora()
    estado: EstadoLicitacion
    if adjudicada:
        estado = "adjudicada"
    elif ciclo.get("estado") == "cerrada":
        estado = "cerrada"
    elif fecha is not None and fecha <= momento:
        estado = "vencida"
    else:
        estado = "abierta"
    return {"estado": estado, "fecha_cierre": _iso(fecha) if fecha else None,
            "dias_para_cierre": dias_para(fecha, momento)}


def estado(servicio: Any, licitacion_id: str) -> Json:
    return derivar(_ciclo(servicio, licitacion_id), _adjudicada(servicio, licitacion_id))


def exigir_abierta(servicio: Any, licitacion_id: str) -> None:
    """Lanza `LicitacionCerrada` si ya no recibe cotizaciones (cerrada o adjudicada)."""
    actual = estado(servicio, licitacion_id)["estado"]
    if actual in ("cerrada", "adjudicada"):
        nombre = _nombre(servicio, licitacion_id)
        raise LicitacionCerrada(
            f"La licitación «{nombre}» está cerrada: ya no recibe cotizaciones. "
            "Para recibir otra, vuelve a abrir la recepción."
            if actual == "cerrada" else
            f"La licitación «{nombre}» está adjudicada: ya no recibe cotizaciones.")


def _nombre(servicio: Any, licitacion_id: str) -> str:
    """El nombre de la licitación para los mensajes; el id si no se puede leer."""
    try:
        return servicio.resultado_base(licitacion_id).licitacion.nombre or licitacion_id
    except Exception:  # el mensaje nunca rompe por el nombre
        logger.warning("No se pudo leer el nombre de %s", licitacion_id, exc_info=True)
        return licitacion_id


def cambiar(servicio: Any, licitacion_id: str, cambios: Mapping[str, Any]) -> tuple[Json, Json]:
    """Aplica `{fecha_cierre?, estado?}` (solo las claves presentes). (antes, después)."""
    servicio.resultado_base(licitacion_id)  # NoEncontrado -> 404
    previo = dict(_ciclo(servicio, licitacion_id))
    nuevo = dict(previo)
    if "fecha_cierre" in cambios:
        fecha = leer_fecha(cambios["fecha_cierre"])
        nuevo = {**nuevo, "fecha_cierre": _iso(fecha) if fecha else None}
    if "estado" in cambios and cambios["estado"] is not None:
        if cambios["estado"] not in ("abierta", "cerrada"):
            raise DatoInvalido("estado debe ser «abierta» o «cerrada» (la adjudicación se "
                               "registra en POST /adjudicacion).")
        nuevo = {**nuevo, "estado": cambios["estado"]}
    _almacen(servicio).guardar_ciclo(licitacion_id, {**nuevo, "sembrada": True})
    adjudicada = _adjudicada(servicio, licitacion_id)
    return derivar(previo, adjudicada), derivar(nuevo, adjudicada)


def con_ciclo(servicio: Any, licitacion: Mapping[str, Any]) -> Json:
    """El detalle de `GET /licitaciones/{id}` con las claves nuevas (no cambia las otras)."""
    lic = licitacion["id"]
    return {**licitacion, **estado(servicio, lic),
            "invitados_pendientes": len(faltan(servicio, lic))}


def con_ciclo_lista(servicio: Any, filas: Sequence[Mapping[str, Any]]) -> list[Json]:
    """El listado con `estado`, `fecha_cierre`, `dias_para_cierre` e `invitados_pendientes`."""
    almacen = _almacen(servicio)
    try:
        ciclos = almacen.ciclos()
        for f in filas:
            if f.get("demo") and f["id"] not in ciclos:
                asegurar_semilla(servicio, f["id"])
        ciclos = almacen.ciclos()
        todos = almacen.conteo_invitados()
    except Exception:
        logger.warning("No se pudo leer el ciclo de las licitaciones", exc_info=True)
        ciclos, todos = {}, {}
    return [{**f, **derivar(ciclos.get(f["id"], {}), bool(f.get("adjudicada"))),
             "invitados_pendientes": _pendientes(servicio, f["id"], todos.get(f["id"], ()))}
            for f in filas]


def _pendientes(servicio: Any, licitacion_id: str, invitados: Sequence[Mapping]) -> int:
    if not invitados:
        return 0
    try:
        indice = _indice_cotizaciones(servicio, licitacion_id)
    except Exception:
        logger.warning("No se pudieron leer las cotizaciones", exc_info=True)
        return 0
    return sum(1 for i in invitados if _estado_invitado(i, indice)[0] == "invitado")


# --- invitados --------------------------------------------------------------------------

def _nuevo_id(nombre: str, usados: set[str]) -> str:
    base = slug(nombre)[:40].strip("-") or "invitado"
    if base not in usados:
        return base
    n = 2
    while f"{base}-{n}" in usados:
        n += 1
    return f"{base}-{n}"


def _nuevo_invitado(iid: str, crudo: Mapping[str, Any], momento: datetime,
                    ficticio: bool = False) -> Json:
    return {"id": iid, "nombre": crudo["nombre"], "rut": crudo.get("rut"),
            "contacto": crudo.get("contacto"), "invitado_en": _iso(momento), "declino": None,
            "recordatorios": 0, "ultimo_recordatorio": None, "ficticio": ficticio}


def _indice_cotizaciones(servicio: Any, licitacion_id: str) -> dict[str, str]:
    """clave -> oferente: nombre normalizado, nombre corto normalizado y RUT sin formato."""
    indice: dict[str, str] = {}
    for c in servicio.resultado(licitacion_id).cotizaciones:
        claves = {f"n:{clave_oferente(c.oferente)}", f"n:{clave_oferente(c.recepcion.corto)}"}
        rut = normalizar_rut(c.recepcion.rut)
        claves = claves | ({f"r:{rut}"} if rut else set())
        indice = {**indice, **{k: c.oferente for k in claves if k not in indice}}
    return indice


def _estado_invitado(inv: Mapping[str, Any], indice: Mapping[str, str]) -> tuple[EstadoInvitado,
                                                                                 str | None]:
    rut = normalizar_rut(inv.get("rut"))
    oferente = indice.get(f"n:{clave_oferente(inv['nombre'])}") or (
        indice.get(f"r:{rut}") if rut else None)
    if oferente:
        return "cotizó", oferente
    return ("declinó" if inv.get("declino") else "invitado"), None


def _invitados_crudos(servicio: Any, licitacion_id: str) -> tuple[Mapping[str, Any], ...]:
    asegurar_semilla(servicio, licitacion_id)
    try:
        return _almacen(servicio).invitados(licitacion_id)
    except Exception:
        logger.warning("No se pudieron leer los invitados", exc_info=True)
        return ()


def _vista(inv: Mapping[str, Any], indice: Mapping[str, str]) -> Json:
    est, oferente = _estado_invitado(inv, indice)
    return {**dict(inv), "estado": est, "oferente_cotizacion": oferente,
            "rut_valido": rut_valido(inv.get("rut"))}


def lista(servicio: Any, licitacion_id: str) -> Json:
    """Respuesta de `GET /licitaciones/{id}/invitados`."""
    servicio.resultado_base(licitacion_id)  # NoEncontrado -> 404
    indice = _indice_cotizaciones(servicio, licitacion_id)
    vistos = [_vista(i, indice) for i in _invitados_crudos(servicio, licitacion_id)]
    invitados_oferentes = {v["oferente_cotizacion"] for v in vistos if v["oferente_cotizacion"]}
    sin_invitar = sorted({o for o in indice.values() if o not in invitados_oferentes})
    cuenta = {e: sum(1 for v in vistos if v["estado"] == e) for e in ("invitado", "cotizó",
                                                                      "declinó")}
    return {"licitacion_id": licitacion_id, **estado(servicio, licitacion_id),
            "invitados": vistos,
            "resumen": {"total": len(vistos), "cotizaron": cuenta["cotizó"],
                        "declinaron": cuenta["declinó"], "faltan": cuenta["invitado"]},
            "faltan": [v["nombre"] for v in vistos if v["estado"] == "invitado"],
            "cotizaron_sin_invitacion": sin_invitar}


def faltan(servicio: Any, licitacion_id: str) -> list[Json]:
    """Invitados que todavía no cotizan ni declinan."""
    try:
        indice = _indice_cotizaciones(servicio, licitacion_id)
    except Exception:
        logger.warning("No se pudieron leer las cotizaciones", exc_info=True)
        return []
    return [v for v in (_vista(i, indice) for i in _invitados_crudos(servicio, licitacion_id))
            if v["estado"] == "invitado"]


def invitar(servicio: Any, licitacion_id: str, crudos: Sequence[Mapping[str, Any]]) -> Json:
    """Suma invitados; los repetidos (mismo nombre normalizado o RUT) se informan y no se
    duplican. Devuelve la lista con `agregados` y `repetidos`."""
    servicio.resultado_base(licitacion_id)
    if not crudos:
        raise DatoInvalido("Envía al menos un invitado: [{nombre, rut?, contacto?}].")
    if len(crudos) > MAX_POR_PEDIDO:
        raise DatoInvalido(f"Máximo {MAX_POR_PEDIDO} invitados por pedido.")
    validos = [validar_invitado(c) for c in crudos]
    actuales = list(_invitados_crudos(servicio, licitacion_id))
    if len(actuales) + len(validos) > MAX_INVITADOS:
        raise DatoInvalido(f"Máximo {MAX_INVITADOS} invitados por licitación.")
    momento = _ahora()
    claves = {f"n:{clave_oferente(i['nombre'])}" for i in actuales} | {
        f"r:{normalizar_rut(i.get('rut'))}" for i in actuales if i.get("rut")}
    usados = {i["id"] for i in actuales}
    agregados: list[Json] = []
    repetidos: list[str] = []
    for v in validos:
        mias = {f"n:{clave_oferente(v['nombre'])}"} | (
            {f"r:{normalizar_rut(v['rut'])}"} if v["rut"] else set())
        if mias & claves:
            repetidos = [*repetidos, v["nombre"]]
            continue
        iid = _nuevo_id(v["nombre"], usados)
        nuevo = _nuevo_invitado(iid, v, momento)
        _almacen(servicio).guardar_invitado(licitacion_id, iid, nuevo)
        agregados, usados, claves = [*agregados, nuevo], usados | {iid}, claves | mias
    avisos = [a for a in (aviso_rut(n.get("rut")) for n in agregados) if a]
    return {**lista(servicio, licitacion_id), "agregados": [a["id"] for a in agregados],
            "repetidos": repetidos, "avisos_rut": avisos}


def _invitado(servicio: Any, licitacion_id: str, invitado_id: str) -> Mapping[str, Any]:
    servicio.resultado_base(licitacion_id)
    inv = next((i for i in _invitados_crudos(servicio, licitacion_id)
                if i["id"] == invitado_id), None)
    if inv is None:
        raise InvitadoNoEncontrado(f"No existe el invitado {invitado_id} en {licitacion_id}")
    return inv


def declinar(servicio: Any, licitacion_id: str, invitado_id: str,
             motivo: str | None) -> tuple[Json, Json]:
    """Registra que declina. (antes, invitado actualizado con su estado)."""
    inv = _invitado(servicio, licitacion_id, invitado_id)
    texto = _texto(motivo, MAX_MOTIVO) or "Sin motivo informado"
    nuevo = {**dict(inv), "declino": {"motivo": texto, "registrado_en": _iso(_ahora())}}
    _almacen(servicio).guardar_invitado(licitacion_id, invitado_id, nuevo)
    indice = _indice_cotizaciones(servicio, licitacion_id)
    return _vista(inv, indice), _vista(nuevo, indice)


def quitar(servicio: Any, licitacion_id: str, invitado_id: str) -> Json:
    inv = _invitado(servicio, licitacion_id, invitado_id)
    _almacen(servicio).borrar_invitado(licitacion_id, invitado_id)
    return dict(inv)


def para_recordatorio(servicio: Any, licitacion_id: str,
                      invitado_id: str) -> tuple[Json, Json]:
    """(invitado con estado, estado de la licitación). Lanza si no corresponde recordar."""
    inv = _invitado(servicio, licitacion_id, invitado_id)
    ciclo = estado(servicio, licitacion_id)
    if ciclo["estado"] in ("cerrada", "adjudicada"):
        raise LicitacionCerrada(f"La licitación «{_nombre(servicio, licitacion_id)}» está "
                                f"{ciclo['estado']}: no corresponde enviar recordatorios.")
    vista = _vista(inv, _indice_cotizaciones(servicio, licitacion_id))
    if vista["estado"] != "invitado":
        raise InvitadoYaRespondio(f"{vista['nombre']} ya {vista['estado']}: no hace falta "
                                  "recordarle.")
    return vista, ciclo


def registrar_recordatorio(servicio: Any, licitacion_id: str, invitado: Mapping[str, Any],
                           borrador: Mapping[str, Any]) -> str:
    """Guarda la fecha del último recordatorio (y el borrador). Devuelve la fecha ISO."""
    momento = _iso(_ahora())
    previo = {k: v for k, v in invitado.items() if k not in ("estado", "oferente_cotizacion")}
    nuevo = {**previo, "recordatorios": int(previo.get("recordatorios") or 0) + 1,
             "ultimo_recordatorio": momento,
             "ultimo_borrador": {"asunto": borrador["asunto"], "cuerpo": borrador["cuerpo"],
                                 "generado_por": borrador["generado_por"]}}
    _almacen(servicio).guardar_invitado(licitacion_id, invitado["id"], nuevo)
    return momento


def para_copia(servicio: Any, licitacion_id: str) -> list[Json]:
    """Los invitados a llevar a una copia: solo quiénes son (nombre, rut, contacto)."""
    return [{"nombre": i["nombre"], "rut": i.get("rut"), "contacto": i.get("contacto")}
            for i in _invitados_crudos(servicio, licitacion_id)]


def copiar_a(servicio: Any, licitacion_id: str, crudos: Sequence[Mapping[str, Any]]) -> int:
    """Guarda en la copia invitados nuevos, sin cotizó/declinó ni recordatorios. La copia no
    recibe ciclo: arranca abierta y sin `fecha_cierre`. Devuelve cuántos guardó."""
    momento = _ahora()
    usados: set[str] = set()
    for crudo in crudos:
        iid = _nuevo_id(crudo["nombre"], usados)
        _almacen(servicio).guardar_invitado(licitacion_id, iid,
                                            _nuevo_invitado(iid, crudo, momento))
        usados = usados | {iid}
    return len(usados)


def para_respaldo(servicio: Any, licitacion_id: str) -> Json:
    """`{ciclo, invitados}` tal como están guardados (en una demo, con su precarga)."""
    asegurar_semilla(servicio, licitacion_id)
    almacen = _almacen(servicio)
    ciclo = almacen.ciclo(licitacion_id)
    return {"ciclo": dict(ciclo) if ciclo is not None else None,
            "invitados": [dict(i) for i in almacen.invitados(licitacion_id)]}


def validar_respaldo(datos: Any) -> None:
    """Lanza `DatoInvalido` si la sección `ciclo_e_invitados` de un respaldo viene rota."""
    if not isinstance(datos, Mapping):
        raise DatoInvalido("«ciclo_e_invitados» debe ser un objeto {ciclo, invitados}.")
    ciclo, lista_ = datos.get("ciclo"), datos.get("invitados", [])
    if ciclo is not None:
        if not isinstance(ciclo, Mapping) or ciclo.get("estado", "abierta") not in (
                "abierta", "cerrada"):
            raise DatoInvalido("El ciclo debe traer «estado» abierta o cerrada.")
        leer_fecha(ciclo.get("fecha_cierre"))
    if not isinstance(lista_, list) or len(lista_) > MAX_INVITADOS:
        raise DatoInvalido(f"«invitados» debe ser una lista de hasta {MAX_INVITADOS}.")
    for inv in lista_:
        if not (isinstance(inv, Mapping) and isinstance(inv.get("id"), str) and inv["id"]
                and isinstance(inv.get("nombre"), str) and inv["nombre"].strip()):
            raise DatoInvalido("Cada invitado del respaldo necesita «id» y «nombre».")


def restaurar_respaldo(servicio: Any, licitacion_id: str, datos: Mapping[str, Any]) -> int:
    """Reemplaza ciclo e invitados por los del respaldo. Devuelve cuántos registros cargó."""
    almacen = _almacen(servicio)
    almacen.borrar(licitacion_id)
    ciclo = datos.get("ciclo")
    if ciclo is not None:
        almacen.guardar_ciclo(licitacion_id, dict(ciclo))
    lista_ = datos.get("invitados") or []
    for inv in lista_:
        almacen.guardar_invitado(licitacion_id, inv["id"], dict(inv))
    return len(lista_) + (1 if ciclo is not None else 0)


def reiniciar(servicio: Any, licitacion_id: str) -> None:
    """Borra invitados y ciclo; una demo vuelve a su precarga en la próxima lectura.
    Nunca lanza: el reinicio del resto ya ocurrió (se avisa en el log)."""
    try:
        _almacen(servicio).borrar(licitacion_id)
    except Exception:
        logger.warning("No se pudo reiniciar el ciclo de la licitación", exc_info=True)


def olvidar(servicio: Any, licitacion_id: str) -> None:
    """Al borrar una licitación creada. Nunca lanza (el borrado ya ocurrió)."""
    try:
        _almacen(servicio).borrar(licitacion_id)
    except Exception:
        logger.warning("No se pudo borrar el ciclo de la licitación borrada", exc_info=True)


def rut_de_invitado(servicio: Any, licitacion_id: str, oferente: str) -> str | None:
    """El RUT (formateado) del invitado cuyo nombre calza con el oferente, o None."""
    buscado = clave_oferente(oferente)
    for inv in _invitados_crudos(servicio, licitacion_id):
        rut = inv.get("rut")
        if rut and clave_oferente(inv["nombre"]) == buscado and _RUT.match(rut.replace(" ", "")):
            return formatear_rut(rut)
    return None


def para_ingesta(servicio: Any, licitacion_id: str) -> list[tuple[str, str | None]]:
    """(nombre, contacto) de los invitados, para reconocer al remitente de un correo."""
    return [(i["nombre"], i.get("contacto")) for i in _invitados_crudos(servicio, licitacion_id)]


def resumen_agente(servicio: Any, licitacion_id: str) -> Json:
    """Lo que el agente necesita para decir «falta X, cierra en N días»."""
    pend = faltan(servicio, licitacion_id)
    ciclo = estado(servicio, licitacion_id)
    return {**ciclo, "faltan": [{"nombre": p["nombre"], "contacto": p.get("contacto"),
                                 "ultimo_recordatorio": p.get("ultimo_recordatorio")}
                                for p in pend]}
