"""Licitaciones creadas desde la web: el producto no depende de las licitaciones demo.

`POST /licitaciones` recibe los datos de la licitación y el itemizado del estudio (xlsx o csv:
código o descripción, unidad y cantidad). El itemizado se lee y se normaliza con el mismo motor
que la demo (`lectura` + `normaliza`, sin modelo: un itemizado largo no gasta llamadas); las
partidas que no llegan a un código confiable quedan marcadas como dudosas y no se comparan,
salvo en un itemizado sin catálogo: ahí reciben un código local de la licitación y las ofertas
se emparejan con ellas (`emparejar_local`).

Lo que se guarda (repositorio, tabla `estudio_licitaciones_creadas`) es la licitación ya
normalizada, nunca el binario. El `Resultado` se arma a pedido con `pipeline.armar`, sin
cotizaciones: después se suben con `POST /licitaciones/{id}/cotizaciones`.

Sin histórico de la empresa para la región, los hallazgos de precio no se calculan (no hay
contra qué comparar) y la respuesta lo dice; los hallazgos traen el precio público MINVU/SERVIU
como respaldo cuando existe (`referencia_publica`).
"""

from __future__ import annotations

import logging
import re
import secrets
import tempfile
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel

from nextbrick_estudio import origen as origenes
from nextbrick_estudio import precios_publicos
from nextbrick_estudio.emparejar_local import es_local
from nextbrick_estudio.historico_lectura import a_region
from nextbrick_estudio.historicos import precios_referencia_clp, registros_de
from nextbrick_estudio.itemizado_lectura import avisos_itemizado, leer_itemizado
from nextbrick_estudio.limite import LimitePorIP, ip_de
from nextbrick_estudio.modelos import (
    Alerta, Fuente, Licitacion, Linea, LineaCruda, Resultado, TipoAlerta, ValorUF,
)
from nextbrick_estudio.normaliza import normalizar
from nextbrick_estudio.pipeline import Recursos, armar, fuente_dudosa, ordenar_y_numerar, slug
from nextbrick_estudio.seguridad_archivos import ContenidoExcesivo
from nextbrick_estudio.subida import ArchivoMuyGrande, SubidaInvalida, validar_contenido

logger = logging.getLogger("nextbrick.estudio.licitaciones_creadas")

Json = dict[str, Any]

EXTENSIONES = (".xlsx", ".xls", ".csv")
MAX_BYTES = 4 * 1024 * 1024
LARGO_NOMBRE = (3, 120)
MAX_LARGO_TEXTO = 120
REGIONES = tuple(f"{n:02d}" for n in range(1, 17))
CRITERIOS = ("precio", "equilibrado", "cumplimiento", "integral")
CRITERIO_POR_DEFECTO = "equilibrado"
MAX_PARTIDAS = 2500  # partidas del itemizado (las cotizaciones tienen sus propios topes)
MAX_LICITACIONES = 100  # tope de licitaciones creadas vivas: barrera barata contra abusos
MAX_CREACIONES_POR_MINUTO = 5
LARGO_SLUG = 48
NOTA_SIN_HISTORICO = ("Sin histórico de la empresa en la región {region} para {n} de {total} "
                      "partidas: esas no tienen hallazgo de precio (no hay contra qué comparar). "
                      "Los hallazgos muestran el precio público MINVU/SERVIU como respaldo "
                      "cuando existe.")
# Las líneas dudosas del itemizado son hallazgos `codigo_dudoso` con este "oferente": no son de
# ningún oferente, son del estudio. Confirmarlas (con código sugerido) las suma a la comparación.
OFERENTE_ITEMIZADO = "Itemizado del estudio"
TEXTO_ITEMIZADO = ("Línea del itemizado del estudio (fila {fila}): queda fuera de la comparación "
                   "hasta que una persona confirme su código. {detalle}.")


class LicitacionNoBorrable(PermissionError):
    """Las licitaciones demo no se borran (403)."""


class ItemizadoIlegible(ValueError):
    """El archivo llegó bien pero no trae un itemizado con partidas (422)."""


class DemasiadasLicitaciones(RuntimeError):
    """Se llegó a `MAX_LICITACIONES` (409)."""


# --- validación de lo que manda el navegador ---------------------------------------------


def _limpio(texto: str | None) -> str:
    return " ".join((texto or "").split())


def validar_nombre(nombre: str | None) -> str:
    limpio = _limpio(nombre)
    minimo, maximo = LARGO_NOMBRE
    if not minimo <= len(limpio) <= maximo:
        raise SubidaInvalida(f"El nombre de la licitación debe tener entre {minimo} y {maximo} "
                             "caracteres (campo «nombre»).")
    return limpio


def validar_texto(campo: str, valor: str | None) -> str:
    limpio = _limpio(valor)
    if len(limpio) > MAX_LARGO_TEXTO:
        raise SubidaInvalida(f"El campo «{campo}» es muy largo (máximo {MAX_LARGO_TEXTO}).")
    return limpio


def validar_region(region: str | None) -> str:
    """Código de dos dígitos («13») desde el código, el número romano («XIII», «RM») o el nombre
    con o sin tildes («Región Metropolitana», «Biobío»)."""
    codigo = a_region(_limpio(region))
    if codigo not in REGIONES:
        raise SubidaInvalida("La región no se reconoce (campo «region»): usa el código 01 a 16, el "
                             "número romano (p. ej. «XIII» o «RM») o el nombre de la región.")
    return codigo


def validar_criterio(criterio: str | None) -> str:
    limpio = _limpio(criterio).lower() or CRITERIO_POR_DEFECTO
    if limpio not in CRITERIOS:
        raise SubidaInvalida(f"Criterio del mandante desconocido: {limpio}. "
                             f"Usa uno de {', '.join(CRITERIOS)}.")
    return limpio


def nombre_itemizado(nombre: str | None) -> str:
    base = Path((nombre or "").replace("\\", "/")).name.strip()
    extension = Path(base).suffix.lower()
    if extension not in EXTENSIONES:
        raise SubidaInvalida(f"Formato de itemizado no admitido ({extension or 'sin extensión'})."
                             " Sube un archivo xlsx, xls o csv.")
    tronco = re.sub(r"[^\w.\- ]+", "_", Path(base).stem).strip(" ._")[:80] or "itemizado"
    return f"{tronco}{extension}"


def validar_tamano(contenido: bytes) -> bytes:
    if not contenido:
        raise SubidaInvalida("El itemizado viene vacío.")
    if len(contenido) > MAX_BYTES:
        raise ArchivoMuyGrande(
            f"El itemizado pesa más de {MAX_BYTES // (1024 * 1024)} MB. Sube uno más liviano.")
    return contenido


# --- lectura y normalización del itemizado -------------------------------------------------


def normalizar_itemizado(nombre_archivo: str, contenido: bytes, region: str, uf: ValorUF,
                         recursos: Recursos, sinonimos: Mapping[str, str]) -> tuple[Linea, ...]:
    """Lee el itemizado y lo lleva a códigos NextBrick. Lanza `ItemizadoIlegible`."""
    with tempfile.TemporaryDirectory(prefix="nb-itemizado-") as tmp:
        archivo = Path(tmp) / nombre_archivo
        archivo.write_bytes(contenido)
        try:
            crudas = leer_itemizado(archivo)
        except ContenidoExcesivo as e:  # más filas u hojas de las que se leen
            raise ItemizadoIlegible(str(e)) from e
        except Exception as e:
            logger.warning("No se pudo leer el itemizado %s", nombre_archivo, exc_info=True)
            raise ItemizadoIlegible(
                f"No se pudo leer {nombre_archivo}: revisa que sea un Excel o un CSV (UTF-8, "
                "separado por ; o ,) válido.") from e
    if not crudas:
        raise ItemizadoIlegible(
            f"No se encontró un itemizado en {nombre_archivo}: se necesita una fila de "
            "encabezado con código o descripción, unidad y cantidad.")
    if len(crudas) > MAX_PARTIDAS:
        hojas = len({l.origen.hoja for l in crudas})
        en_hojas = f", sumando {hojas} hojas con el mismo encabezado" if hojas > 1 else ""
        raise ItemizadoIlegible(
            f"El itemizado trae {len(crudas)} partidas{en_hojas} (máximo {MAX_PARTIDAS} por "
            "licitación). Divide el estudio en varias licitaciones, por ejemplo una por hoja "
            "o sección.")
    cfg = recursos.config
    lineas = normalizar(crudas, {**recursos.diccionario, **sinonimos}, recursos.catalogo,
                        None, cfg.confianza_minima_codigo,
                        precios_referencia_clp(recursos.historicos, region, uf.valor_clp))
    if not any(l.codigo or l.dudosa for l in lineas):
        raise ItemizadoIlegible(f"{nombre_archivo} no trae partidas reconocibles.")
    return lineas


# --- guardar y rearmar -------------------------------------------------------------------


def nuevo_id(nombre: str, existe: Callable[[str], bool]) -> str:
    """Slug del nombre más un sufijo aleatorio corto: único y seguro para URL."""
    base = slug(nombre)[:LARGO_SLUG].strip("-") or "licitacion"
    while True:
        candidato = f"{base}-{secrets.token_hex(3)}"
        if not existe(candidato):
            return candidato


def datos_licitacion(id_: str, nombre: str, obra: str, region: str, especialidad: str,
                     criterio: str, itemizado: tuple[Linea, ...], archivo: str,
                     uf: ValorUF, comuna: str = "",
                     origen: origenes.Origen = origenes.POR_DEFECTO) -> Json:
    """Lo que se persiste (JSON): la licitación y su itemizado ya normalizado. `origen` dice
    por dónde se creó (`origen.ORIGENES`)."""
    lic = Licitacion(id=id_, nombre=nombre, obra=obra, region=region, comuna=comuna,
                     ficticio=False)
    return {
        origenes.CLAVE: origen,
        "licitacion": lic.model_dump(mode="json"), "especialidad": especialidad or None,
        "criterio_mandante": criterio, "archivo_itemizado": archivo,
        "creada_en": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "itemizado": [l.model_dump(mode="json") for l in itemizado],
        "uf": uf.model_dump(mode="json"),
    }


def lineas_de(datos: Mapping[str, Any]) -> tuple[Linea, ...]:
    return tuple(Linea.model_validate(l) for l in datos["itemizado"])


def _alerta_itemizado(l: Linea) -> Alerta:
    detalle = fuente_dudosa(l.metodo).texto
    return Alerta(paso="03", tipo=TipoAlerta.CODIGO_DUDOSO, codigo=l.codigo,
                  oferente=OFERENTE_ITEMIZADO, valor=l.cruda.cantidad, referencia=None,
                  delta_pct=None, unidad=l.unidad, origen=l.cruda.origen,
                  texto_original=l.cruda.descripcion, confianza=l.confianza,
                  fuentes=(Fuente(texto=TEXTO_ITEMIZADO.format(fila=l.cruda.origen.fila,
                                                               detalle=detalle)),))


def alertas_itemizado(datos: Mapping[str, Any]) -> tuple[Alerta, ...]:
    """Paso 03 del itemizado: cada línea dudosa es un hallazgo `codigo_dudoso` (con id por
    contenido, como los de las cotizaciones) para que una persona confirme su código."""
    dudosas = [_alerta_itemizado(l) for l in lineas_de(datos) if l.dudosa]
    return ordenar_y_numerar(dudosas, [OFERENTE_ITEMIZADO], datos["licitacion"]["id"])


def _clave_origen(l: Linea | Alerta) -> tuple[str, str | None, int | None]:
    o = l.cruda.origen if isinstance(l, Linea) else l.origen
    return o.archivo, o.hoja, o.fila


def _confirmada(l: Linea, id_: str | None, confirmadas: frozenset[str],
                codigos: Mapping[str, str]) -> Linea:
    """La línea dudosa cuyo hallazgo se confirmó, con el código elegido por la persona (o el
    sugerido), ya comparable. Sin código ni confirmación, la línea tal cual."""
    codigo = codigos.get(id_ or "") or l.codigo
    if not (l.dudosa and codigo and id_ in confirmadas):
        return l
    return l.model_copy(update={"dudosa": False, "codigo": codigo})


def itemizado_vigente(datos: Mapping[str, Any],
                      confirmadas: frozenset[str] = frozenset(),
                      codigos: Mapping[str, str] | None = None) -> tuple[Linea, ...]:
    """El itemizado guardado, con las líneas dudosas cuyo hallazgo se confirmó (con código
    sugerido o elegido por la persona: `codigos`, id de hallazgo -> código) ya como
    comparables. Nunca cambia lo guardado."""
    ids = {_clave_origen(a): a.id for a in alertas_itemizado(datos)}
    return tuple(_confirmada(l, ids.get(_clave_origen(l)), confirmadas, codigos or {})
                 for l in lineas_de(datos))


def resultado_de(datos: Mapping[str, Any], recursos: Recursos, uf: ValorUF | None,
                 confirmadas: frozenset[str] = frozenset(),
                 codigos: Mapping[str, str] | None = None) -> Resultado:
    """La licitación creada como la ve el motor: sin cotizaciones y con las partidas
    comparables del itemizado (las dudosas no se comparan, igual que en la demo, salvo que
    una persona haya confirmado su hallazgo: `confirmadas` son ids de hallazgos)."""
    lic = Licitacion.model_validate({**datos["licitacion"],
                                     "especialidad": datos.get("especialidad")})
    itemizado = tuple(l for l in itemizado_vigente(datos, confirmadas, codigos)
                      if l.comparable)
    return armar(lic, (), itemizado, recursos, uf or ValorUF.model_validate(datos["uf"]))


# --- respuestas --------------------------------------------------------------------------


def _dudosa(l: Linea, recursos: Recursos) -> Json:
    partida = recursos.catalogo.get(l.codigo) if l.codigo else None
    return {"fila": l.cruda.origen.fila, "texto": l.cruda.descripcion, "unidad": l.unidad,
            "cantidad": l.cruda.cantidad, "codigo_sugerido": l.codigo,
            "partida_sugerida": partida.nombre if partida else None,
            "confianza": l.confianza, "metodo": l.metodo.value}


def _partida(l: Linea, region: str, recursos: Recursos) -> Json:
    n = len(registros_de(recursos.historicos, l.codigo or "", region))
    return {"fila": l.cruda.origen.fila, "texto": l.cruda.descripcion, "codigo": l.codigo,
            "partida": recursos.catalogo[l.codigo].nombre if l.codigo in recursos.catalogo
            else (l.cruda.descripcion if es_local(l.codigo) else None), "unidad": l.unidad, "cantidad": l.cruda.cantidad,
            "confianza": l.confianza, "metodo": l.metodo.value,
            "con_historico": n >= recursos.config.min_registros_historia,
            "con_referencia_publica": precios_publicos.referencia(l.codigo) is not None}


def _precios(partidas: list[Json], region: str) -> Json:
    sin = sum(1 for p in partidas if not p["con_historico"])
    return {"con_historico": len(partidas) - sin, "sin_historico": sin,
            "con_referencia_publica": sum(1 for p in partidas if p["con_referencia_publica"]),
            "nota": NOTA_SIN_HISTORICO.format(region=region, n=sin, total=len(partidas))
            if sin else None}


def resumen(datos: Mapping[str, Any], recursos: Recursos, n_cotizaciones: int = 0,
            lineas: Sequence[Linea] | None = None) -> Json:
    """Fila del listado (`demo: false`). `lineas`: el itemizado vigente (con las dudosas que
    una persona confirmó ya comparables, ver `itemizado_vigente`); sin él, el guardado."""
    lic = datos["licitacion"]
    lineas = lineas_de(datos) if lineas is None else lineas
    return {"id": lic["id"], "nombre": lic["nombre"], "obra": lic["obra"],
            "region": lic["region"], "comuna": lic["comuna"], "ficticio": lic["ficticio"],
            "demo": False, "especialidad": datos.get("especialidad"),
            "criterio_mandante": datos["criterio_mandante"], "creada_en": datos["creada_en"],
            "partidas": sum(1 for l in lineas if l.comparable),
            "partidas_dudosas": sum(1 for l in lineas if l.dudosa),
            "n_cotizaciones": n_cotizaciones,
            "origen": origenes.de_licitacion_creada(datos)}


def detalle(datos: Mapping[str, Any], recursos: Recursos) -> Json:
    """Respuesta de `POST /licitaciones`: el resumen más el itemizado leído."""
    region = datos["licitacion"]["region"]
    lineas = lineas_de(datos)
    partidas = [_partida(l, region, recursos) for l in lineas if l.comparable]
    return {**resumen(datos, recursos),
            "archivo_itemizado": datos["archivo_itemizado"],
            "itemizado": partidas,
            "dudosas": [_dudosa(l, recursos) for l in lineas if l.dudosa],
            "precios": _precios(partidas, region),
            "avisos_itemizado": list(avisos_itemizado([l.cruda for l in lineas]))}


def resumen_demo(r: Resultado) -> Json:
    l = r.licitacion
    return {"id": l.id, "nombre": l.nombre, "obra": l.obra, "region": l.region,
            "comuna": l.comuna, "ficticio": l.ficticio, "demo": True, "especialidad": l.especialidad,
            "criterio_mandante": CRITERIO_POR_DEFECTO, "creada_en": None,
            "partidas": len(r.itemizado), "partidas_dudosas": 0,
            "n_cotizaciones": len(r.cotizaciones), "origen": "ejemplo"}


# --- rutas -------------------------------------------------------------------------------


def validar_origen(origen: str | None) -> str:
    """`web` (por omisión), `api` o `ejemplo`: `correo` lo pone solo la ingesta."""
    try:
        return origenes.validar(origen, origenes.DECLARABLES_LICITACION)
    except ValueError as e:
        raise SubidaInvalida(f"{e} (campo «origen»).") from e


def _leer_formulario(nombre: str | None, obra: str | None, region: str | None,
                     especialidad: str | None, criterio: str | None,
                     itemizado: UploadFile | None,
                     origen: str | None = None) -> tuple[dict[str, str], str, bytes]:
    campos = {"nombre": validar_nombre(nombre), "obra": validar_texto("obra", obra),
              "region": validar_region(region),
              "especialidad": validar_texto("especialidad", especialidad),
              "criterio": validar_criterio(criterio)}
    # Sin origen declarado, los casos del kit y obra-coigues (por su nombre) son `ejemplo`.
    campos["origen"] = (validar_origen(origen) if (origen or "").strip()
                        else origenes.de_licitacion_creada({"licitacion": campos}))
    if itemizado is None:
        raise SubidaInvalida("Falta el itemizado del estudio (campo «itemizado»).")
    archivo = nombre_itemizado(itemizado.filename)
    contenido = validar_tamano(itemizado.file.read(MAX_BYTES + 1))
    return campos, archivo, validar_contenido(archivo, contenido)


class CuerpoAutorBorrar(BaseModel):
    """Cuerpo opcional del DELETE (igual que `auditoria.CuerpoAutor`; también vale `X-Autor`)."""

    autor: str | None = None


def registrar(router: APIRouter, obtener: Callable[[], Any],
              limite: LimitePorIP | None = None) -> None:
    """Agrega `POST /licitaciones` y `DELETE /licitaciones/{id}` al router del estudio; ambas
    quedan en la auditoría (`autor` en el formulario o el cuerpo, o la cabecera `X-Autor`).
    `obtener` devuelve el `Servicio` (se tipa como Any para no importar `servicio` aquí)."""
    limite_creaciones = limite or LimitePorIP(maximo=MAX_CREACIONES_POR_MINUTO)

    @router.post("/licitaciones", status_code=201)
    def post_licitacion(request: Request, nombre: str | None = Form(None),
                        obra: str | None = Form(None), region: str | None = Form(None),
                        especialidad: str | None = Form(None),
                        criterio_mandante: str | None = Form(None),
                        itemizado: UploadFile | None = File(None),
                        autor: str | None = Form(None),
                        origen: str | None = Form(None)) -> Json:
        # import local: auditoria importa servicio, que importa este módulo
        from nextbrick_estudio import auditoria
        try:
            campos, archivo, contenido = _leer_formulario(
                nombre, obra, region, especialidad, criterio_mandante, itemizado, origen)
        except ArchivoMuyGrande as e:
            raise HTTPException(status_code=413, detail=str(e)) from e
        except SubidaInvalida as e:
            raise HTTPException(status_code=400, detail=str(e)) from e
        if not limite_creaciones.permitir(ip_de(request)):
            raise HTTPException(status_code=429, headers={"Retry-After": "60"}, detail=(
                f"Demasiadas licitaciones creadas desde tu conexión (máximo "
                f"{limite_creaciones.maximo} por minuto). Espera un minuto."))
        try:
            return auditoria.crear_licitacion(obtener(), campos, archivo, contenido,
                                              auditoria.autor_de(request, autor))
        except ItemizadoIlegible as e:
            raise HTTPException(status_code=422, detail=str(e)) from e
        except DemasiadasLicitaciones as e:
            raise HTTPException(status_code=409, detail=str(e)) from e
        except Exception as e:  # la base no respondió al guardar
            logger.error("No se pudo guardar la licitación creada", exc_info=True)
            raise HTTPException(status_code=503, detail=(
                "No se pudo guardar la licitación. Intenta de nuevo en un momento.")) from e

    @router.delete("/licitaciones/{licitacion_id}")
    def delete_licitacion(licitacion_id: str, request: Request,
                          cuerpo: CuerpoAutorBorrar | None = None) -> Json:
        from nextbrick_estudio import auditoria
        autor = auditoria.autor_de(request, cuerpo.autor if cuerpo else None)
        try:
            respuesta = auditoria.borrar_licitacion(obtener(), licitacion_id, autor)
        except LicitacionNoBorrable as e:
            raise HTTPException(status_code=403, detail=str(e)) from e
        except LookupError as e:
            raise HTTPException(status_code=404, detail=str(e).strip("'")) from e
        from nextbrick_estudio import invitados  # aquí: evita el import circular
        invitados.olvidar(obtener(), licitacion_id)
        return respuesta
