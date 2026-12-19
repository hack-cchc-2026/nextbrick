"""Pasos 01–05 de punta a punta para una licitación guardada en una carpeta.

Carpeta: `licitacion.json` (datos de la licitación y de cada cotización recibida),
el itemizado del estudio y la carpeta `cotizaciones/`. El paso 06 se calcula a pedido
(`ponderar.ranking`) porque depende del preset y de las decisiones de la persona.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from nextbrick_estudio import no_oferta
from nextbrick_estudio.comparar import Comparador, comparador_por_region
from nextbrick_estudio.complementos import cargar_complementos
from nextbrick_estudio.condiciones import leer_condiciones
from nextbrick_estudio.config import DATOS, Config, cargar_config, leer_json
from nextbrick_estudio.desambiguar import desambiguar, grupos_repetidos
from nextbrick_estudio.emparejar_local import con_evidencia, nombres_locales
from nextbrick_estudio.historicos import cargar_historicos, precios_referencia_clp, precios_uf
from nextbrick_estudio.indice import mediana_cantidad_otros
from nextbrick_estudio.lectura import leer_cotizacion, leer_itemizado, neto_ofertado
from nextbrick_estudio.lectura_pdf import leer_pdf
from nextbrick_estudio.modelos import (
    Alerta, Cotizacion, Fuente, Inmutable, Licitacion, Linea, Metodo, PrecioUF, Recepcion,
    RegistroPrecio,
    Resultado, TipoAlerta, ValorUF,
)
from nextbrick_estudio.normaliza import (
    Catalogo, PartidaCatalogo, PreciosReferencia, Proponedor, cargar_catalogo, cargar_diccionario,
    normalizar,
)
from nextbrick_estudio.normalizacion import (
    ProveedorUF, alertas_iva_moneda, normalizar_cotizacion, proveedor_uf,
)
from nextbrick_estudio.numeros import delta_pct, normalizar_texto, sin_tildes
from nextbrick_estudio.proveedores import cargar_proveedores, clave_proveedor, ficha

ORDEN_TIPOS = (TipoAlerta.IVA_O_MONEDA, TipoAlerta.CODIGO_DUDOSO,
               TipoAlerta.CANTIDAD_BAJA, TipoAlerta.CANTIDAD_ALTA,
               TipoAlerta.OMISION, TipoAlerta.GLOBAL, TipoAlerta.PRECIO, TipoAlerta.EXCLUSION,
               TipoAlerta.VALIDEZ_CORTA, TipoAlerta.ANTICIPO_ALTO, TipoAlerta.PLAZO_MAYOR)


class Recursos(Inmutable):
    """La memoria de la empresa: catálogo, sinónimos, precios pagados y fichas de proveedores."""

    config: Config
    catalogo: dict[str, PartidaCatalogo]
    diccionario: dict[str, str]
    historicos: tuple[RegistroPrecio, ...]
    proveedores: dict[str, dict[str, Any]]
    precios_complementos: tuple[PrecioUF, ...] = ()  # para la extensión CAD (ver complementos.py)


def cargar_recursos(datos: Path = DATOS) -> Recursos:
    return Recursos(
        config=cargar_config(datos / "config.json"),
        catalogo=cargar_catalogo(datos / "catalogo.json"),
        diccionario=cargar_diccionario(datos / "sinonimos.json"),
        historicos=cargar_historicos(datos / "precios_historicos.csv"),
        proveedores=cargar_proveedores(datos / "proveedores.json"),
        precios_complementos=cargar_complementos(datos / "precios_complementos.json"),
    )


def recibir(carpeta: Path, licitacion_id: str, dato: Mapping[str, Any]) -> Recepcion:
    """Paso 01: el evento de llegada; el hash evita reprocesar el mismo archivo."""
    archivo = carpeta / "cotizaciones" / dato["archivo"]
    return Recepcion(
        licitacion_id=licitacion_id, oferente=dato["oferente"], rut=dato["rut"],
        corto=dato.get("corto") or dato["oferente"], archivo=dato["archivo"],
        hash=hashlib.sha256(archivo.read_bytes()).hexdigest(), recibido_en=dato["recibido_en"],
    )


def leer_y_normalizar(carpeta: Path, recepcion: Recepcion, recursos: Recursos,
                      proponer: Proponedor | None = None,
                      precios_ref: PreciosReferencia | None = None,
                      uf_para: ProveedorUF | None = None) -> Cotizacion:
    """Pasos 02 y 03 para una cotización. Excel/CSV se leen solo con código (encabezado por
    heurística); `proponer` (el modelo) sugiere códigos para líneas dudosas y nunca los aplica.
    Antes de codificar, moneda e IVA se llevan a neto en CLP (`normalizacion`); `uf_para` da la
    UF del día de recepción (por omisión, mindicador.cl con respaldo)."""
    cfg = recursos.config
    archivo = carpeta / "cotizaciones" / recepcion.archivo
    if archivo.suffix.lower() == ".pdf":
        crudas, declarado, avisos = leer_pdf(archivo, tolerancia_pct=cfg.tolerancia_total_pct)
    else:
        crudas, declarado, avisos = leer_cotizacion(archivo, cfg.tolerancia_total_pct)
    crudas_orig = crudas
    crudas, declarado, avisos, moneda_iva = normalizar_cotizacion(
        archivo, crudas, declarado, avisos, recepcion.recibido_en,
        uf_para or proveedor_uf(cfg.uf), cfg.tolerancia_total_pct)
    crudas, marcadas = no_oferta.separar(crudas)
    avisos = (*avisos, no_oferta.aviso(marcadas)) if marcadas else avisos
    lineas = normalizar(crudas, recursos.diccionario, recursos.catalogo, proponer,
                        cfg.confianza_minima_codigo, precios_ref)
    no_ofertadas = normalizar(marcadas, recursos.diccionario, recursos.catalogo, None,
                              cfg.confianza_minima_codigo, precios_ref)
    condiciones = leer_condiciones(archivo, crudas, recursos.diccionario, recursos.catalogo)
    return Cotizacion(recepcion=recepcion, lineas=lineas, total_declarado=declarado,
                      neto_ofertado=round(neto_ofertado(crudas)), avisos_lectura=avisos,
                      condiciones=condiciones,
                      normalizacion=moneda_iva if crudas_orig else None,
                      no_ofertadas=no_ofertadas)


_SIN_SINONIMO = "Diccionario de sinónimos Brickies: sin coincidencia exacta"
FUENTES_DUDOSA = {
    Metodo.MODELO: f"{_SIN_SINONIMO}; candidato propuesto por el modelo",
    Metodo.MODELO_ACOTADO: f"{_SIN_SINONIMO}; el modelo propuso el material y la medida se "
                           "eligió por el precio de referencia",
    Metodo.SUGERENCIA_LOCAL: f"{_SIN_SINONIMO}; se propone la partida cuyo nombre más se parece "
                             "al de la línea",
    Metodo.SIN_CODIGO: f"{_SIN_SINONIMO}; sin candidato, lo resuelve una persona",
}


def fuente_dudosa(metodo: Metodo) -> Fuente:
    """Dice lo que realmente pasó con la línea dudosa: de dónde salió (o no) el candidato."""
    return Fuente(texto=FUENTES_DUDOSA.get(metodo, FUENTES_DUDOSA[Metodo.SIN_CODIGO]))


def alertas_dudosas(cotizaciones: Sequence[Cotizacion]) -> tuple[Alerta, ...]:
    """Paso 03: líneas sin código confiable; las resuelve una persona (paso 08)."""
    alertas = []
    for cot in cotizaciones:
        for l in (l for l in cot.lineas if l.dudosa):
            ref = mediana_cantidad_otros(cotizaciones, cot.oferente, l.codigo) if l.codigo else None
            alertas.append(Alerta(
                paso="03", tipo=TipoAlerta.CODIGO_DUDOSO, codigo=l.codigo, oferente=cot.oferente,
                valor=l.cruda.cantidad, referencia=ref,
                delta_pct=delta_pct(l.cruda.cantidad, ref) if ref and l.cruda.cantidad else None,
                unidad=l.unidad, origen=l.cruda.origen, texto_original=l.cruda.descripcion,
                confianza=l.confianza,
                fuentes=(fuente_dudosa(l.metodo),),
            ))
    return tuple(alertas)


def slug(texto: str) -> str:
    """Texto a minúsculas ASCII con guiones: seguro para URL."""
    return re.sub(r"[^a-z0-9]+", "-", sin_tildes(str(texto)).lower()).strip("-") or "x"


def _huella(a: Alerta) -> str:
    o = a.origen
    return hashlib.sha256(f"{o.archivo}|{o.hoja}|{o.fila}".encode()).hexdigest()[:8]


def id_alerta(a: Alerta, licitacion_id: str) -> str:
    """Id por contenido (no por posición): sobrevive a cambios de datos, sinónimos o umbrales.
    Las líneas dudosas pueden repetir oferente y código, así que llevan la huella de su fila."""
    base = "-".join((slug(licitacion_id), a.tipo.value, slug(a.oferente),
                     slug(a.codigo) if a.codigo else "sin-codigo"))
    return f"{base}-{_huella(a)}" if a.tipo == TipoAlerta.CODIGO_DUDOSO else base


def id_ficha(licitacion_id: str, oferente: str) -> str:
    return f"{slug(licitacion_id)}-ficha_proveedor-{slug(oferente)}"


def ordenar_y_numerar(alertas: Sequence[Alerta], oferentes: Sequence[str],
                      licitacion_id: str) -> tuple[Alerta, ...]:
    """Orden de presentación estable (paso, tipo, oferente, código) e id por contenido."""
    orden = sorted(alertas, key=lambda a: (a.paso, ORDEN_TIPOS.index(a.tipo),
                                           oferentes.index(a.oferente), a.codigo or "",
                                           a.origen.fila or 0))
    vistos: dict[str, int] = {}
    resultado: list[Alerta] = []
    for a in orden:
        base = id_alerta(a, licitacion_id)
        n = vistos.get(base, 0) + 1
        vistos = {**vistos, base: n}
        resultado.append(a.model_copy(update={"id": base if n == 1 else f"{base}-{n}"}))
    return tuple(resultado)


def _pilares(catalogo: Catalogo) -> dict[str, str | None]:
    return {c: p.pilar for c, p in catalogo.items()}


def _cotizo_residuos(cot: Cotizacion, itemizado: Sequence[Linea], catalogo: Catalogo) -> bool | None:
    residuos = {i.codigo for i in itemizado if i.codigo and i.codigo in catalogo
                and catalogo[i.codigo].pilar == "medio_ambiente"}
    return None if not residuos else bool(residuos & {l.codigo for l in cot.lineas})


def procesar(carpeta: Path, recursos: Recursos, uf: ValorUF,
             proponer: Proponedor | None = None,
             comparador: Comparador | None = None) -> Resultado:
    datos = leer_json(carpeta / "licitacion.json")
    lic = Licitacion.model_validate(datos["licitacion"])
    precios_ref = precios_referencia_clp(recursos.historicos, lic.region, uf.valor_clp)
    uf_para = proveedor_uf(recursos.config.uf, uf)
    cots = tuple(
        leer_y_normalizar(carpeta, recibir(carpeta, lic.id, d), recursos, proponer, precios_ref,
                          uf_para)
        for d in datos["cotizaciones"]
    )
    itemizado = tuple(l for l in normalizar(leer_itemizado(carpeta / datos["itemizado"]),
                                            recursos.diccionario, recursos.catalogo)
                      if l.comparable)
    return armar(lic, cots, itemizado, recursos, uf, comparador)


def armar(lic: Licitacion, cots: tuple[Cotizacion, ...], itemizado: tuple[Linea, ...],
          recursos: Recursos, uf: ValorUF, comparador: Comparador | None = None) -> Resultado:
    """Pasos 03–05 sobre cotizaciones ya leídas (las alertas dependen de todas juntas)."""
    comparar = comparador or comparador_por_region(lic.region, _pilares(recursos.catalogo))
    repetidas = grupos_repetidos(itemizado)
    cots = tuple(desambiguar(c, repetidas) for c in cots)
    en_clp = tuple(c for c in cots if not c.en_moneda_extranjera)  # USD: no se compara
    alertas = con_evidencia(
        (*alertas_iva_moneda(cots), *alertas_dudosas(cots),
         *comparar(en_clp, itemizado, recursos.historicos, uf, recursos.config)), cots)
    fichas = tuple(
        ficha(c.recepcion,
              recursos.proveedores.get(clave_proveedor(c.recepcion.rut, c.oferente)),
              _cotizo_residuos(c, itemizado, recursos.catalogo), recursos.config)
        for c in cots
    )
    return Resultado(
        licitacion=lic, cotizaciones=cots, itemizado=itemizado,
        alertas=ordenar_y_numerar(alertas, [c.oferente for c in cots], lic.id), fichas=fichas,
        precios_uf=precios_uf([(i.codigo, i.unidad or "") for i in itemizado], lic.region,  # «saco», «par»: sin unidad canónica
                              recursos.historicos, recursos.config.min_registros_historia),
        uf=uf, nombres_partidas={**{c: p.nombre for c, p in recursos.catalogo.items()},
                                 **nombres_locales(itemizado)},
    )


def clave_oferente(oferente: str) -> str:
    """Dos nombres que solo difieren en mayúsculas, tildes o espacios son el mismo oferente."""
    return normalizar_texto(oferente)


def con_subidas(base: Resultado, subidas: Sequence[Cotizacion], recursos: Recursos) -> Resultado:
    """La licitación con las cotizaciones subidas desde la web: una subida reemplaza a la
    cotización del mismo oferente (de la demo o de otra subida) y las alertas se recalculan."""
    if not subidas:
        return base
    nuevas = {clave_oferente(c.oferente): c for c in subidas}
    previas = tuple(c for c in base.cotizaciones if clave_oferente(c.oferente) not in nuevas)
    return armar(base.licitacion, (*previas, *nuevas.values()), base.itemizado, recursos,
                 base.uf)
