"""Contratos de datos de los pasos 01–06.

Convenciones compartidas con `cad/ESQUEMAS.md`: claves en español snake_case,
`None` significa «sin dato» (nunca cero), toda cifra lleva fuente y lo ficticio se marca.
Todos los modelos son inmutables: cada paso devuelve objetos nuevos.
"""

from __future__ import annotations

from collections.abc import Iterable
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, model_validator

from nextbrick_estudio.nombre_corto import nombre_corto

UNIDADES = ("m", "m2", "m3", "un", "kg", "gl")


class Inmutable(BaseModel):
    model_config = ConfigDict(frozen=True)


class Fuente(Inmutable):
    texto: str
    url: str | None = None


class Origen(Inmutable):
    """Dónde está el dato: archivo, hoja (None en CSV) y fila (1 = primera fila del archivo)."""

    archivo: str
    hoja: str | None = None
    fila: int | None = None


class TipoLinea(StrEnum):
    PARTIDA = "partida"
    SUBTOTAL = "subtotal"
    RECARGO = "recargo"
    GLOBAL = "global"


class LineaCruda(Inmutable):
    """Paso 02: una fila de la cotización tal como venía."""

    descripcion: str
    unidad: str | None
    cantidad: float | None
    pu: float | None
    total: float | None
    tipo: TipoLinea
    origen: Origen
    codigo_declarado: str | None = None
    # Número de ítem que trae la fila («Ítem», «N°»): no es un código Brickies; solo sirve para
    # emparejar la oferta con el itemizado de una licitación sin catálogo (`emparejar_local`).
    item: str | None = None


class Metodo(StrEnum):
    DICCIONARIO = "diccionario"
    MODELO = "modelo"
    MODELO_ACOTADO = "modelo_acotado"  # el modelo da la familia; la sugerencia local, la medida
    SUGERENCIA_LOCAL = "sugerencia_local"  # sin modelo (o sin propuesta): texto más parecido
    PERSONA = "persona"
    SIN_CODIGO = "sin_codigo"
    # Licitación creada sin catálogo (`emparejar_local`): la partida del itemizado recibe un
    # código local de la licitación y la línea de la oferta se empareja con ella.
    CATALOGO_LOCAL = "catalogo_local"
    EMPAREJADA = "emparejada"


class Emparejamiento(Inmutable):
    """Evidencia de por qué una línea de la oferta quedó con el código local de una partida del
    itemizado: por número de ítem igual o por parecido de la descripción (0 a 1)."""

    via: Literal["item", "descripcion"]
    parecido: float
    fila_itemizado: int | None
    texto_itemizado: str
    item: str | None = None


class Linea(Inmutable):
    """Paso 03: línea con código NextBrick. `dudosa` = la resuelve una persona."""

    cruda: LineaCruda
    codigo: str | None
    unidad: str | None
    confianza: float
    metodo: Metodo
    dudosa: bool
    emparejada: Emparejamiento | None = None  # solo líneas de oferta con código local

    @property
    def comparable(self) -> bool:
        return self.codigo is not None and not self.dudosa


class Recepcion(Inmutable):
    """Paso 01: el evento de llegada de una cotización."""

    licitacion_id: str
    oferente: str
    rut: str
    corto: str  # igual a `oferente` (subidas, correos, respaldos viejos): se deriva el corto
    archivo: str
    hash: str
    recibido_en: str

    @model_validator(mode="after")
    def _corto_derivado(self) -> Recepcion:
        if self.corto.strip() and self.corto != self.oferente:
            return self
        object.__setattr__(self, "corto", nombre_corto(self.oferente))  # aún en construcción
        return self


class Dato(Inmutable):
    """Una condición comercial leída: el valor, el texto de donde salió y su celda o página."""

    valor: bool | int | float | str
    texto: str
    origen: Origen


class Nota(Inmutable):
    """Texto libre de la cotización (celda de notas u observaciones, o línea del PDF)."""

    texto: str
    origen: Origen


InterpretadoPor = Literal["codigo", "modelo", "texto"]


class Exclusion(Inmutable):
    """Algo que el oferente deja fuera («no incluye…», «excluye…», «por cuenta del mandante…»).
    `codigos`: partidas del catálogo NextBrick que calzan con el texto (puede no haber)."""

    texto: str
    codigos: tuple[str, ...] = ()
    origen: Origen
    interpretado_por: Literal["codigo", "modelo"] = "codigo"


class Condiciones(Inmutable):
    """Condiciones comerciales de una cotización. `None` = la cotización no lo dice.

    Los números (plazo, validez, porcentajes) los saca solo el código. `exclusiones_texto` es la
    prosa que el código no supo interpretar; `interpretado_por` dice quién la leyó: «codigo»
    (no hubo prosa pendiente), «modelo» o «texto» (quedó cruda: sin modelo o el modelo falló)."""

    plazo_dias: Dato | None = None
    validez_dias: Dato | None = None
    validez_hasta: Dato | None = None
    forma_pago: Dato | None = None
    anticipo_pct: Dato | None = None
    retencion_pct: Dato | None = None
    garantia_pct: Dato | None = None
    reajuste: Dato | None = None
    iva_incluido: Dato | None = None
    exclusiones: tuple[Exclusion, ...] = ()
    exclusiones_texto: tuple[Nota, ...] = ()
    interpretado_por: InterpretadoPor | None = None


class ValorUF(Inmutable):
    fecha: str
    valor_clp: float
    fuente: Fuente
    ficticio: bool


Moneda = Literal["CLP", "UF"]  # las que una persona puede fijar al corregir la lectura
# Las que se pueden leer: «USD» se detecta pero no se convierte (no hay tipo de cambio en el repo):
# la cotización queda fuera de la comparación y del ranking, con un hallazgo `iva_o_moneda`.
MonedaLeida = Literal["CLP", "UF", "USD"]
EstadoIVA = Literal["incluido", "neto", "exento", "desconocido"]


class NormalizacionMoneda(Inmutable):
    """Moneda e IVA con que vino la cotización y lo que se hizo para llevarla a neto en CLP.

    Las líneas, el neto y el total declarado de la `Cotizacion` ya están normalizados;
    `neto_original` es el neto tal como venía (en su moneda y con su IVA).
    `factor_aplicado` multiplica las partidas: UF usada × (1 / 1,19 si traía IVA)."""

    moneda_original: MonedaLeida = "CLP"
    iva_original: EstadoIVA = "desconocido"
    factor_aplicado: float = 1.0
    uf_usada: ValorUF | None = None
    neto_original: float | None = None
    evidencias: tuple[Fuente, ...] = ()
    aviso: str | None = None
    manual: bool = False


class Cotizacion(Inmutable):
    recepcion: Recepcion
    lineas: tuple[Linea, ...]
    total_declarado: float | None
    neto_ofertado: float
    avisos_lectura: tuple[str, ...] = ()
    condiciones: Condiciones | None = None  # None: no se leyeron (cotizaciones guardadas antes)
    normalizacion: NormalizacionMoneda | None = None  # None: guardada antes de normalizar
    # Partidas con P.U. simbólico ($1 o $0): «no oferta esta línea» (ver `no_oferta`). No suman
    # al neto ni cuentan como cotizadas; el paso 04 las ve como omisión y cita su fila.
    no_ofertadas: tuple[Linea, ...] = ()

    @property
    def oferente(self) -> str:
        return self.recepcion.oferente

    @property
    def en_moneda_extranjera(self) -> bool:
        """Vino en dólares: no se compara ni entra al ranking (no se convierte)."""
        return self.normalizacion is not None and self.normalizacion.moneda_original == "USD"


class Licitacion(Inmutable):
    id: str
    nombre: str
    obra: str
    region: str
    comuna: str
    ficticio: bool = True
    especialidad: str | None = None  # mismo texto libre que guarda `POST /licitaciones`
    plazo_dias: int | None = None  # plazo de ejecución que pide el estudio (si lo fija)
    adjudicacion_probable: str | None = None  # fecha ISO en que se espera adjudicar


OrigenDato = Literal["demo", "cargado", "mixto"]


def origen_dato(ficticios: Iterable[bool]) -> OrigenDato:
    """«demo» si todo es sintético, «cargado» si nada lo es (empresa o cierres), si no «mixto»."""
    marcas = set(ficticios)
    if marcas == {True}:
        return "demo"
    return "cargado" if marcas <= {False} else "mixto"


class RegistroPrecio(Inmutable):
    """Un precio ya pagado (verdad 2), en UF de la fecha del contrato."""

    codigo: str
    region: str
    fecha: str
    precio_uf: float
    unidad: str
    obra: str
    fuente: str
    ficticio: bool


class TipoAlerta(StrEnum):
    IVA_O_MONEDA = "iva_o_moneda"
    CODIGO_DUDOSO = "codigo_dudoso"
    CANTIDAD_BAJA = "cantidad_baja"
    CANTIDAD_ALTA = "cantidad_alta"
    OMISION = "omision"
    GLOBAL = "global_sin_desglose"
    PRECIO = "precio_fuera_de_rango"
    EXCLUSION = "exclusion"  # condiciones comerciales (ver `condiciones_hallazgos`)
    VALIDEZ_CORTA = "validez_corta"
    ANTICIPO_ALTO = "anticipo_alto"
    PLAZO_MAYOR = "plazo_mayor"


class CantidadOferente(Inmutable):
    """Cantidad de un oferente en un código. `omitio`: no cotizó la partida (cantidad 0)."""

    oferente: str
    cantidad: float
    omitio: bool = False


class Alerta(Inmutable):
    """Pasos 03 y 04: lo que no calza. Ninguna alerta sin fuente.

    `ajuste_clp` es lo que la alerta suma (o resta) al precio ajustado; `diferencia_clp`
    es su magnitud, como la muestra el front.
    """

    id: str = ""
    paso: str
    tipo: TipoAlerta
    codigo: str | None
    oferente: str
    valor: float | None
    referencia: float | None
    delta_pct: float | None
    unidad: str | None
    origen: Origen
    fuentes: tuple[Fuente, ...]
    pilar: str | None = None
    comparacion: tuple[CantidadOferente, ...] | None = None
    ajuste_clp: float = 0.0
    diferencia_clp: float | None = None
    pu_ofertado: float | None = None
    pu_historico_mediana: float | None = None
    contratos_referencia: tuple[str, ...] | None = None
    texto_original: str | None = None
    confianza: float | None = None
    origen_dato: OrigenDato | None = None  # precio fuera de rango: de dónde viene la historia
    normalizacion: NormalizacionMoneda | None = None  # solo en `iva_o_moneda`
    motivo: str | None = None  # `iva_o_moneda`: normalizada | sospecha_iva
    pu_mediana_oferentes: float | None = None  # precio fuera de rango contra los otros oferentes


class PrecioUF(Inmutable):
    """Contrato con la extensión de Vicente (`precios_uf`)."""

    codigo_nb: str
    region: str
    unidad: str
    uf_por_unidad: float | None
    n_registros: int | None  # None: valor de tabla, no una mediana de registros
    historia_insuficiente: bool
    fuentes: tuple[Fuente, ...]
    fecha: str | None = None  # del registro más reciente o de la tabla de origen
    ficticio: bool = False  # True si el precio sale de datos sintéticos de la demo
    nota: str | None = None


class CNC(Inmutable):
    causa: str
    semanas: int


class Contrato(Inmutable):
    """Contrato con el proveedor. `solo_adjudicacion`: la fila solo dice que se le adjudicó
    (datos públicos de Mercado Público), sin aumento ni atraso conocidos: no cuenta para esos
    indicadores. `readjudicada`: el mandante la readjudicó después a otro proveedor (Mercado
    Público la publica como licitación aparte con sufijo R1); el motivo no se conoce."""

    obra: str
    aumento_pct: float
    atraso_dias: int
    partidas_con_aumento: tuple[str, ...] = ()
    readjudicada: bool | None = None
    solo_adjudicacion: bool = False

    @property
    def ejecutado(self) -> bool:
        return not self.solo_adjudicacion


class Indicador(Inmutable):
    """Un dato de la ficha llevado a puntaje 0–1. `puntaje` None = sin dato (no es cero)."""

    clave: str
    pilar: str
    puntaje: float | None
    explicacion: str
    fuente: Fuente | None


class FichaProveedor(Inmutable):
    """Paso 05: memoria del agente sobre el oferente (indicadores Last Planner)."""

    rut: str
    oferente: str
    corto: str
    sin_historia: bool
    ficticio: bool
    ppc: float | None
    semanas_registradas: int | None
    cnc: tuple[CNC, ...]
    contratos: tuple[Contrato, ...]
    indicadores: tuple[Indicador, ...]
    fuente_contratos: Fuente | None
    origen_dato: OrigenDato = "demo"


class Resultado(Inmutable):
    """Salida de los pasos 01–05; el paso 06 se calcula a pedido con el preset del mandante."""

    licitacion: Licitacion
    cotizaciones: tuple[Cotizacion, ...]
    itemizado: tuple[Linea, ...]
    alertas: tuple[Alerta, ...]
    fichas: tuple[FichaProveedor, ...]
    precios_uf: tuple[PrecioUF, ...]
    uf: ValorUF
    nombres_partidas: dict[str, str]
