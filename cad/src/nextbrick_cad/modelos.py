"""Modelos de datos del motor. Solo estructuras: la lectura de archivos vive en `datos.py`.

Convenciones (ESQUEMAS.md): metros, sistema local con x al este e y al norte, polígonos
antihorarios sin repetir el primer punto. `None` significa «sin dato», nunca cero.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

Punto = tuple[float, float]

ESTADOS = ("cumple", "no_cumple", "sin_dato", "requiere_complemento", "por_confirmar")
GRUPOS = ("plan_regulador", "aprobacion_vit")
VEREDICTOS = ("cabe", "cabe_con_complementos", "cabe_sujeto_a_confirmacion", "no_cabe", "faltan_datos")
REGIMENES = ("general", "art_6_2_9")  # «ambos» corre los dos
POR_CONFIRMAR_DOM = "a confirmar con la Dirección de Obras Municipales"


@dataclass(frozen=True)
class Fuente:
    texto: str | None = None
    url: str | None = None

    def a_dict(self) -> dict[str, Any]:
        return {"texto": self.texto, "url": self.url}

    def unir(self, otra: "Fuente | None") -> "Fuente":
        """Cita compuesta: textos unidos con «·», se queda con la primera URL disponible."""
        if otra is None or otra == self:
            return self
        textos = [t for t in (self.texto, otra.texto) if t]
        return Fuente(" · ".join(textos) or None, self.url or otra.url)


# --------------------------------------------------------------------------- VIT


@dataclass
class Aprobacion:
    zonas_termicas: list[str] | None = None
    zona_sismica: int | list[int] | None = None  # int = aprobada hasta esa zona; lista = esas zonas
    suelo_tipo: str | list[str] | None = None  # letra = aprobada hasta ese tipo NCh433; lista = esos tipos
    cobertura_regiones: list[str] | None = None
    fundacion_tipo: str | None = None
    pisos_max: int | None = None  # extensión opcional: tope de pisos de la aprobación


@dataclass
class Vit:
    id: str
    nombre: str | None
    huella: list[Punto]
    con_vano: list[bool | None]  # por arista de la huella: huella[i] → huella[i+1]
    frente_arista: int
    pisos: int | None
    altura_piso_m: float | None
    altura_total_m: float | None
    unidades: int | None
    sup_edificada_total_m2: float | None
    habitantes_por_unidad: float | None
    aprobacion: Aprobacion = field(default_factory=Aprobacion)
    fabricante: str | None = None
    programa: str | None = None
    codigo_aprobacion: str | None = None
    sup_unidad_m2: float | None = None
    sistema_constructivo: str | None = None
    fuentes: list[Fuente] = field(default_factory=list)
    observaciones: list[str] = field(default_factory=list)
    ficticio: bool = False
    nota_ficticio: str | None = None
    crudo: dict[str, Any] = field(default_factory=dict)

    @property
    def fuente(self) -> Fuente | None:
        return self.fuentes[0] if self.fuentes else None


# --------------------------------------------------------------------------- Lote


@dataclass
class Sanitario:
    agua_potable_red: bool | None = None
    alcantarillado_red: bool | None = None
    distancia_red_m: float | None = None
    ficticio: bool = False


@dataclass
class Lote:
    id: str
    nombre: str | None
    poligono: list[Punto]
    frente_arista: int
    comuna: str | None = None
    region_codigo: str | None = None
    zona: str | None = None
    centro: tuple[float, float] | None = None  # (lon, lat)
    ancho_calle_m: float | None = None
    suelo_tipo: str | None = None
    suelo_ficticio: bool = False
    sanitario: Sanitario = field(default_factory=Sanitario)
    pendiente_pct: float | None = None
    altitud_m: float | None = None  # resuelve la zona térmica en comunas que dependen de la altitud
    # Lote esquina: aristas que dan a una calle (incluye `frente_arista`, el frente principal) y el
    # ancho de cada calle (None = el de `ancho_calle_m`). Vacío = un solo frente.
    frentes_aristas: tuple[int, ...] = ()
    anchos_calle: dict[int, float | None] = field(default_factory=dict)
    esquina: bool = False
    ficticio: bool = False
    nota_ficticio: str | None = None
    observaciones: list[str] = field(default_factory=list)
    crudo: dict[str, Any] = field(default_factory=dict)


# --------------------------------------------------------------------------- Zona


@dataclass(frozen=True)
class Regla:
    """Distanciamiento o rasante de la zona: `tipo` «oguc» (remite a la OGUC) o «valor» (fija uno propio)."""

    tipo: str
    metros: float | None = None
    grados: float | None = None


@dataclass
class Zona:
    comuna: str | None
    zona: str | None
    region_codigo: str | None = None
    nombre: str | None = None
    usos_permitidos_txt: str | None = None
    usos_prohibidos_txt: str | None = None
    vivienda_permitida: bool | None = None
    sdpm_m2: float | None = None
    cos: float | None = None
    cc: float | None = None
    altura_max_m: float | None = None
    altura_max_pisos: float | None = None
    antejardin_m: float | None = None
    distanciamiento: Regla | None = None
    rasante: Regla | None = None
    agrupamiento: str | None = None
    densidad_hab_ha: float | None = None
    fuente: Fuente | None = None
    observaciones: list[str] = field(default_factory=list)
    crudo: dict[str, Any] = field(default_factory=dict)

    def a_dict(self) -> dict[str, Any]:
        def regla(r: Regla | None):
            if r is None:
                return None
            d: dict[str, Any] = {"tipo": r.tipo}
            if r.metros is not None:
                d["metros"] = r.metros
            if r.grados is not None:
                d["grados"] = r.grados
            return d

        return {
            "comuna": self.comuna, "region_codigo": self.region_codigo, "zona": self.zona,
            "nombre": self.nombre, "usos_permitidos_txt": self.usos_permitidos_txt,
            "usos_prohibidos_txt": self.usos_prohibidos_txt,
            "vivienda_permitida": self.vivienda_permitida, "sdpm_m2": self.sdpm_m2,
            "cos": self.cos, "cc": self.cc, "altura_max_m": self.altura_max_m,
            "altura_max_pisos": self.altura_max_pisos, "antejardin_m": self.antejardin_m,
            "distanciamiento": regla(self.distanciamiento), "rasante": regla(self.rasante),
            "agrupamiento": self.agrupamiento, "densidad_hab_ha": self.densidad_hab_ha,
            "fuente": self.fuente.a_dict() if self.fuente else None,
            "observaciones": list(self.observaciones),
        }


# --------------------------------------------------------------------------- Normativa


@dataclass(frozen=True)
class TramoDistanciamiento:
    """Una fila de la tabla del art. 2.6.3: altura en (desde_m, hasta_m]."""

    desde_m: float
    hasta_m: float | None  # None = sin tope
    con_vano_m: float
    sin_vano_m: float


@dataclass(frozen=True)
class ReglaAdosamiento:
    """Cuánto puede ir pegado al deslinde un muro sin ventanas: largo (% del deslinde) y alto."""

    pct_max_deslinde: float
    altura_max_m: float | None = None  # tope único (art. 2.6.2: 3,5 m)
    altura_max_m_por_pisos: dict[int, float] | None = None  # art. 6.2.9: {1: 3.5, 2: 6.0, 3: 9.0} (3 = 3 o más)
    articulo: str | None = None
    fuente: Fuente | None = None

    def altura_permitida(self, pisos: int | None) -> float | None:
        if self.altura_max_m_por_pisos:
            if pisos is None:
                return None
            claves = sorted(self.altura_max_m_por_pisos)
            k = min(max(pisos, claves[0]), claves[-1])  # la última fila vale para «o más pisos»
            return self.altura_max_m_por_pisos.get(k)
        return self.altura_max_m


@dataclass(frozen=True)
class BandaUnidades:
    """Art. 6.2.9: viviendas máximas según la superficie del predio. `unidades_max` None = el artículo no lo dice."""

    desde_m2: float
    hasta_m2: float | None
    incluye_hasta: bool
    unidades_max: int | None
    nota: str | None = None

    def contiene(self, superficie: float) -> bool:
        if superficie < self.desde_m2 - 1e-9:
            return False
        if self.hasta_m2 is None:
            return True
        return superficie <= self.hasta_m2 + 1e-9 if self.incluye_hasta else superficie < self.hasta_m2 - 1e-9


@dataclass(frozen=True)
class CondicionRegimen:
    id: str
    texto: str
    verificable: str  # "motor" | "por_confirmar"


@dataclass
class Regimen629:
    """Valores del art. 6.2.9 OGUC (condominios de densificación predial) leídos de oguc.json."""

    superficie_predio_min_m2: float
    unidades_max_por_superficie: list[BandaUnidades]
    pisos_max_hasta_4_unidades: int
    adosamiento: ReglaAdosamiento
    distanciamiento_con_vano_m: float
    distanciamiento_sin_vano_m: float
    distanciamiento_solo_vecinos: bool
    antejardin_min_m: float
    patio_min_m2: float
    no_aplican_del_plan: list[str]
    condiciones: list[CondicionRegimen]
    rasantes: str | None = None
    fuente: Fuente | None = None
    version_norma: str | None = None
    # Con más de 4 viviendas (programas de densificación del Minvu): tope de unidades, densidad neta,
    # pisos y patio por tramo de viviendas. `origen_valores` dice de dónde salió cada número.
    unidades_max_total: int = 12
    densidad_neta_max_viv_ha: float = 220.0
    pisos_max_hasta_12_unidades: int = 5
    patio_min_m2_por_unidades: tuple[tuple[int, int, float], ...] = ((1, 4, 36.0), (5, 8, 60.0), (9, 12, 90.0))
    adosamiento_distancia_max_m: float | None = 0.5  # N° 4: hasta 4 unidades, el muro puede quedar a ≤ 0,5 m
    unidades_max_nuevas: int = 4  # inciso primero: hasta 4 viviendas nuevas por predio (3 si queda una existente)
    origen_valores: dict[str, str] = field(default_factory=dict)

    def patio_min_para(self, unidades: int | None) -> float:
        if unidades is None:
            return self.patio_min_m2
        for desde, hasta, m2 in self.patio_min_m2_por_unidades:
            if desde <= unidades <= hasta:
                return m2
        return self.patio_min_m2_por_unidades[-1][2]


@dataclass(frozen=True)
class ComunaTermica:
    comuna: str
    region_codigo: str | None
    zona: str | None  # None = depende de algo (altitud, meridiano): ver posibles_zonas y regla
    posibles_zonas: list[str] | None = None
    regla: str | None = None
    por_altitud: tuple[tuple[str, str, float], ...] | None = None  # ((zona, "<"|"≥", msnm), ...) si la regla es de altitud
    fuente: Fuente | None = None


@dataclass(frozen=True)
class ComunaSismica:
    comuna: str
    region_codigo: str | None
    zona_sismica: int | None
    posibles_zonas: list[int] | None = None
    origen: str | None = None
    fuente: Fuente | None = None


@dataclass
class Normativa:
    tramos_distanciamiento: list[TramoDistanciamiento] = field(default_factory=list)
    fuente_distanciamiento: Fuente | None = None
    rasante_por_region: dict[str, float] = field(default_factory=dict)
    fuente_rasante: Fuente | None = None
    adosamiento: ReglaAdosamiento | None = None  # art. 2.6.2 (régimen general)
    habitantes_por_vivienda: float | None = None
    superficie_densidad: str = "bruta"  # "bruta" | "neta"
    franja_bruta_max_m: float | None = None  # tope del ancho de la franja de calle que suma la superficie bruta
    fuente_densidad: Fuente | None = None
    definiciones: dict[str, str] = field(default_factory=dict)
    termicas: dict[str, ComunaTermica] = field(default_factory=dict)  # comuna normalizada → fila
    fuente_termica: Fuente | None = None
    sismicas: dict[str, ComunaSismica] = field(default_factory=dict)
    fuente_sismica: Fuente | None = None
    tipos_suelo: list[str] = field(default_factory=lambda: list("ABCDEF"))
    regimen_6_2_9: Regimen629 | None = None
    version_oguc: str | None = None
    # Art. 2.6.3: solo en estas regiones el plan puede pedir menos que las tablas de la OGUC
    # (distanciamientos y rasantes); en las demás manda lo más exigente entre plan y OGUC.
    regiones_plan_menos_exigente: tuple[str, ...] = ("15", "01", "02", "11", "12")
    origen_regiones_excepcion: str = "fijo en el código (OGUC art. 2.6.3)"
    avisos: list[str] = field(default_factory=list)


# --------------------------------------------------------------------------- Handoff (pasos 01–06)


@dataclass(frozen=True)
class Precio:
    codigo_nb: str
    region: str | None
    unidad: str | None
    uf_por_unidad: float | None
    n_registros: int | None = None
    historia_insuficiente: bool = False
    fuentes: tuple[str, ...] = ()
    fecha: str | None = None
    ficticio: bool = False  # precio de ejemplo, no una cotización real


@dataclass
class Handoff:
    licitacion: dict[str, Any] = field(default_factory=dict)
    proyecto_tipo: dict[str, Any] = field(default_factory=dict)
    uf_del_dia: dict[str, Any] | None = None
    precios: list[Precio] = field(default_factory=list)
    pesos_mandante: dict[str, float] | None = None
    ruta: str | None = None
    ficticio: bool = False  # todo el archivo es de ejemplo
    origen: str = "archivo"  # "archivo", "url" o "estudio" (módulo de los pasos 01–06 en el mismo proceso)
    codigos_de_respaldo: tuple[str, ...] = ()  # códigos sin precio en el estudio, tomados del archivo de ejemplo


# --------------------------------------------------------------------------- Resultados


@dataclass
class Chequeo:
    id: str
    grupo: str
    titulo: str
    frase: str
    estado: str
    valor: float | str | None = None
    limite: float | str | None = None
    unidad: str | None = None
    fuente: Fuente | None = None
    geometria_falla: dict[str, Any] | None = None  # GeoJSON (Polygon/MultiPolygon/LineString) en metros locales
    ficha: str | None = None  # ficha de complemento que gatilla, si aplica
    detalle: dict[str, Any] | None = None

    def a_dict(self) -> dict[str, Any]:
        d = {
            "id": self.id, "grupo": self.grupo, "titulo": self.titulo, "frase": self.frase,
            "valor": self.valor, "limite": self.limite, "unidad": self.unidad, "estado": self.estado,
            "fuente": self.fuente.a_dict() if self.fuente else None,
            "geometria_falla": self.geometria_falla,
        }
        if self.ficha:
            d["ficha"] = self.ficha
        if self.detalle:
            d["detalle"] = self.detalle
        return d


def veredicto(chequeos: list[Chequeo], condiciones: list[Chequeo] | None = None) -> str:
    """Regla de ESQUEMAS.md, con las condiciones del régimen (art. 6.2.9) contadas como chequeos:
    algún no_cumple → no_cabe; si no, algún por_confirmar → cabe_sujeto_a_confirmacion; si no,
    algún requiere_complemento → cabe_con_complementos; si no, sin_dato en plan regulador →
    faltan_datos; si no, cabe."""
    todos = list(chequeos) + list(condiciones or [])
    estados = [c.estado for c in todos]
    if "no_cumple" in estados:
        return "no_cabe"
    if "por_confirmar" in estados:
        return "cabe_sujeto_a_confirmacion"
    if "requiere_complemento" in estados:
        return "cabe_con_complementos"
    if any(falta_dato(c) for c in todos):
        return "faltan_datos"
    return "cabe"


# Chequeos de la aprobación de la VIT que dependen del lote: si no se saben, no se puede decir «cabe».
# (La región aprobada, si la aprobación no la publica, queda como nota: no depende del lote.)
APROBACION_DEPENDE_DEL_LOTE = ("zona_termica", "zona_sismica", "suelo", "sanitario")


def falta_dato(c: Chequeo) -> bool:
    """¿Este «sin dato» impide decir «cabe»? Los del plan regulador y los de la aprobación que dependen del lote."""
    return c.estado == "sin_dato" and (c.grupo == "plan_regulador" or c.id in APROBACION_DEPENDE_DEL_LOTE)
