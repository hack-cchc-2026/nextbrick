"""Une el motor (pasos 01–06) con el repositorio y arma las respuestas de la API.

Las licitaciones demo se procesan una vez, al primer uso, desde `estudio/demo/`.
El agente nunca adjudica: `adjudicar` solo registra la decisión de la persona.
"""

from __future__ import annotations

import hashlib
import json
import logging
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from nextbrick_estudio import condiciones_hallazgos, consultas, criterio_integral, precios_publicos
from nextbrick_estudio import invitados, pasos_flujo, respuesta_oferente, respuestas
from nextbrick_estudio import presupuesto as presupuestos
from nextbrick_estudio import presupuesto_carga
from nextbrick_estudio import licitaciones_creadas as creadas
from nextbrick_estudio import versiones
from nextbrick_estudio import origen as origenes
from nextbrick_estudio.ajuste import ajustados
from nextbrick_estudio.catalogo_almacen import AlmacenCatalogo, AlmacenCatalogoMemoria
from nextbrick_estudio.catalogo_vigente import huella as huella_catalogo
from nextbrick_estudio.catalogo_vigente import recursos_con_catalogo
from nextbrick_estudio.emparejar_local import con_codigos_locales
from nextbrick_estudio.correccion_oferente import con_correcciones
from nextbrick_estudio.cierre_almacen import (
    AlmacenCierres, AlmacenCierresMemoria, Cierre, aportes, ficha_sin_cierre,
)
from nextbrick_estudio.historico_almacen import AlmacenHistorico, AlmacenHistoricoMemoria
from nextbrick_estudio.historico_vigente import recursos_con_cargado
from nextbrick_estudio.modelos import (
    Alerta, Cotizacion, EstadoIVA, FichaProveedor, Linea, Metodo, Moneda, Resultado, TipoAlerta,
    ValorUF,
)
from nextbrick_estudio.normalizacion import proveedor_uf, renormalizar
from nextbrick_estudio.normaliza import PartidaCatalogo
from nextbrick_estudio.numeros import normalizar_texto
from nextbrick_estudio.pipeline import (
    Recursos, armar, clave_oferente, con_subidas, id_ficha, slug,
)
from nextbrick_estudio.ponderar import pesos_indicadores, pesos_pilares, ranking
from nextbrick_estudio.repositorio import Adjudicacion, EstadoHallazgo, Repositorio
from nextbrick_estudio.uf import uf_respaldo

logger = logging.getLogger("nextbrick.estudio.servicio")

Decision = Literal["confirmar", "descartar"]
ESTADO_DE: dict[str, EstadoHallazgo] = {"confirmar": "confirmada", "descartar": "descartada"}
Procesador = Callable[[Path, Recursos], Resultado]
PRESET_POR_DEFECTO = "equilibrado"  # el del ranking (`GET .../ranking` sin `preset`)


class NoEncontrado(LookupError):
    pass


class CodigoInvalido(ValueError):
    """El código elegido para una línea dudosa no sirve (422)."""


def _sinonimo(h: respuestas.Json) -> respuestas.Json:
    """Paso 09: lo que entró al diccionario al confirmar una partida dudosa."""
    return {"texto": h["texto_original"], "texto_normalizado": normalizar_texto(h["texto_original"]),
            "codigo": h["codigo"], "partida_nombre": h.get("partida_nombre")}


def codigos_confirmados(alertas: Sequence[Alerta], decisiones: Mapping[str, str],
                        aprendidos: Mapping[str, str],
                        catalogo: Mapping[str, PartidaCatalogo]) -> dict[str, str]:
    """Id de hallazgo -> código de cada línea dudosa que una persona confirmó: el sinónimo
    aprendido para su texto (lo que eligió al confirmar) o, si no hay, el sugerido."""
    codigos: dict[str, str] = {}
    for a in alertas:
        if a.tipo != TipoAlerta.CODIGO_DUDOSO or decisiones.get(a.id) != "confirmada":
            continue
        aprendido = aprendidos.get(normalizar_texto(a.texto_original or ""))
        codigo = aprendido if aprendido in catalogo else a.codigo
        if codigo:
            codigos = {**codigos, a.id: codigo}
    return codigos


def _con_codigo_confirmado(alertas: Sequence[Alerta],
                           codigos: Mapping[str, str]) -> tuple[Alerta, ...]:
    """Las alertas dudosas confirmadas muestran el código con que quedó la línea (mismo id)."""
    return tuple(a.model_copy(update={"codigo": codigos[a.id]})
                 if a.id in codigos and a.codigo != codigos[a.id] else a for a in alertas)


def _sugerido(h: respuestas.Json, sugeridos: Mapping[str, str | None]) -> respuestas.Json:
    """En las partidas dudosas: `codigo_sugerido`, el que propuso Uni (aunque se confirme
    con otro, `codigo` dice con cuál quedó)."""
    if h["tipo"] != TipoAlerta.CODIGO_DUDOSO.value:
        return {}
    return {"codigo_sugerido": sugeridos.get(h["id"], h.get("codigo"))}


def _aprendido(h: respuestas.Json, aprendidos: Mapping[str, str]) -> respuestas.Json:
    """En las partidas dudosas: el sinónimo ya aprendido para su texto (o None)."""
    if h["tipo"] != TipoAlerta.CODIGO_DUDOSO.value:
        return {}
    clave = normalizar_texto(h.get("texto_original") or "")
    return {"sinonimo_aprendido": ({**_sinonimo(h), "codigo": aprendidos[clave]}
                                   if clave in aprendidos else None)}


class Servicio:
    def __init__(self, recursos: Recursos, repo: Repositorio,
                 resultados: Mapping[str, Resultado],
                 historico: AlmacenHistorico | None = None,
                 cierres: AlmacenCierres | None = None,
                 catalogo: AlmacenCatalogo | None = None,
                 uf: ValorUF | None = None) -> None:
        self._recursos = recursos
        self._uf_instancia = uf  # la UF del día; sin ella, la de las demo
        self._repo = repo
        self._resultados = dict(resultados)
        self._combinados: dict[str, tuple[str, Resultado]] = {}
        self._creadas: dict[str, tuple[str, Resultado]] = {}
        self._confirmados: dict[str, tuple[str, Resultado]] = {}
        self._historico = historico or AlmacenHistoricoMemoria()
        self._cierres = cierres or AlmacenCierresMemoria()
        self._vigentes: tuple[str, Recursos] | None = None
        self._catalogo = catalogo or AlmacenCatalogoMemoria()
        self._con_catalogo: tuple[str, Recursos] | None = None

    @property
    def recursos(self) -> Recursos:
        """La memoria vigente: la de demo más el histórico que cargó la empresa."""
        return self._recursos_vigentes()[1]

    @property
    def recursos_demo(self) -> Recursos:
        """La memoria sin el histórico cargado: la de demo más el catálogo administrado."""
        return self._recursos_base()[1]

    @property
    def catalogo(self) -> AlmacenCatalogo:
        return self._catalogo

    @property
    def recursos_base_catalogo(self) -> Mapping[str, PartidaCatalogo]:
        """El catálogo base (`datos/catalogo.json`), sin los cambios de la empresa."""
        return self._recursos.catalogo

    def _recursos_base(self) -> tuple[str, Recursos]:
        """(huella del catálogo administrado, recursos). Sin cambios al catálogo (o si el
        almacén falla), los recursos de demo tal cual: la demo no cambia."""
        try:
            cambios = self._catalogo.partidas()
        except Exception:
            logger.warning("No se pudo leer el catálogo administrado: se usa el base",
                           exc_info=True)
            return "", self._recursos
        if not cambios:
            return "", self._recursos
        clave = huella_catalogo(cambios)
        if self._con_catalogo is not None and self._con_catalogo[0] == clave:
            return self._con_catalogo
        self._con_catalogo = (clave, recursos_con_catalogo(self._recursos, cambios))
        return self._con_catalogo

    @property
    def uf(self) -> ValorUF:
        """La UF con que se procesaron las licitaciones demo (o el respaldo si no hay demo)."""
        return self._uf() or uf_respaldo(self._recursos.config.uf)

    @property
    def historico(self) -> AlmacenHistorico:
        return self._historico

    @property
    def cierres(self) -> AlmacenCierres:
        """Cierres de contrato (paso 11): también alimentan la memoria vigente."""
        return self._cierres

    def _recursos_vigentes(self) -> tuple[str, Recursos]:
        """(versión del histórico cargado, de los cierres y huella del catálogo, recursos).
        Si el histórico o los cierres fallan, la demo con el catálogo administrado."""
        clave_catalogo, base = self._recursos_base()
        try:
            version = (self._historico.version(), self._cierres.version())
            if version == (0, "0"):
                return f"0|{clave_catalogo}", base
            clave = f"{version[0]}|{version[1]}|{clave_catalogo}"
            if self._vigentes is not None and self._vigentes[0] == clave:
                return self._vigentes
            precios, proveedores = aportes(self._cierres.cierres(),
                                           self._historico.proveedores())
            vigentes = recursos_con_cargado(base, (*self._historico.precios(), *precios),
                                            proveedores, self._historico.modos())
        except Exception:
            logger.warning("No se pudo leer el histórico cargado: se usa el de demo",
                           exc_info=True)
            return f"0|{clave_catalogo}", base
        self._vigentes = (clave, vigentes)
        return self._vigentes

    @property
    def repo(self) -> Repositorio:
        return self._repo

    def resultado(self, licitacion_id: str) -> Resultado:
        """Salida de los pasos 01–05 (solo lectura: los modelos son inmutables), con las
        cotizaciones subidas desde la web sumadas, las líneas dudosas que una persona confirmó
        (ya comparables, con su código), las cifras que los oferentes corrigieron al responder
        una consulta y el histórico que cargó la empresa. Se recalcula solo si cambia algo."""
        corregidas = respuesta_oferente.correcciones(
            respuesta_oferente.registros(self._repo, licitacion_id))
        huella_cargado, con_cargado = self._con_cargado(licitacion_id)
        codigos = self._codigos_confirmados(licitacion_id, con_cargado.alertas)
        if not codigos and not corregidas:
            return con_cargado
        huella = hashlib.sha256(json.dumps(
            [huella_cargado, [c.model_dump() for c in corregidas], sorted(codigos.items())],
            sort_keys=True, default=str).encode()).hexdigest()
        guardado = self._confirmados.get(licitacion_id)
        if guardado is not None and guardado[0] == huella:
            return guardado[1]
        recursos = self._recursos_vigentes()[1]
        confirmado = self._con_dudosas_confirmadas(con_cargado, codigos, recursos)
        combinado = con_correcciones(confirmado, corregidas, recursos)
        if codigos:  # al rearmar, las confirmadas ya no son dudosas: su hallazgo se mantiene
            dudosas = _con_codigo_confirmado(
                [a for a in con_cargado.alertas if a.tipo == TipoAlerta.CODIGO_DUDOSO], codigos)
            combinado = combinado.model_copy(update={"alertas": (
                *dudosas,
                *(a for a in combinado.alertas if a.tipo != TipoAlerta.CODIGO_DUDOSO))})
        self._confirmados = {**self._confirmados, licitacion_id: (huella, combinado)}
        return combinado

    def _con_cargado(self, licitacion_id: str) -> tuple[str, Resultado]:
        """(huella, la licitación con las subidas y el histórico cargado), sin decisiones."""
        base = self.resultado_base(licitacion_id)
        subidas = self._subidas(licitacion_id)
        version, recursos = self._recursos_vigentes()
        monedas = self._normalizaciones(licitacion_id)
        huella = hashlib.sha256(json.dumps([subidas, version, id(base), monedas],
                                           sort_keys=True, default=str).encode()).hexdigest()
        if not subidas and not monedas and recursos is self._recursos:
            return huella, base
        guardado = self._combinados.get(licitacion_id)
        if guardado is not None and guardado[0] == huella:
            return guardado
        cots = tuple(Cotizacion.model_validate(d) for d in subidas)
        if cots:
            con_cargado = con_subidas(base, cots, recursos)
        elif recursos is not self._recursos:
            con_cargado = armar(base.licitacion, base.cotizaciones, base.itemizado, recursos,
                                base.uf)
        else:
            con_cargado = base
        con_cargado = self._con_normalizaciones(con_cargado, monedas, recursos)
        self._combinados = {**self._combinados, licitacion_id: (huella, con_cargado)}
        return huella, con_cargado

    def _codigos_confirmados(self, licitacion_id: str,
                             alertas: Sequence[Alerta]) -> dict[str, str]:
        if not any(a.tipo == TipoAlerta.CODIGO_DUDOSO for a in alertas):
            return {}
        try:
            decisiones = self._repo.decisiones(licitacion_id)
            if "confirmada" not in decisiones.values():
                return {}
            aprendidos = self._repo.sinonimos_aprendidos()
        except Exception:
            logger.warning("No se pudieron leer las decisiones o los sinónimos", exc_info=True)
            return {}
        return codigos_confirmados(alertas, decisiones, aprendidos,
                                   self.recursos_demo.catalogo)

    def _con_dudosas_confirmadas(self, r: Resultado, codigos: Mapping[str, str],
                                 recursos: Recursos) -> Resultado:
        """Las líneas dudosas confirmadas de las cotizaciones, con su código y comparables."""
        if not codigos:
            return r
        por_origen = {(clave_oferente(a.oferente), a.origen.archivo, a.origen.hoja,
                       a.origen.fila, a.texto_original): codigos[a.id]
                      for a in r.alertas if a.id in codigos}
        catalogo = self.recursos_demo.catalogo

        def linea(oferente: str, l: Linea) -> Linea:
            o = l.cruda.origen
            codigo = por_origen.get((clave_oferente(oferente), o.archivo, o.hoja, o.fila,
                                     l.cruda.descripcion)) if l.dudosa else None
            if codigo is None:
                return l
            return l.model_copy(update={"codigo": codigo, "dudosa": False,
                                        "unidad": l.unidad or catalogo[codigo].unidad,
                                        "metodo": Metodo.PERSONA, "confianza": 1.0})

        cots = tuple(c.model_copy(update={"lineas": tuple(linea(c.oferente, l)
                                                          for l in c.lineas)})
                     for c in r.cotizaciones)
        return armar(r.licitacion, cots, r.itemizado, recursos, r.uf)

    def resultado_base(self, licitacion_id: str) -> Resultado:
        """La licitación tal como viene de su carpeta (o como se creó en la web), sin subidas."""
        if licitacion_id in self._resultados:
            return self._resultados[licitacion_id]
        creada = self._creada(licitacion_id)
        if creada is None:
            raise NoEncontrado(f"No existe la licitación {licitacion_id}")
        return creada

    # --- moneda e IVA corregidos por la persona (`normalizacion`) -------------------------

    def _normalizaciones(self, licitacion_id: str) -> dict[str, dict]:
        try:
            return {k: dict(v) for k, v in self._repo.normalizaciones(licitacion_id).items()}
        except Exception:
            logger.warning("No se pudieron leer las correcciones de moneda/IVA", exc_info=True)
            return {}

    def _con_normalizaciones(self, r: Resultado, monedas: Mapping[str, Mapping],
                             recursos: Recursos) -> Resultado:
        """Rehace moneda/IVA de las cotizaciones corregidas y vuelve a correr los pasos 03–05."""
        if not monedas:
            return r
        uf_para = proveedor_uf(self._recursos.config.uf, r.uf)
        tol = self._recursos.config.tolerancia_total_pct
        cots = tuple(
            renormalizar(c, m.get("moneda"), m.get("iva"), uf_para, tol)
            if (m := monedas.get(clave_oferente(c.oferente))) else c
            for c in r.cotizaciones)
        return armar(r.licitacion, cots, r.itemizado, recursos, r.uf)

    def cotizacion_de(self, licitacion_id: str, oferente: str) -> Cotizacion:
        """La cotización del oferente (nombre completo o corto, sin importar tildes/mayúsculas)."""
        clave = clave_oferente(oferente)
        r = self.resultado(licitacion_id)
        cot = next((c for c in r.cotizaciones
                    if clave in (clave_oferente(c.oferente), clave_oferente(c.recepcion.corto))),
                   None)
        if cot is None:
            raise NoEncontrado(f"{oferente} no cotizó en {licitacion_id}")
        return cot

    def corregir_normalizacion(self, licitacion_id: str, oferente: str, moneda: Moneda | None,
                               iva: EstadoIVA | None) -> respuestas.Json:
        """La persona corrige la moneda y/o el IVA detectados; se recalcula todo. Devuelve la
        cotización como en `GET /licitaciones/{id}` (con las claves de normalización)."""
        cot = self.cotizacion_de(licitacion_id, oferente)
        clave = clave_oferente(cot.oferente)
        previa = self._normalizaciones(licitacion_id).get(clave, {})
        datos = {"moneda": moneda or previa.get("moneda"), "iva": iva or previa.get("iva")}
        self._repo.guardar_normalizacion(licitacion_id, clave, datos)
        return self.cotizacion_json(licitacion_id, cot.oferente)

    def cotizacion_json(self, licitacion_id: str, oferente: str) -> respuestas.Json:
        nombre = self.cotizacion_de(licitacion_id, oferente).oferente
        lic = self.licitacion(licitacion_id)
        return next(c for c in lic["cotizaciones"] if c["oferente"] == nombre)

    # --- licitaciones creadas desde la web (`licitaciones_creadas`) ---------------------

    def _uf(self) -> ValorUF | None:
        """La UF de la instancia (la del día o la de las demo); sin ninguna, la guardada al
        crear. Producción no procesa demo (`config.LICITACIONES_PRODUCCION`): usa la del día."""
        if self._uf_instancia is not None:
            return self._uf_instancia
        return next((r.uf for r in self._resultados.values()), None)

    def _datos_creada(self, licitacion_id: str) -> Mapping | None:
        try:
            return self._repo.licitacion_creada(licitacion_id)
        except Exception:
            logger.warning("No se pudo leer la licitación creada", exc_info=True)
            return None

    def _creada(self, licitacion_id: str) -> Resultado | None:
        """Se lee del repositorio en cada pedido (otra instancia pudo crearla o borrarla);
        el `Resultado` armado se guarda mientras no cambien los datos ni la UF."""
        datos = self._datos_creada(licitacion_id)
        if datos is None:
            return None
        uf = self._uf()
        clave_catalogo, recursos = self._recursos_base()
        confirmadas = self._itemizado_confirmado(licitacion_id, datos)
        codigos = self._codigos_confirmados(licitacion_id, creadas.alertas_itemizado(datos))
        huella = (f"{datos['creada_en']}|{uf.valor_clp if uf else ''}|{clave_catalogo}"
                  f"|{sorted(confirmadas)}|{sorted(codigos.items())}")
        guardado = self._creadas.get(licitacion_id)
        if guardado is not None and guardado[0] == huella:
            return guardado[1]
        r = creadas.resultado_de(datos, recursos, uf, confirmadas, codigos)
        self._creadas = {**self._creadas, licitacion_id: (huella, r)}
        return r

    def _itemizado_vigente(self, licitacion_id: str, datos: Mapping) -> tuple:
        """El itemizado con las líneas dudosas confirmadas ya comparables (para contarlas)."""
        confirmadas = self._itemizado_confirmado(licitacion_id, datos)
        codigos = self._codigos_confirmados(licitacion_id, creadas.alertas_itemizado(datos))
        return creadas.itemizado_vigente(datos, confirmadas, codigos)

    def _resumen_creada(self, datos: Mapping, n_cotizaciones: int = 0) -> respuestas.Json:
        """Fila de una creada: `partidas` cuenta también las dudosas confirmadas."""
        return creadas.resumen(datos, self.recursos_demo, n_cotizaciones,
                               self._itemizado_vigente(datos["licitacion"]["id"], datos))

    def _itemizado_confirmado(self, licitacion_id: str, datos: Mapping) -> frozenset[str]:
        """Ids de los hallazgos del itemizado que una persona confirmó (entran a comparar)."""
        ids = {a.id for a in creadas.alertas_itemizado(datos)}
        if not ids:
            return frozenset()
        try:
            decisiones = self._repo.decisiones(licitacion_id)
        except Exception:
            logger.warning("No se pudieron leer las decisiones", exc_info=True)
            return frozenset()
        return frozenset(i for i in ids if decisiones.get(i) == "confirmada")

    def _alertas_itemizado(self, licitacion_id: str) -> tuple:
        """Las líneas dudosas del itemizado de una licitación creada (las demo no tienen)."""
        if licitacion_id in self._resultados:
            return ()
        datos = self._datos_creada(licitacion_id)
        if datos is None:
            return ()
        alertas = creadas.alertas_itemizado(datos)
        return _con_codigo_confirmado(alertas, self._codigos_confirmados(licitacion_id, alertas))

    def _ids_creadas(self) -> list[str]:
        try:
            return [d["licitacion"]["id"] for d in self._repo.licitaciones_creadas()]
        except Exception:
            logger.warning("No se pudieron listar las licitaciones creadas", exc_info=True)
            return []

    def ids_licitaciones(self) -> list[str]:
        """Ids de todas las licitaciones: primero las demo, luego las creadas."""
        return [*self._resultados, *self._ids_creadas()]

    def es_demo(self, licitacion_id: str) -> bool:
        return licitacion_id in self._resultados

    def crear_licitacion(self, campos: Mapping[str, str], archivo: str,
                         contenido: bytes,
                         extra: Mapping[str, object] | None = None) -> respuestas.Json:
        """Lee y normaliza el itemizado, guarda la licitación y devuelve su detalle.
        `campos` puede traer `comuna` y `origen`; `extra` se guarda tal cual en su JSON."""
        if len(self._ids_creadas()) >= creadas.MAX_LICITACIONES:
            raise creadas.DemasiadasLicitaciones(
                f"Ya hay {creadas.MAX_LICITACIONES} licitaciones creadas: borra alguna antes.")
        uf = self._uf() or uf_respaldo(self._recursos.config.uf)
        try:
            aprendidos = self._repo.sinonimos_aprendidos()
        except Exception:
            logger.warning("No se pudieron leer los sinónimos aprendidos", exc_info=True)
            aprendidos = {}
        recursos = self.recursos_demo  # con las partidas agregadas al catálogo
        lineas = creadas.normalizar_itemizado(archivo, contenido, campos["region"], uf,
                                              recursos, aprendidos)
        id_ = creadas.nuevo_id(campos["nombre"], lambda i: i in self._resultados
                               or self._datos_creada(i) is not None)
        lineas = con_codigos_locales(lineas, id_)  # sin candidato del catálogo: código local
        datos = creadas.datos_licitacion(id_, campos["nombre"], campos["obra"], campos["region"],
                                         campos["especialidad"], campos["criterio"], lineas,
                                         archivo, uf, campos.get("comuna") or "",
                                         campos.get("origen") or origenes.POR_DEFECTO)
        if extra:  # p. ej. el correo del que salió (idempotencia de la ingesta)
            datos = {**datos, **extra}
        factor = presupuesto_carga.factor_itemizado(archivo, contenido, uf.valor_clp)
        datos = {**datos, "presupuesto_estimado": presupuestos.pus_de_itemizado(lineas, factor)}
        self._repo.guardar_licitacion_creada(id_, datos)
        return creadas.detalle(datos, recursos)

    def borrar_licitacion(self, licitacion_id: str) -> respuestas.Json:
        """Solo las creadas desde la web; borra también su estado (decisiones, subidas...) y su
        cierre de contrato (`borro_cierre`). Su auditoría queda solo en la global."""
        if licitacion_id in self._resultados:
            raise creadas.LicitacionNoBorrable(
                f"{licitacion_id} es una licitación demo: no se puede borrar (usa reiniciar).")
        if not self._repo.borrar_licitacion_creada(licitacion_id):
            raise NoEncontrado(f"No existe la licitación {licitacion_id}")
        self._creadas = {k: v for k, v in self._creadas.items() if k != licitacion_id}
        self._combinados = {k: v for k, v in self._combinados.items() if k != licitacion_id}
        self._confirmados = {k: v for k, v in self._confirmados.items() if k != licitacion_id}
        # igual que `reiniciar`: su cierre y lo que sumó al histórico y a la ficha se van con ella
        borro_cierre = self._cierres.borrar(licitacion_id)
        return {"ok": True, "id": licitacion_id, "borro_cierre": borro_cierre}

    def licitaciones(self) -> list[respuestas.Json]:
        """Listado: primero las demo (en el orden en que se cargaron), luego las creadas."""
        demo = [{**respuestas.resumen_licitacion(r, self._repo.adjudicacion(i)),
                 **creadas.resumen_demo(r),
                 "cotizaciones_por_origen": origenes.conteo(self._origenes(i, r).values())}
                for i in self._resultados for r in (self.resultado(i),)]
        try:
            guardadas = list(self._repo.licitaciones_creadas())
        except Exception:
            logger.warning("No se pudieron listar las licitaciones creadas", exc_info=True)
            guardadas = []
        return demo + [{**self._resumen_creada(d, len(subidas)),
                        "adjudicada": self._adjudicada(d["licitacion"]["id"]),
                        "cotizaciones_por_origen": origenes.conteo(
                            origenes.de_subida(self._repo, d["licitacion"]["id"], s)
                            for s in subidas)}
                       for d in guardadas for subidas in (self._subidas(d["licitacion"]["id"]),)]

    def _origenes(self, licitacion_id: str, r: Resultado) -> dict[str, str]:
        """Oferente -> origen de su cotización vigente (`origen.de_cotizaciones`)."""
        return origenes.de_cotizaciones(self._repo, licitacion_id,
                                        [c.oferente for c in r.cotizaciones],
                                        self._subidas(licitacion_id))

    def _adjudicada(self, licitacion_id: str) -> bool:
        try:
            return self._repo.adjudicacion(licitacion_id) is not None
        except Exception:
            logger.warning("No se pudo leer la adjudicación", exc_info=True)
            return False

    def _subidas(self, licitacion_id: str) -> list[dict]:
        try:
            return [dict(d) for d in self._repo.cotizaciones_subidas(licitacion_id)]
        except Exception:
            logger.warning("No se pudieron leer las cotizaciones subidas", exc_info=True)
            return []

    def subir(self, licitacion_id: str, cotizacion: Cotizacion) -> bool:
        """Guarda una cotización subida desde la web. True si reemplazó la de ese oferente
        (sea una subida anterior o una de la carpeta de la licitación)."""
        return self.subir_version(licitacion_id, cotizacion)["reemplazada"]

    def subir_version(self, licitacion_id: str, cotizacion: Cotizacion,
                      origen: versiones.Origen = "subida") -> respuestas.Json:
        """Como `subir`, pero la guarda como versión nueva (ver `versiones`) y devuelve
        `{reemplazada, version, version_anterior, ronda}`."""
        return versiones.registrar(self, licitacion_id, cotizacion, origen)

    _resultado = resultado

    def licitacion(self, licitacion_id: str) -> respuestas.Json:
        r = self._resultado(licitacion_id)
        adjudicacion = self._repo.adjudicacion(licitacion_id)
        detalle = respuestas.licitacion(r, adjudicacion,
                                        self._flujo(licitacion_id, r, adjudicacion))
        por_oferente = self._origenes(licitacion_id, r)
        return {**detalle,
                "cotizaciones": [{**c, "origen": por_oferente.get(c["oferente"], "web")}
                                 for c in detalle["cotizaciones"]],
                "cotizaciones_por_origen": origenes.conteo(por_oferente.values()),
                "presupuesto": presupuestos.resumen(r, self.presupuesto_partidas(licitacion_id)),
                **self._demo_y_partidas(licitacion_id, r)}

    def _flujo(self, licitacion_id: str, r: Resultado,
               adjudicacion: Adjudicacion | None) -> respuestas.Json:
        """Estado real de los pasos (ver `pasos_flujo`); lo que no se pueda leer no lo frena."""
        try:
            ciclo = invitados.estado(self, licitacion_id)
            faltan = [f["nombre"] for f in invitados.faltan(self, licitacion_id)]
        except Exception:
            logger.warning("No se pudo leer el ciclo de %s", licitacion_id, exc_info=True)
            ciclo, faltan = {}, []
        try:
            cierre = self._cierres.cierre(licitacion_id)
        except Exception:
            logger.warning("No se pudo leer el cierre de %s", licitacion_id, exc_info=True)
            cierre = None
        return pasos_flujo.calcular(
            len(r.cotizaciones), self.hallazgos(licitacion_id),
            respuesta_oferente.registros(self._repo, licitacion_id), ciclo, faltan,
            adjudicacion.oferente if adjudicacion else None,
            cierre.model_dump() if cierre is not None else None)

    def _demo_y_partidas(self, licitacion_id: str, r: Resultado) -> respuestas.Json:
        """`demo` y `partidas` con los mismos valores que la fila de `GET /licitaciones`."""
        datos = None if licitacion_id in self._resultados else self._datos_creada(licitacion_id)
        fila = (self._resumen_creada(datos) if datos is not None
                else creadas.resumen_demo(r))
        return {"demo": fila["demo"], "partidas": fila["partidas"], "origen": fila["origen"]}

    def hallazgos(self, licitacion_id: str) -> list[respuestas.Json]:
        r = self._resultado(licitacion_id)
        decisiones = self._repo.decisiones(licitacion_id)
        alertas = (*r.alertas, *self._alertas_itemizado(licitacion_id))  # al final: no mueve [0]
        de_alertas = [respuestas.hallazgo_alerta(a, r, decisiones.get(a.id, "pendiente"))
                      for a in alertas]
        fichas = self._fichas_que_destacan(licitacion_id, r.fichas)
        de_fichas = [
            respuestas.hallazgo_ficha(f, id_, decisiones.get(id_, "pendiente"))
            for f in fichas for id_ in (id_ficha(licitacion_id, f.oferente),)
        ]
        de_condiciones = [  # condiciones comerciales: no tocan alertas ni ranking
            respuestas.hallazgo_alerta(a, r, decisiones.get(a.id, "pendiente"))
            for a in condiciones_hallazgos.alertas_condiciones(
                r, self._recursos.config.condiciones)]
        hay_dudosas = any(a.tipo == TipoAlerta.CODIGO_DUDOSO for a in alertas)
        aprendidos = self._repo.sinonimos_aprendidos() if hay_dudosas else {}
        sugeridos = self._codigos_sugeridos(licitacion_id) if hay_dudosas else {}
        return [{**h, **_aprendido(h, aprendidos), **_sugerido(h, sugeridos),
                 "referencia_publica": precios_publicos.referencia(h.get("codigo"))}
                for h in de_alertas + de_fichas + de_condiciones]  # respaldo: no toca el ranking

    def _codigos_sugeridos(self, licitacion_id: str) -> dict[str, str | None]:
        """Id de línea dudosa -> el código que sugirió Uni (el de la lectura, antes de que una
        persona lo confirmara con otro)."""
        crudas = list(self._con_cargado(licitacion_id)[1].alertas)
        if licitacion_id not in self._resultados:
            datos = self._datos_creada(licitacion_id)
            crudas += list(creadas.alertas_itemizado(datos)) if datos is not None else []
        return {a.id: a.codigo for a in crudas if a.tipo == TipoAlerta.CODIGO_DUDOSO}

    def condiciones(self, licitacion_id: str) -> respuestas.Json:
        """Cuadro comparativo de condiciones comerciales por oferente (solo lectura)."""
        r = self._resultado(licitacion_id)
        return condiciones_hallazgos.cuadro(r, self._recursos.config.condiciones)

    def _cierre_propio(self, licitacion_id: str) -> Cierre | None:
        try:
            return self._cierres.cierre(licitacion_id)
        except Exception:
            logger.warning("No se pudo leer el cierre de %s", licitacion_id, exc_info=True)
            return None

    def _fichas_que_destacan(self, licitacion_id: str, fichas: tuple[FichaProveedor, ...]
                             ) -> list[FichaProveedor]:
        """Las fichas que son hallazgo. La del adjudicado no cuenta lo que sumó el cierre de
        esta misma licitación: esa memoria es para las licitaciones que vienen."""
        ref = self._recursos.config.ppc_referencia
        propio = self._cierre_propio(licitacion_id)

        def destaca(f: FichaProveedor) -> bool:
            if propio is not None and propio.oferente == f.oferente:
                f = ficha_sin_cierre(f, propio)
            return respuestas.ficha_destaca(f, ref)

        return [f for f in fichas if destaca(f)]

    def _ubicar(self, hallazgo_id: str) -> tuple[str, respuestas.Json]:
        candidatas = [*self._resultados,
                      *(i for i in self._ids_creadas() if hallazgo_id.startswith(f"{slug(i)}-"))]
        for licitacion_id in candidatas:
            for h in self.hallazgos(licitacion_id):
                if h["id"] == hallazgo_id:
                    return licitacion_id, h
        raise NoEncontrado(f"No existe el hallazgo {hallazgo_id}")

    ubicar = _ubicar  # (licitacion_id, hallazgo) para la auditoría

    def _validar_codigo(self, h: respuestas.Json, codigo: str | None) -> str | None:
        """El código que eligió la persona para una línea dudosa: debe estar en el catálogo."""
        if codigo is None:
            return None
        limpio = codigo.strip().upper()
        if h["tipo"] != TipoAlerta.CODIGO_DUDOSO.value:
            raise CodigoInvalido("Solo una línea dudosa (codigo_dudoso) acepta «codigo».")
        if limpio not in self.recursos_demo.catalogo:
            raise CodigoInvalido(f"El código {codigo.strip()} no está en el catálogo Brickies.")
        return limpio

    def decidir(self, hallazgo_id: str, decision: Decision,
                autor: str | None = None, codigo: str | None = None) -> respuestas.Json:
        """Confirma o descarta. En una línea dudosa, `codigo` (del catálogo) es el que elige la
        persona: con `confirmar` la línea queda con ese código, entra a la comparación y se
        aprende el sinónimo, igual que con el código sugerido. Lanza `CodigoInvalido`."""
        licitacion_id, h = self._ubicar(hallazgo_id)
        elegido = self._validar_codigo(h, codigo)
        estado = ESTADO_DE[decision]
        if elegido is not None and estado == "confirmada":
            h = {**h, "codigo": elegido,
                 "partida_nombre": self.recursos_demo.catalogo[elegido].nombre}
        self._repo.guardar_decision(licitacion_id, hallazgo_id, estado)
        es_dudoso = h["tipo"] == TipoAlerta.CODIGO_DUDOSO.value
        if es_dudoso and estado == "confirmada" and h["codigo"]:
            self._repo.guardar_sinonimo(h["texto_original"], h["codigo"], autor,
                                        licitacion_origen=licitacion_id)  # paso 09
            return {**h, "estado": estado, "sinonimo_aprendido": _sinonimo(h)}
        if es_dudoso:
            self._repo.olvidar_sinonimos([h["texto_original"]])
        return {**h, "estado": estado, **({"sinonimo_aprendido": None} if es_dudoso else {})}

    def consulta(self, licitacion_id: str, hallazgo_id: str,
                 redactor: consultas.RedactorLLM | None) -> respuestas.Json:
        """Borrador de consulta al oferente; no envía nada (lo aprueba una persona).

        El borrador que escribió el modelo se guarda: el mismo hallazgo devuelve el mismo texto
        sin volver a pagar (`reiniciar` no lo borra). La plantilla no se guarda: es gratis."""
        h = next((x for x in self.hallazgos(licitacion_id) if x["id"] == hallazgo_id), None)
        if h is None:
            raise NoEncontrado(f"No existe el hallazgo {hallazgo_id} en {licitacion_id}")
        if h["oferente"] == creadas.OFERENTE_ITEMIZADO:
            raise consultas.SinConsulta(
                f"El hallazgo {hallazgo_id} es una línea del itemizado del estudio: no hay "
                "oferente a quien consultar; confírmalo o descártalo.")
        guardada = self._consulta_guardada(licitacion_id, hallazgo_id)
        if guardada is not None:
            return {**guardada, "desde_cache": True}
        borrador = consultas.consulta(h, redactor)
        if borrador["generado_por"] == "modelo":
            self._guardar_consulta(licitacion_id, hallazgo_id, borrador)
        return {**borrador, "desde_cache": False}

    def _consulta_guardada(self, licitacion_id: str, hallazgo_id: str) -> respuestas.Json | None:
        try:
            guardada = self._repo.consulta_guardada(licitacion_id, hallazgo_id)
        except Exception:
            logger.warning("No se pudo leer la consulta guardada", exc_info=True)
            return None
        return dict(guardada) if guardada is not None else None

    def _guardar_consulta(self, licitacion_id: str, hallazgo_id: str,
                          borrador: respuestas.Json) -> None:
        try:
            self._repo.guardar_consulta(licitacion_id, hallazgo_id, borrador)
        except Exception:
            logger.warning("No se pudo guardar la consulta redactada", exc_info=True)

    def ranking(self, licitacion_id: str, preset: str) -> respuestas.Json:
        r = self._resultado(licitacion_id)
        descartadas = {i for i, e in self._repo.decisiones(licitacion_id).items()
                       if e == "descartada"}
        cfg = self._recursos.config
        ajust = ajustados(r.cotizaciones, r.alertas, descartadas)
        ppto = self.presupuesto_partidas(licitacion_id)
        comercial = criterio_integral.evaluar(r, ajust, ppto, cfg, descartadas)
        rk = ranking(r.cotizaciones, ajust, r.fichas, preset, cfg,
                     extras={o: e.indicadores for o, e in comercial.items()})
        limpio = ranking(r.cotizaciones, ajust, r.fichas, preset, cfg,
                         extras={o: criterio_integral.sin_reparos(e.indicadores)
                                 for o, e in comercial.items()})
        sin_reparos = {f.oferente: f.puntaje for f in limpio.filas}
        respuesta = respuestas.ranking(rk, cfg.nota_pilares)
        total = presupuestos.total(r, ppto)
        return {**respuesta, "oferentes": [
            {**o, "vs_presupuesto": presupuestos.vs_ranking(o["ofertado"], o["ajustado"], total),
             # Puntos del total que le cuestan sus condiciones (0 si el preset no las pondera).
             "puntos_condiciones": max(0, sin_reparos.get(o["oferente"], o["puntaje"])
                                       - o["puntaje"]),
             "alertas_comerciales": list(comercial[o["oferente"]].alertas)
             if o["oferente"] in comercial else []}
            for o in respuesta["oferentes"]]}

    # --- presupuesto del estudio (`presupuesto`) ---------------------------------------

    def _presupuesto_cargado(self, licitacion_id: str) -> Mapping | None:
        try:
            return self._repo.presupuesto_cargado(licitacion_id)
        except Exception:
            logger.warning("No se pudo leer el presupuesto cargado", exc_info=True)
            return None

    def presupuesto_partidas(self, licitacion_id: str) -> dict[str, presupuestos.PartidaPresupuesto]:
        """P.U. estimado por código: lo cargado manda sobre la base (ficticio en la demo,
        la columna del itemizado en las creadas)."""
        if licitacion_id in self._resultados:
            base = presupuestos.ficticio_demo(self._resultados[licitacion_id],
                                              self._recursos.historicos)
        else:
            datos = self._datos_creada(licitacion_id) or {}
            base = presupuestos.de_mapa(datos.get("presupuesto_estimado") or {},
                                        presupuestos.ORIGEN_ITEMIZADO)
        cargado = self._presupuesto_cargado(licitacion_id) or {}
        return presupuestos.combinar(base, presupuestos.de_mapa(
            cargado.get("partidas") or {}, presupuestos.ORIGEN_CARGADO))

    def presupuesto(self, licitacion_id: str) -> respuestas.Json:
        r = self._resultado(licitacion_id)
        descartadas = {i for i, e in self._repo.decisiones(licitacion_id).items()
                       if e == "descartada"}
        cargado = self._presupuesto_cargado(licitacion_id)
        # `PUT []` lo borra: sin partidas cargadas no hay autor ni fecha que mostrar
        meta = ({k: v for k, v in cargado.items() if k != "partidas"} or None
                if cargado and cargado.get("partidas") else None)
        return presupuestos.detalle(
            r, self.presupuesto_partidas(licitacion_id),
            ajustados(r.cotizaciones, r.alertas, descartadas),
            self._recursos.config.umbral_presupuesto_pct, meta)

    def codigos_itemizado(self, licitacion_id: str) -> set[str]:
        return {l.codigo for l in self._resultado(licitacion_id).itemizado if l.codigo}

    def guardar_presupuesto(self, licitacion_id: str, pus: Mapping[str, float],
                            archivo: str | None, autor: str) -> None:
        """Reemplaza lo cargado (una lista vacía lo borra: vuelve a la base)."""
        self._repo.guardar_presupuesto_cargado(licitacion_id, {
            "partidas": dict(pus), "archivo": archivo, "autor": autor,
            "cargado_en": datetime.now(timezone.utc).isoformat(timespec="seconds")})

    def adjudicar(self, licitacion_id: str, oferente: str,
                  criterio: str | None = None) -> respuestas.Json:
        """Registra la decisión y el criterio (preset) con que se tomó; sin criterio, el del
        ranking por defecto. Un criterio desconocido levanta `KeyError`. `oferente` puede ser
        el nombre o el corto, sin importar mayúsculas ni tildes (como en `versiones`). Si había
        un cierre de contrato con otro oferente, se borra (`borro_cierre` en la respuesta)."""
        criterio = criterio or PRESET_POR_DEFECTO
        if criterio not in self._recursos.config.presets:
            raise KeyError(criterio)
        r = self._resultado(licitacion_id)
        buscado = clave_oferente(oferente)
        cot = next((c for c in r.cotizaciones if c.oferente == oferente), None) or next(
            (c for c in r.cotizaciones
             if buscado in (clave_oferente(c.oferente), clave_oferente(c.recepcion.corto))),
            None)
        if cot is None:
            raise NoEncontrado(f"{oferente} no cotizó en {licitacion_id}")
        oferente = cot.oferente  # se guarda el nombre completo, como lo cotizó
        borro_cierre = self._borrar_cierre_de_otro(licitacion_id, oferente)
        adj = Adjudicacion(licitacion=licitacion_id, oferente=oferente,
                           registrada_en=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                           criterio=criterio)
        self._repo.guardar_adjudicacion(adj)
        return {"licitacion": licitacion_id, "oferente": oferente,
                "registrada_en": adj.registrada_en, "borro_cierre": borro_cierre}

    def _borrar_cierre_de_otro(self, licitacion_id: str, oferente: str) -> bool:
        """Readjudicar a otro oferente deja obsoleto el cierre del anterior: se borra (y con él
        lo que sumó al histórico y a la ficha). Readjudicar al mismo no lo toca."""
        try:
            previo = self._cierres.cierre(licitacion_id)
        except Exception:
            logger.warning("No se pudo leer el cierre de %s", licitacion_id, exc_info=True)
            return False
        if previo is None or previo.oferente == oferente:
            return False
        return self._cierres.borrar(licitacion_id)

    def reiniciar(self, licitacion_id: str) -> respuestas.Json:
        """Vuelve la licitación a su estado inicial: hallazgos pendientes, sin adjudicación
        y sin los sinónimos que se aprendieron con sus partidas dudosas (demo repetible)."""
        r = self._resultado(licitacion_id)
        self._repo.reiniciar(licitacion_id)
        self._cierres.borrar(licitacion_id)  # y con él lo que sumó al histórico y a la ficha
        self._repo.olvidar_sinonimos(
            a.texto_original for a in r.alertas
            if a.tipo == TipoAlerta.CODIGO_DUDOSO and a.texto_original)
        return {"ok": True}

    def contexto_cad(self, licitacion_id: str, preset: str) -> respuestas.Json:
        r = self._resultado(licitacion_id)
        cfg = self._recursos.config
        if preset not in cfg.presets:
            raise KeyError(preset)
        pilares = pesos_pilares(pesos_indicadores(cfg.presets[preset], cfg), cfg)
        adj = self._repo.adjudicacion(licitacion_id)
        corto = next((c.recepcion.corto for c in r.cotizaciones
                      if adj and c.oferente == adj.oferente), None)
        adjudicacion = ({"oferente": adj.oferente, "oferente_corto": corto,
                         "fecha": adj.registrada_en, "preset": preset,
                         "criterio": adj.criterio} if adj else None)
        return respuestas.contexto_cad(r, pilares, self._recursos.precios_complementos,
                                       adjudicacion)

    def presets(self) -> list[str]:
        return list(self._recursos.config.presets)
