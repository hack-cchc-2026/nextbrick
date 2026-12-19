"""Catálogo NextBrick administrable: listar, agregar, ajustar y borrar partidas sin tocar código.

El catálogo base (`datos/catalogo.json`) no se modifica: los cambios viven en el
`AlmacenCatalogo` del servicio y se suman al leer (`catalogo_vigente`). Desde que se guarda,
una partida agregada se usa al normalizar cotizaciones subidas (web o correo), itemizados de
licitaciones creadas e histórico cargado. Las licitaciones demo se procesan con el catálogo
base, así que no cambian. Cada cambio queda en la auditoría.

Regla del código generado (`NB-<ESP>-<MAT>-<NNN>`, la convención del catálogo base):
  ESP  abreviatura de la especialidad en `config.catalogo.abreviaturas_especialidad`; si no
       está, sus 3 primeras letras (sin tildes, mayúsculas). «Terminaciones» → TER.
  MAT  las 3 primeras letras de la primera palabra significativa del nombre (se saltan
       artículos y preposiciones). «Cerámica de piso 30x30» → CER.
  NNN  la primera medida del nombre con 3 dígitos (como la dimensión del base: 110, 075) o,
       si no trae, el primer correlativo libre desde 001 (el 000 no se genera: en el base
       es «sin medida» y una partida agregada lo confundía); si ese código ya existe, el
       siguiente número libre.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from collections.abc import Iterable, Mapping
from typing import Any

from nextbrick_estudio import auditoria, precios_publicos
from nextbrick_estudio.catalogo_almacen import PartidaAdministrada
from nextbrick_estudio.config import Config
from nextbrick_estudio.licitaciones_creadas import lineas_de
from nextbrick_estudio.normaliza import Catalogo, PartidaCatalogo
from nextbrick_estudio.numeros import normalizar_texto, normalizar_unidad
from nextbrick_estudio.repositorio import ahora_iso
from nextbrick_estudio.servicio import NoEncontrado, Servicio
from nextbrick_estudio.sinonimos import MAX_TEXTO

Json = dict[str, Any]

# Las descripciones de Mercado Público suelen pasar de 120 caracteres (contratos con comuna y
# línea en el nombre); con 120 quedaban fuera del catálogo y salían como «código dudoso».
MAX_NOMBRE = 500
MAX_ESPECIALIDAD = 40
MAX_SINONIMOS = 20
FORMATO_CODIGO = re.compile(r"^NB-[A-Z]{2,4}-[A-Z0-9]{2,4}-[0-9]{3}$")
_PALABRAS_VACIAS = frozenset(
    "de del la las el los y e o u a en con para por sin tipo segun incluye".split())
_MEDIDA = re.compile(r"\d+")


class PartidaInvalida(ValueError):
    """Datos que no sirven (422)."""


class PartidaDuplicada(ValueError):
    """El código ya existe (409)."""


class PartidaBase(ValueError):
    """Acción no permitida sobre una partida del catálogo base (403)."""


class PartidaEnUso(ValueError):
    """La partida se usa en líneas, itemizados o histórico (409)."""

    def __init__(self, mensaje: str, usos: Json) -> None:
        super().__init__(mensaje)
        self.usos = usos


# --- validación y código -------------------------------------------------------------------

def _sin_tildes(texto: str) -> str:
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()


def slug_especialidad(texto: str | None) -> str:
    """«Eléctricas» → «electricas»; «Obra gruesa» → «obra-gruesa»."""
    limpio = re.sub(r"[^a-z0-9]+", " ", _sin_tildes(str(texto or "")).lower())
    return "-".join(limpio.split())


def validar_especialidad(texto: str | None) -> str:
    esp = slug_especialidad(texto)
    if len(re.sub(r"[^a-z]", "", esp)) < 2:
        raise PartidaInvalida("Falta la especialidad (p. ej. terminaciones, estructura).")
    if len(esp) > MAX_ESPECIALIDAD:
        raise PartidaInvalida(f"La especialidad no puede pasar de {MAX_ESPECIALIDAD} caracteres.")
    return esp


def validar_nombre(texto: str | None) -> str:
    nombre = " ".join(str(texto or "").split())
    if not normalizar_texto(nombre):
        raise PartidaInvalida("Falta el nombre de la partida.")
    if len(nombre) > MAX_NOMBRE:
        raise PartidaInvalida(f"El nombre no puede pasar de {MAX_NOMBRE} caracteres.")
    return nombre


def validar_unidad(texto: str | None, cfg: Config) -> str:
    """La unidad en el vocabulario del lector de cotizaciones (ml → m, m² → m2)."""
    cruda = str(texto or "").strip().lower()
    canonica = normalizar_unidad(cruda) or cruda
    validas = cfg.catalogo.unidades_validas
    if not cruda or (cruda not in validas and canonica not in validas):
        raise PartidaInvalida(
            f"Unidad no válida: {texto or '(vacía)'}. Usa una de {', '.join(validas)}.")
    return canonica


def validar_sinonimos(textos: Iterable[str] | None) -> tuple[str, ...]:
    limpios = tuple(dict.fromkeys(" ".join(str(t).split()) for t in (textos or ())
                                  if normalizar_texto(str(t))))
    if len(limpios) > MAX_SINONIMOS:
        raise PartidaInvalida(f"Máximo {MAX_SINONIMOS} sinónimos por partida.")
    largo = next((t for t in limpios if len(t) > MAX_TEXTO), None)
    if largo:
        raise PartidaInvalida(f"Un sinónimo no puede pasar de {MAX_TEXTO} caracteres.")
    return limpios


def validar_codigo(texto: str, catalogo: Catalogo) -> str:
    codigo = str(texto).strip().upper()
    if not FORMATO_CODIGO.match(codigo):
        raise PartidaInvalida(
            f"Código no válido: {texto}. Usa el formato NB-<ESP>-<MAT>-<NNN> (p. ej. "
            "NB-TER-CER-000).")
    if codigo in catalogo:
        raise PartidaDuplicada(f"El código {codigo} ya existe en el catálogo.")
    return codigo


def _letras(texto: str) -> str:
    return re.sub(r"[^A-Z]", "", _sin_tildes(texto).upper())


def generar_codigo(nombre: str, especialidad: str, catalogo: Catalogo, cfg: Config) -> str:
    """Ver la regla en el docstring del módulo."""
    esp = cfg.catalogo.abreviaturas_especialidad.get(especialidad) or _letras(especialidad)[:3]
    palabras = [_letras(p) for p in normalizar_texto(nombre).split()
                if p not in _PALABRAS_VACIAS]
    mat = next((p[:3] for p in palabras if len(p) >= 2), "GEN")
    medida = _MEDIDA.search(normalizar_texto(nombre))
    inicio = int(medida.group()) if medida and 0 < int(medida.group()) < 1000 else 1
    for n in (*range(inicio, 1000), *range(1, inicio)):
        codigo = f"NB-{esp}-{mat}-{n:03d}"
        if codigo not in catalogo:
            return codigo
    raise PartidaInvalida(f"No quedan códigos libres para NB-{esp}-{mat}: indica uno.")


# --- lectura -------------------------------------------------------------------------------

def _cambios(servicio: Servicio) -> dict[str, PartidaAdministrada]:
    return {p.codigo: p for p in servicio.catalogo.partidas()}


def _aprendidos(servicio: Servicio) -> Mapping[str, str]:
    return servicio.repo.sinonimos_aprendidos()


def _fila(p: PartidaCatalogo, origen: str, n_sinonimos: int, con_historico: bool,
          cambio: PartidaAdministrada | None) -> Json:
    return {"codigo": p.codigo, "nombre": p.nombre, "unidad": p.unidad,
            "especialidad": p.especialidad, "origen": origen, "n_sinonimos": n_sinonimos,
            "tiene_historico": con_historico,
            "referencia_publica": precios_publicos.referencia(p.codigo) is not None,
            "autor": cambio.autor if cambio else None,
            "actualizado_en": cambio.actualizado_en if cambio else None}


def filas(servicio: Servicio) -> list[Json]:
    """Todas las partidas vigentes: primero las base (en su orden), luego las agregadas."""
    recursos = servicio.recursos
    base = servicio.recursos_base_catalogo
    cambios = _cambios(servicio)
    sinonimos = Counter({**recursos.diccionario, **_aprendidos(servicio)}.values())
    con_historico = {r.codigo for r in recursos.historicos}
    return [_fila(p, "base" if c in base else "agregada", sinonimos.get(c, 0),
                  c in con_historico, cambios.get(c))
            for c, p in recursos.catalogo.items()]


def listar(servicio: Servicio, especialidad: str | None = None, q: str | None = None) -> Json:
    esp, texto = slug_especialidad(especialidad), normalizar_texto(q or "")
    todas = filas(servicio)
    elegidas = [f for f in todas
                if (not esp or f["especialidad"] == esp)
                and (not texto or texto in normalizar_texto(f["nombre"])
                     or texto in normalizar_texto(f["codigo"]))]
    cfg = servicio.recursos.config
    return {"partidas": elegidas, "total": len(elegidas),
            "especialidades": sorted({f["especialidad"] for f in todas if f["especialidad"]}),
            "unidades_validas": list(cfg.catalogo.unidades_validas),
            "persistencia": servicio.catalogo.persistencia}


def partida(servicio: Servicio, codigo: str) -> Json:
    fila = next((f for f in filas(servicio) if f["codigo"] == codigo), None)
    if fila is None:
        raise NoEncontrado(f"No existe la partida {codigo} en el catálogo")
    return fila


def usos(servicio: Servicio, codigo: str) -> Json:
    """Dónde se usa el código: líneas de cotizaciones, itemizados e histórico."""
    lineas, itemizados = [], []
    for lic in servicio.licitaciones():
        r = servicio.resultado(lic["id"])
        n = sum(1 for cot in r.cotizaciones for l in cot.lineas if l.codigo == codigo)
        if n:
            lineas.append({"licitacion_id": lic["id"], "lineas": n})
        if any(l.codigo == codigo for l in r.itemizado):
            itemizados.append(lic["id"])
    for datos in servicio.repo.licitaciones_creadas():
        id_ = datos["licitacion"]["id"]
        if id_ not in itemizados and any(l.codigo == codigo for l in lineas_de(datos)):
            itemizados.append(id_)
    historico = sum(1 for r in servicio.recursos.historicos if r.codigo == codigo)
    return {"lineas": lineas, "itemizados": itemizados, "historico": historico}


def en_uso(u: Json) -> bool:
    return bool(u["lineas"] or u["itemizados"] or u["historico"])


# --- escritura -----------------------------------------------------------------------------

def guardar_sinonimo(servicio: Servicio, texto: str, codigo: str, autor: str) -> None:
    """Como `sinonimos.agregar`, sin rearmar el listado (sirve para cargas masivas)."""
    clave = normalizar_texto(texto)
    previo = servicio.repo.sinonimos_aprendidos().get(clave)
    servicio.repo.guardar_sinonimo(texto, codigo, autor)
    auditoria.registrar(servicio.repo, licitacion_id=None, accion="agregar_sinonimo",
                        objetivo=clave, antes={"codigo": previo}, despues={"codigo": codigo},
                        autor=autor)


def _evento(servicio: Servicio, accion: str, codigo: str, antes: Json | None,
            despues: Json | None, autor: str) -> None:
    auditoria.registrar(servicio.repo, licitacion_id=None, accion=accion, objetivo=codigo,
                        antes=antes, despues=despues, autor=autor)


def _vista(p: PartidaAdministrada | PartidaCatalogo | None) -> Json | None:
    if p is None:
        return None
    return {"nombre": p.nombre, "unidad": p.unidad, "especialidad": p.especialidad}


def nueva_partida(datos: Mapping[str, Any], catalogo: Catalogo, cfg: Config,
                  autor: str) -> tuple[PartidaAdministrada, tuple[str, ...]]:
    """Valida y arma una partida agregada (con su código) y sus sinónimos. No guarda nada."""
    nombre = validar_nombre(datos.get("nombre"))
    unidad = validar_unidad(datos.get("unidad"), cfg)
    especialidad = validar_especialidad(datos.get("especialidad"))
    sinonimos = validar_sinonimos(datos.get("sinonimos"))
    codigo_dado = str(datos.get("codigo") or "").strip()
    codigo = (validar_codigo(codigo_dado, catalogo) if codigo_dado
              else generar_codigo(nombre, especialidad, catalogo, cfg))
    return PartidaAdministrada(codigo=codigo, nombre=nombre, unidad=unidad,
                               especialidad=especialidad, origen="agregada", autor=autor,
                               actualizado_en=ahora_iso()), sinonimos


def agregar(servicio: Servicio, datos: Mapping[str, Any], autor: str) -> Json:
    recursos = servicio.recursos
    nueva, sinonimos = nueva_partida(datos, recursos.catalogo, recursos.config, autor)
    servicio.catalogo.guardar([nueva])
    _evento(servicio, "agregar_partida", nueva.codigo, None, _vista(nueva), autor)
    for texto in sinonimos:
        guardar_sinonimo(servicio, texto, nueva.codigo, autor)
    return partida(servicio, nueva.codigo)


def _ajuste_base(servicio: Servicio, codigo: str, nombre: str | None,
                 unidad: str | None) -> PartidaAdministrada:
    base = servicio.recursos_base_catalogo[codigo]
    if unidad is not None and validar_unidad(unidad, servicio.recursos.config) != base.unidad:
        raise PartidaBase(f"{codigo} es del catálogo base: solo se puede cambiar su nombre "
                          "visible (no el código ni la unidad).")
    actual = servicio.recursos.catalogo[codigo]
    return PartidaAdministrada(
        codigo=codigo, nombre=validar_nombre(nombre) if nombre is not None else actual.nombre,
        unidad=base.unidad, especialidad=base.especialidad, origen="base")


def _ajuste_agregada(servicio: Servicio, previa: PartidaAdministrada, nombre: str | None,
                     unidad: str | None) -> PartidaAdministrada:
    nueva_unidad = (validar_unidad(unidad, servicio.recursos.config) if unidad is not None
                    else previa.unidad)
    if nueva_unidad != previa.unidad:
        u = usos(servicio, previa.codigo)
        if en_uso(u):
            raise PartidaEnUso(f"{previa.codigo} ya se usa: no se puede cambiar su unidad.", u)
    return previa.model_copy(update={
        "nombre": validar_nombre(nombre) if nombre is not None else previa.nombre,
        "unidad": nueva_unidad})


def _vuelve_al_original(servicio: Servicio, nueva: PartidaAdministrada) -> bool:
    """Una partida base cuyo nombre corregido quedó igual al del catálogo base."""
    base = servicio.recursos_base_catalogo.get(nueva.codigo)
    return nueva.origen == "base" and base is not None and nueva.nombre == base.nombre


def actualizar(servicio: Servicio, codigo: str, nombre: str | None, unidad: str | None,
               autor: str) -> Json:
    codigo = codigo.strip().upper()
    vigente = servicio.recursos.catalogo.get(codigo)
    if vigente is None:
        raise NoEncontrado(f"No existe la partida {codigo} en el catálogo")
    if nombre is None and unidad is None:
        raise PartidaInvalida("Indica el nombre o la unidad a cambiar.")
    if codigo in servicio.recursos_base_catalogo:
        nueva = _ajuste_base(servicio, codigo, nombre, unidad)
    else:
        nueva = _ajuste_agregada(servicio, _cambios(servicio)[codigo], nombre, unidad)
    nueva = nueva.model_copy(update={"autor": autor, "actualizado_en": ahora_iso()})
    if _vuelve_al_original(servicio, nueva):  # deshacer: sin marca de «corregido por…»
        if codigo in _cambios(servicio):
            servicio.catalogo.borrar(codigo)
    else:
        servicio.catalogo.guardar([nueva])
    _evento(servicio, "actualizar_partida", codigo, _vista(vigente), _vista(nueva), autor)
    return partida(servicio, codigo)


def borrar(servicio: Servicio, codigo: str, autor: str) -> Json:
    codigo = codigo.strip().upper()
    if codigo in servicio.recursos_base_catalogo:
        raise PartidaBase(f"{codigo} es del catálogo base: no se puede borrar.")
    previa = _cambios(servicio).get(codigo)
    if previa is None:
        raise NoEncontrado(f"No existe la partida agregada {codigo}")
    u = usos(servicio, codigo)
    if en_uso(u):
        raise PartidaEnUso(f"{codigo} se usa en el estudio: no se puede borrar.", u)
    sinonimos = [t for t, c in servicio.repo.sinonimos_aprendidos().items() if c == codigo]
    servicio.catalogo.borrar(codigo)
    if sinonimos:  # sin la partida, sus sinónimos aprendidos no llevan a ninguna parte
        servicio.repo.olvidar_sinonimos(sinonimos)
    _evento(servicio, "borrar_partida", codigo, _vista(previa), None, autor)
    return {"ok": True, "codigo": codigo, "sinonimos_borrados": len(sinonimos)}
