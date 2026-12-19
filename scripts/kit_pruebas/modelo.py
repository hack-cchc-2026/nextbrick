"""Estructuras del kit: una oferta (cómo está escrita y qué debería provocar) y una licitación."""

from __future__ import annotations

from dataclasses import dataclass, field

from kit_pruebas.partidas import Partida

Hallazgo = tuple[str, str | None]  # (tipo, código o None)


@dataclass(frozen=True)
class Oferta:
    clave: str
    archivo: str
    oferente: str
    rut: str
    contacto: str
    formato: str                      # ver `planillas.FORMATOS`
    que_tiene: str                    # para el LEEME: qué trae el archivo
    moneda: str = "CLP"               # CLP | UF
    iva: str = "neto"                 # neto | incluido | no_declarado
    nivel: float = 1.0                # factor de precio de toda la oferta
    precio: dict[str, float] = field(default_factory=dict)     # código -> factor
    cantidad: dict[str, float] = field(default_factory=dict)   # código -> cantidad escrita
    omite: tuple[str, ...] = ()
    estilo: str = "oficial"           # oficial (nombre del catálogo) | sinonimo
    textos: dict[str, str] = field(default_factory=dict)       # código -> texto no registrado
    unidades: dict[str, str] = field(default_factory=dict)     # unidad escrita -> otra
    globales: tuple[str, ...] = ()    # códigos escritos como «gl 1» sin desglose
    extra: tuple[tuple[str, str, float, float], ...] = ()      # (texto, unidad, cant, P.U. UF)
    error_suma: bool = False
    recargos: tuple[float, float] | None = None                # (GG, utilidades) sobre directo
    notas: tuple[str, ...] = ()
    espera: tuple[Hallazgo, ...] = ()
    avisos: tuple[str, ...] = ()      # trozos de texto que deben salir en avisos_lectura
    por_correo: bool = False


@dataclass(frozen=True)
class Licitacion:
    clave: str
    nombre: str
    obra: str
    region: str
    especialidad: str
    nivel: str                        # simple | media | compleja
    partidas: tuple[Partida, ...]
    ofertas: tuple[Oferta, ...]
    precio_comun: dict[str, float] = field(default_factory=dict)  # aplica a todas las ofertas
    alertas_presupuesto: tuple[str, ...] = ()  # códigos donde todos quedan sobre el presupuesto
