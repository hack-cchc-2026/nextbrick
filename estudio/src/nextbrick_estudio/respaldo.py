"""Respaldo y restauración de una licitación completa (JSON versionado).

`exportar` arma `{formato: "nextbrick-respaldo", version: 1, licitacion, secciones}`:
`licitacion` dice si es demo (solo se referencia: vive en `estudio/demo/`) o creada (trae su
definición ya normalizada) y `secciones` trae un registro por módulo con el estado que dejó
la persona. Sumar un módulo nuevo es sumar una `Seccion` a `SECCIONES` (exportar, validar y
restaurar); el orden de la tupla es el orden en que se restaura.

`restaurar` valida todo antes de escribir y deja la licitación como estaba:
  - creada: con id nuevo (por defecto) o con el mismo id (`reemplazar`: borra la que hubiera);
  - demo: solo con `sobre_demo` (reinicia la demo y carga el respaldo encima). Nunca pisa una
    demo sin ese permiso explícito.
Los ids de hallazgo llevan el id de la licitación como prefijo, así que al restaurar con id
nuevo se reescriben (`_reubicar`). Si algo falla a mitad, se deshace (borrar o reiniciar).
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import ValidationError

from nextbrick_estudio import auditoria, invitados
from nextbrick_estudio import licitaciones_creadas as creadas
from nextbrick_estudio.cierre_almacen import PREFIJO_ORIGEN, Cierre
from nextbrick_estudio.modelos import Cotizacion, TipoAlerta
from nextbrick_estudio.pipeline import clave_oferente, slug
from nextbrick_estudio.repositorio import Adjudicacion, ahora_iso
from nextbrick_estudio.servicio import NoEncontrado, Servicio

logger = logging.getLogger("nextbrick.estudio.respaldo")

FORMATO = "nextbrick-respaldo"
VERSION = 1
MAX_BYTES = 5 * 1024 * 1024
ESTADOS = ("pendiente", "confirmada", "descartada")
PREFIJOS_CON_ID = (PREFIJO_ORIGEN,)  # textos que llevan el id pegado (p. ej. "cierre:{id}")

Json = dict[str, Any]
Modo = Literal["nueva", "reemplazar", "sobre_demo"]


class RespaldoInvalido(ValueError):
    """No es un respaldo de NextBrick o viene roto (400)."""


class VersionDesconocida(ValueError):
    """Formato correcto pero versión que esta instancia no sabe leer (422)."""


class DatosInvalidos(ValueError):
    """Una sección trae datos que no se pueden cargar (422)."""


class ConflictoRestauracion(RuntimeError):
    """Pisaría una demo sin permiso, o el destino no existe / no se puede usar (409)."""


@dataclass(frozen=True)
class Seccion:
    nombre: str
    exportar: Callable[[Servicio, str], Any]
    validar: Callable[[Servicio, Any], None]
    restaurar: Callable[[Servicio, str, Any, str], int]  # (servicio, id, datos, autor) -> n


# --- utilidades ------------------------------------------------------------------------------

def _lista(datos: Any, seccion: str) -> list:
    if not isinstance(datos, list):
        raise DatosInvalidos(f"La sección «{seccion}» debe ser una lista.")
    if not all(isinstance(d, dict) for d in datos):
        raise DatosInvalidos(f"La sección «{seccion}» debe traer objetos.")
    return datos


def _mapa(datos: Any, seccion: str) -> dict:
    if not isinstance(datos, dict):
        raise DatosInvalidos(f"La sección «{seccion}» debe ser un objeto.")
    return datos


def _reubicar(valor: Any, viejo: str, nuevo: str) -> Any:
    """Copia con el id de la licitación (y el prefijo de sus hallazgos) cambiado."""
    if viejo == nuevo:
        return valor
    prefijo_viejo, prefijo_nuevo = f"{slug(viejo)}-", f"{slug(nuevo)}-"

    def texto(s: str) -> str:
        if s == viejo:
            return nuevo
        for p in PREFIJOS_CON_ID:
            if s == f"{p}{viejo}":
                return f"{p}{nuevo}"
        return prefijo_nuevo + s[len(prefijo_viejo):] if s.startswith(prefijo_viejo) else s

    def rec(v: Any) -> Any:
        if isinstance(v, str):
            return texto(v)
        if isinstance(v, Mapping):
            return {texto(k) if isinstance(k, str) else k: rec(x) for k, x in v.items()}
        if isinstance(v, (list, tuple)):
            return [rec(x) for x in v]
        return v

    return rec(valor)


# --- secciones -------------------------------------------------------------------------------

def _exp_subidas(s: Servicio, lic: str) -> list[Json]:
    return [dict(c) for c in s.repo.cotizaciones_subidas(lic)]


def _val_subidas(_: Servicio, datos: Any) -> None:
    for c in _lista(datos, "cotizaciones_subidas"):
        try:
            Cotizacion.model_validate(c)
        except ValidationError as e:
            raise DatosInvalidos(f"Cotización subida inválida: {e.errors()[0]['msg']}") from e


def _res_subidas(s: Servicio, lic: str, datos: list[Json], _: str) -> int:
    for c in datos:
        oferente = Cotizacion.model_validate(c).oferente
        s.repo.guardar_cotizacion_subida(lic, clave_oferente(oferente), c)
    return len(datos)


def _claves_con_versiones(s: Servicio, lic: str) -> list[str]:
    """Oferentes que pueden tener versiones: los de la carpeta, los subidos y los de rondas."""
    claves = {clave_oferente(c.oferente) for c in s.resultado_base(lic).cotizaciones}
    claves |= {clave_oferente(d["recepcion"]["oferente"])
               for d in s.repo.cotizaciones_subidas(lic)}
    claves |= {clave_oferente(o) for r in s.repo.rondas(lic) for o in r.get("oferentes") or ()}
    return sorted(claves)


def _exp_versiones(s: Servicio, lic: str) -> Json:
    """Versiones guardadas de cada cotización (#87), la vigente elegida y las rondas."""
    claves = _claves_con_versiones(s, lic)
    return {
        "versiones": [{**dict(v), "clave_oferente": clave}
                      for clave in claves for v in s.repo.versiones_cotizacion(lic, clave)],
        "vigentes": {clave: n for clave in claves
                     if (n := s.repo.version_vigente(lic, clave)) is not None},
        "rondas": [dict(r) for r in s.repo.rondas(lic)],
    }


def _entero(valor: Any) -> bool:
    return isinstance(valor, int) and not isinstance(valor, bool) and valor > 0


def _val_versiones(_: Servicio, datos: Any) -> None:
    datos = _mapa(datos, "versiones_y_rondas")
    for v in _lista(datos.get("versiones", []), "versiones_y_rondas.versiones"):
        if not isinstance(v.get("clave_oferente"), str) or not _entero(v.get("numero")):
            raise DatosInvalidos("Cada versión necesita «clave_oferente» y «numero».")
        if not isinstance(v.get("cotizacion"), dict):
            raise DatosInvalidos("Cada versión necesita su «cotizacion».")
    for clave, n in _mapa(datos.get("vigentes", {}), "versiones_y_rondas.vigentes").items():
        if not _entero(n):
            raise DatosInvalidos(f"Versión vigente inválida para {clave}: {n!r}")
    for r in _lista(datos.get("rondas", []), "versiones_y_rondas.rondas"):
        if not _entero(r.get("numero")) or not isinstance(r.get("estado"), str):
            raise DatosInvalidos("Cada ronda necesita «numero» y «estado».")


def _res_versiones(s: Servicio, lic: str, datos: Json, _: str) -> int:
    """Un respaldo sin esta sección (anterior a #87) deja la licitación sin versiones ni rondas
    guardadas: la vigente sigue siendo la de `cotizaciones_subidas`."""
    versiones = datos.get("versiones", [])
    for v in versiones:
        version = {k: x for k, x in v.items() if k not in ("clave_oferente", "numero")}
        s.repo.guardar_version_cotizacion(lic, v["clave_oferente"], v["numero"], version)
    for clave, n in datos.get("vigentes", {}).items():
        s.repo.marcar_version_vigente(lic, clave, n)
    rondas = datos.get("rondas", [])
    for r in rondas:
        s.repo.guardar_ronda(lic, r["numero"], r)
    return len(versiones) + len(rondas)


def _exp_sinonimos(s: Servicio, lic: str) -> list[Json]:
    """Los sinónimos que se aprendieron al confirmar las partidas dudosas de esta licitación."""
    return [{"texto": h["texto_original"], "codigo": h["sinonimo_aprendido"]["codigo"]}
            for h in s.hallazgos(lic)
            if h["tipo"] == TipoAlerta.CODIGO_DUDOSO.value and h.get("sinonimo_aprendido")]


def _val_sinonimos(s: Servicio, datos: Any) -> None:
    for d in _lista(datos, "sinonimos"):
        if not isinstance(d.get("texto"), str) or not d["texto"].strip():
            raise DatosInvalidos("Cada sinónimo necesita «texto».")
        if d.get("codigo") not in s.recursos.catalogo:
            raise DatosInvalidos(f"El sinónimo usa un código que no está en el catálogo: "
                                 f"{d.get('codigo')}")


def _res_sinonimos(s: Servicio, _: str, datos: list[Json], autor: str) -> int:
    for d in datos:
        s.repo.guardar_sinonimo(d["texto"], d["codigo"], autor)
    return len(datos)


def _exp_decisiones(s: Servicio, lic: str) -> Json:
    return dict(s.repo.decisiones(lic))


def _val_decisiones(_: Servicio, datos: Any) -> None:
    for hid, estado in _mapa(datos, "decisiones").items():
        if estado not in ESTADOS:
            raise DatosInvalidos(f"Estado desconocido para {hid}: {estado}")


def _res_decisiones(s: Servicio, lic: str, datos: Json, _: str) -> int:
    for hid, estado in datos.items():
        s.repo.guardar_decision(lic, hid, estado)
    return len(datos)


def _exp_borradores(s: Servicio, lic: str) -> Json:
    """Borradores de consulta que ya escribió el modelo (no vuelven a pagarse)."""
    guardados = ((h["id"], s.repo.consulta_guardada(lic, h["id"])) for h in s.hallazgos(lic))
    return {hid: dict(c) for hid, c in guardados if c is not None}


def _res_borradores(s: Servicio, lic: str, datos: Json, _: str) -> int:
    for hid, consulta in datos.items():
        s.repo.guardar_consulta(lic, hid, consulta)
    return len(datos)


def _exp_consultas(s: Servicio, lic: str) -> list[Json]:
    return [dict(r) for r in s.repo.consultas_oferente(lic)]


def _val_consultas(_: Servicio, datos: Any) -> None:
    for r in _lista(datos, "consultas_oferente"):
        if not isinstance(r.get("hallazgo_id"), str) or "estado" not in r:
            raise DatosInvalidos("Cada consulta al oferente necesita «hallazgo_id» y «estado».")


def _res_consultas(s: Servicio, lic: str, datos: list[Json], _: str) -> int:
    for r in datos:
        s.repo.guardar_consulta_oferente(lic, r["hallazgo_id"], {**r, "licitacion_id": lic})
    return len(datos)


def _exp_adjudicacion(s: Servicio, lic: str) -> Json | None:
    adj = s.repo.adjudicacion(lic)
    return ({"oferente": adj.oferente, "registrada_en": adj.registrada_en,
             "criterio": adj.criterio} if adj else None)


def _val_adjudicacion(_: Servicio, datos: Any) -> None:
    if datos is not None and not (isinstance(datos, dict) and isinstance(datos.get("oferente"), str)
                                  and isinstance(datos.get("registrada_en"), str)):
        raise DatosInvalidos("La adjudicación necesita «oferente» y «registrada_en».")
    if datos is not None and not isinstance(datos.get("criterio"), (str, type(None))):
        raise DatosInvalidos("El «criterio» de la adjudicación debe ser texto.")


def _res_adjudicacion(s: Servicio, lic: str, datos: Json | None, _: str) -> int:
    if datos is None:
        return 0
    s.repo.guardar_adjudicacion(Adjudicacion(licitacion=lic, oferente=datos["oferente"],
                                             registrada_en=datos["registrada_en"],
                                             criterio=datos.get("criterio")))  # viejo: None
    return 1


def _exp_corrida(s: Servicio, lic: str) -> Json | None:
    corrida = s.repo.ultima_corrida(lic)
    return dict(corrida) if corrida is not None else None


def _val_corrida(_: Servicio, datos: Any) -> None:
    if datos is not None and not isinstance(datos, dict):
        raise DatosInvalidos("La corrida del agente debe ser un objeto.")


def _res_corrida(s: Servicio, lic: str, datos: Json | None, _: str) -> int:
    """Queda como la última corrida. Si ya es la vigente no se duplica; si no, entra con un id
    nuevo (el id de corrida es único en toda la base) y recuerda de cuál viene."""
    if datos is None:
        return 0
    vigente = s.repo.ultima_corrida(lic)
    if vigente is not None and vigente.get("corrida_id") == datos.get("corrida_id"):
        return 0
    nuevo_id = uuid.uuid4().hex[:12]
    s.repo.guardar_corrida(lic, nuevo_id, {**datos, "corrida_id": nuevo_id, "licitacion_id": lic,
                                           "restaurada_de": datos.get("corrida_id")})
    return 1


def _exp_presupuesto(s: Servicio, lic: str) -> Json | None:
    """El presupuesto que cargó la persona (la base ficticia o del itemizado no se respalda:
    sale de la demo o de la definición)."""
    cargado = s.repo.presupuesto_cargado(lic)
    return dict(cargado) if cargado is not None and cargado.get("partidas") else None


def _val_presupuesto(_: Servicio, datos: Any) -> None:
    if datos is not None and not (isinstance(datos, dict)
                                  and isinstance(datos.get("partidas", {}), dict)):
        raise DatosInvalidos("El presupuesto cargado debe traer «partidas» {codigo: pu_clp}.")


def _res_presupuesto(s: Servicio, lic: str, datos: Json | None, _: str) -> int:
    if datos is None:
        return 0
    s.repo.guardar_presupuesto_cargado(lic, datos)
    return 1


_MONEDAS = (None, "CLP", "UF")
_IVAS = (None, "incluido", "neto", "exento", "desconocido")


def _exp_normalizaciones(s: Servicio, lic: str) -> Json:
    """Moneda/IVA que la persona corrigió, por clave de oferente (ver `normalizacion`)."""
    return {k: dict(v) for k, v in s.repo.normalizaciones(lic).items()}


def _val_normalizaciones(_: Servicio, datos: Any) -> None:
    for clave, n in _mapa(datos, "normalizaciones").items():
        if not (isinstance(n, dict) and n.get("moneda") in _MONEDAS and n.get("iva") in _IVAS):
            raise DatosInvalidos(f"Corrección de moneda/IVA inválida para «{clave}».")


def _res_normalizaciones(s: Servicio, lic: str, datos: Json, _: str) -> int:
    for clave, n in (datos or {}).items():
        s.repo.guardar_normalizacion(lic, clave, {"moneda": n.get("moneda"),
                                                  "iva": n.get("iva")})
    return len(datos or {})


def _exp_cierre(s: Servicio, lic: str) -> Json | None:
    c = s.cierres.cierre(lic)
    return c.model_dump(mode="json") if c is not None else None


def _val_cierre(_: Servicio, datos: Any) -> None:
    if datos is None:
        return
    try:
        Cierre.model_validate(datos)
    except ValidationError as e:
        raise DatosInvalidos(f"Cierre de contrato inválido: {e.errors()[0]['msg']}") from e


def _res_cierre(s: Servicio, lic: str, datos: Json | None, _: str) -> int:
    """El cierre (paso 11) y, con él, lo que aporta a la ficha y al histórico."""
    if datos is None:
        s.cierres.borrar(lic)
        return 0
    s.cierres.guardar(Cierre.model_validate({**datos, "licitacion_id": lic}))
    return 1


def _exp_auditoria(s: Servicio, lic: str) -> list[Json]:
    return auditoria.eventos(s.repo, lic)


def _val_auditoria(_: Servicio, datos: Any) -> None:
    for e in _lista(datos, "auditoria"):
        if not isinstance(e.get("accion"), str) or not e["accion"]:
            raise DatosInvalidos("Cada evento de auditoría necesita «accion».")


def _huella_evento(e: Mapping[str, Any]) -> tuple:
    return (str(e.get("fecha")), e.get("accion"), e.get("objetivo"), e.get("autor"))


def _res_auditoria(s: Servicio, lic: str, datos: list[Json], _: str) -> int:
    """Suma los eventos que la licitación destino aún no tiene (la auditoría nunca se borra)."""
    vistos = {_huella_evento(e) for e in s.repo.eventos(lic)}
    nuevos = [e for e in datos if _huella_evento(e) not in vistos]
    for e in nuevos:
        s.repo.registrar_evento({**e, "licitacion_id": lic,
                                 "autor": auditoria.limpiar_autor(e.get("autor"))})
    return len(nuevos)


def _exp_ciclo(s: Servicio, lic: str) -> Json:
    return invitados.para_respaldo(s, lic)


def _val_ciclo(_: Servicio, datos: Any) -> None:
    try:
        invitados.validar_respaldo(datos)
    except invitados.DatoInvalido as e:
        raise DatosInvalidos(str(e)) from e


def _res_ciclo(s: Servicio, lic: str, datos: Json, _: str) -> int:
    """Fecha de cierre, estado manual e invitados (con su declinó y recordatorios). Un respaldo
    sin esta sección deja la licitación sin ciclo (una demo vuelve a su precarga)."""
    return invitados.restaurar_respaldo(s, lic, datos)


def _sin_validar(_: Servicio, datos: Any) -> None:
    _mapa(datos, "consultas_guardadas")


# Orden de restauración: lo que cambia los hallazgos (subidas, sinónimos) va antes de lo que
# se apoya en ellos; la auditoría al final.
SECCIONES: tuple[Seccion, ...] = (
    Seccion("cotizaciones_subidas", _exp_subidas, _val_subidas, _res_subidas),
    Seccion("normalizaciones", _exp_normalizaciones, _val_normalizaciones,
            _res_normalizaciones),
    Seccion("versiones_y_rondas", _exp_versiones, _val_versiones, _res_versiones),
    Seccion("sinonimos", _exp_sinonimos, _val_sinonimos, _res_sinonimos),
    Seccion("decisiones", _exp_decisiones, _val_decisiones, _res_decisiones),
    Seccion("consultas_guardadas", _exp_borradores, _sin_validar, _res_borradores),
    Seccion("consultas_oferente", _exp_consultas, _val_consultas, _res_consultas),
    Seccion("presupuesto", _exp_presupuesto, _val_presupuesto, _res_presupuesto),
    Seccion("adjudicacion", _exp_adjudicacion, _val_adjudicacion, _res_adjudicacion),
    Seccion("cierre", _exp_cierre, _val_cierre, _res_cierre),
    Seccion("ciclo_e_invitados", _exp_ciclo, _val_ciclo, _res_ciclo),
    Seccion("corrida_agente", _exp_corrida, _val_corrida, _res_corrida),
    Seccion("auditoria", _exp_auditoria, _val_auditoria, _res_auditoria),
)


# --- exportar --------------------------------------------------------------------------------

def _es_demo(s: Servicio, lic: str) -> bool:
    if s.repo.licitacion_creada(lic) is not None:
        return False
    try:
        s.resultado_base(lic)
    except NoEncontrado:
        return False
    return True


def exportar(s: Servicio, lic: str) -> Json:
    """El respaldo de la licitación (404 vía `NoEncontrado` si no existe)."""
    base = s.resultado_base(lic)
    definicion = s.repo.licitacion_creada(lic)
    return {
        "formato": FORMATO, "version": VERSION, "generado_en": ahora_iso(),
        "licitacion": {"id": lic, "nombre": base.licitacion.nombre,
                       "demo": definicion is None,
                       "definicion": dict(definicion) if definicion is not None else None},
        "secciones": {sec.nombre: sec.exportar(s, lic) for sec in SECCIONES},
    }


# --- restaurar -------------------------------------------------------------------------------

def _leer_cabecera(respaldo: Any) -> tuple[Json, Json]:
    if not isinstance(respaldo, dict) or respaldo.get("formato") != FORMATO:
        raise RespaldoInvalido(f"No es un respaldo de NextBrick (falta formato «{FORMATO}»).")
    if respaldo.get("version") != VERSION:
        raise VersionDesconocida(f"Versión de respaldo desconocida: {respaldo.get('version')!r}. "
                                 f"Esta instancia lee la versión {VERSION}.")
    lic, secciones = respaldo.get("licitacion"), respaldo.get("secciones")
    if not isinstance(lic, dict) or not isinstance(lic.get("id"), str) or not lic["id"]:
        raise RespaldoInvalido("El respaldo no dice de qué licitación es («licitacion.id»).")
    if not isinstance(secciones, dict):
        raise RespaldoInvalido("El respaldo no trae «secciones».")
    if not lic.get("demo") and not isinstance(lic.get("definicion"), dict):
        raise RespaldoInvalido("Un respaldo de licitación creada debe traer su «definicion».")
    return lic, secciones


def _validar_definicion(s: Servicio, definicion: Json) -> None:
    try:
        creadas.resultado_de(definicion, s.recursos_demo, s.uf)
    except (KeyError, TypeError, ValueError, ValidationError) as e:
        raise DatosInvalidos(f"La definición de la licitación no se puede cargar ({e}).") from e


def _exigir_cupo(s: Servicio) -> None:
    """El mismo tope de licitaciones creadas vivas que al crear una."""
    if len(s.repo.licitaciones_creadas()) >= creadas.MAX_LICITACIONES:
        raise ConflictoRestauracion(f"Ya hay {creadas.MAX_LICITACIONES} licitaciones creadas: "
                                    "borra alguna antes de restaurar.")


def _destino(s: Servicio, lic: Json, reemplazar: bool, sobre_demo: bool) -> tuple[str, Modo]:
    origen = lic["id"]
    if lic.get("demo"):
        if not sobre_demo:
            raise ConflictoRestauracion(
                f"{origen} es una licitación demo: restaurarla la reinicia y carga el respaldo "
                "encima. Confírmalo con ?sobre_demo=1.")
        if not _es_demo(s, origen):
            raise ConflictoRestauracion(f"La demo {origen} no existe en esta instancia.")
        return origen, "sobre_demo"
    if reemplazar:
        if _es_demo(s, origen):
            raise ConflictoRestauracion(f"{origen} es una demo en esta instancia: no se pisa.")
        if s.repo.licitacion_creada(origen) is None:  # no pisa nada: suma una, como crear
            _exigir_cupo(s)
        return origen, "reemplazar"
    _exigir_cupo(s)
    nombre = lic["definicion"]["licitacion"].get("nombre") or origen
    nuevo = creadas.nuevo_id(nombre, lambda i: s.repo.licitacion_creada(i) is not None
                             or _es_demo(s, i))
    return nuevo, "nueva"


def _preparar(s: Servicio, lic: Json, secciones: Json, destino: str) -> tuple[Json, list[str]]:
    conocidas = {sec.nombre for sec in SECCIONES}
    datos = {k: _reubicar(v, lic["id"], destino) for k, v in secciones.items() if k in conocidas}
    for sec in SECCIONES:
        if sec.nombre in datos:
            sec.validar(s, datos[sec.nombre])
    return datos, sorted(k for k in secciones if k not in conocidas)


def _preparar_destino(s: Servicio, lic: Json, destino: str, modo: Modo) -> None:
    invitados.reiniciar(s, destino)  # un respaldo viejo (sin ciclo_e_invitados) parte limpio
    if modo == "sobre_demo":
        s.reiniciar(destino)
        return
    if modo == "reemplazar":
        if s.repo.licitacion_creada(destino) is not None:
            s.borrar_licitacion(destino)
        s.cierres.borrar(destino)  # por si quedó un cierre sin su licitación
    definicion = _reubicar(lic["definicion"], lic["id"], destino)
    s.repo.guardar_licitacion_creada(destino, definicion)


def _deshacer(s: Servicio, destino: str, modo: Modo) -> None:
    try:
        if modo == "sobre_demo":
            s.reiniciar(destino)
        else:
            s.borrar_licitacion(destino)
            s.cierres.borrar(destino)
        invitados.reiniciar(s, destino)
    except Exception:
        logger.error("No se pudo deshacer la restauración de %s", destino, exc_info=True)


def restaurar(s: Servicio, respaldo: Any, autor: str, *, reemplazar: bool = False,
              sobre_demo: bool = False) -> Json:
    """Valida todo, prepara el destino y carga cada sección. Deja un evento en la auditoría."""
    lic, secciones = _leer_cabecera(respaldo)
    if not lic.get("demo"):
        _validar_definicion(s, lic["definicion"])
    destino, modo = _destino(s, lic, reemplazar, sobre_demo)
    datos, ignoradas = _preparar(s, lic, secciones, destino)
    try:
        _preparar_destino(s, lic, destino, modo)
        cargadas = {sec.nombre: sec.restaurar(s, destino, datos[sec.nombre], autor)
                    for sec in SECCIONES if sec.nombre in datos}
    except Exception:
        logger.error("Falló la restauración de %s: se deshace", destino, exc_info=True)
        _deshacer(s, destino, modo)
        raise
    auditoria.registrar(s.repo, licitacion_id=destino, accion="restaurar_respaldo",
                        objetivo=destino, antes={"origen": lic["id"], "modo": modo},
                        despues={"secciones": cargadas}, autor=autor)
    return {"ok": True, "id": destino, "origen": lic["id"], "modo": modo,
            "secciones": cargadas, "secciones_ignoradas": ignoradas}
