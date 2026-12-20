"""Rutas y configuración. Los umbrales viven en `estudio/datos/config.json`, no en el código."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict

RAIZ_ESTUDIO = Path(__file__).resolve().parents[2]
DATOS = Path(os.environ.get("NEXTBRICK_ESTUDIO_DATOS", RAIZ_ESTUDIO / "datos"))
DEMO = RAIZ_ESTUDIO / "demo"
LICITACION_DEMO = DEMO / "mirador-sanitarias"  # la principal (la usa también la extensión CAD)
# Todas las licitaciones demo que procesa la API, en el orden del listado.
LICITACIONES_DEMO = (LICITACION_DEMO, DEMO / "alto-maule-electricas")
# Las que procesa PRODUCCIÓN (`api.ServicioDemo`): ninguna. Las demo ficticias (Mirador y Alto
# Maule) quedan en el repo para los tests y la extensión CAD, pero no se muestran: la demo parte
# de las obras base (`ejemplos/obras-base/`), que se siembran solas.
LICITACIONES_PRODUCCION: tuple[Path, ...] = ()


class UFRespaldo(BaseModel):
    model_config = ConfigDict(frozen=True)

    valor_clp: float
    fecha: str
    fuente: str
    ficticio: bool = True


class ConfigUF(BaseModel):
    model_config = ConfigDict(frozen=True)

    url: str
    timeout_s: float
    respaldo: UFRespaldo


class ConfigCatalogo(BaseModel):
    """Catálogo administrable (`catalogo`): unidades aceptadas y abreviatura de cada
    especialidad para generar códigos (`NB-<ESP>-<MAT>-<NNN>`)."""

    model_config = ConfigDict(frozen=True)

    unidades_validas: tuple[str, ...] = ("m", "m2", "m3", "ml", "un", "gl", "kg")
    abreviaturas_especialidad: dict[str, str] = {}


class UmbralesCondiciones(BaseModel):
    """Cuándo una condición comercial se vuelve hallazgo (ver `condiciones_hallazgos`)."""

    model_config = ConfigDict(frozen=True)

    validez_minima_dias: int = 15  # validez menor que esto: `validez_corta`
    anticipo_maximo_pct: float = 20  # anticipo mayor que esto: `anticipo_alto`


class ConfigIntegral(BaseModel):
    """Pesos del preset `integral` (criterio `condiciones`, ver `criterio_integral`). Las
    penalizaciones son fracciones del indicador (0,3 = 30 puntos de 100). Documentado en
    `criterio_integral.nota` de `config.json`."""

    model_config = ConfigDict(frozen=True)

    nota: str = ""
    validez_corta: float = 0.3
    anticipo_alto: float = 0.2
    plazo_por_pct: float = 0.01
    plazo_tope: float = 0.3
    exclusion_factor: float = 3.0
    exclusion_minima: float = 0.05
    exclusion_sin_valor: float = 0.15
    retencion_minima_pct: float = 5.0
    retencion_baja: float = 0.1
    garantia_minima_pct: float = 5.0
    garantia_baja: float = 0.1
    baja_temeraria_pct: float = 15.0
    baja_temeraria_por_pct: float = 0.05
    sobre_presupuesto_pct: float = 15.0
    impacto_alto: float = 0.2
    impacto_medio: float = 0.1


class Config(BaseModel):
    """Umbrales y pesos. Inmutable: para probar otro umbral se crea una copia con `model_copy`."""

    model_config = ConfigDict(frozen=True)

    umbral_cantidad_pct: float
    umbral_precio_pct: float
    min_ofertas_para_comparar: int
    min_registros_historia: int
    confianza_minima_codigo: float
    tolerancia_total_pct: float
    modelo: str
    uf: ConfigUF
    ppc_referencia: float
    penalizacion_precio: float
    indicadores: dict[str, str]
    criterios: dict[str, dict[str, float]]
    presets: dict[str, dict[str, float]]
    # criterio -> indicador que lo puntúa SOLO para el oferente sin ningún dato del criterio
    # (Lota: sin PPC, aumentos ni F30-1, pero con adjudicaciones públicas readjudicadas o no).
    # No toca a quien tiene dato: su puntaje y su orden quedan iguales.
    respaldos: dict[str, str] = {}
    nota_pilares: str
    # Partida con TODOS los oferentes sobre el P.U. estimado por más de esto -> alerta de
    # presupuesto bajo (`presupuesto.alertas_presupuesto`).
    umbral_presupuesto_pct: float = 10.0
    catalogo: ConfigCatalogo = ConfigCatalogo()
    condiciones: UmbralesCondiciones = UmbralesCondiciones()
    criterio_integral: ConfigIntegral = ConfigIntegral()


def leer_json(ruta: Path) -> Any:
    with ruta.open(encoding="utf-8") as f:
        return json.load(f)


def cargar_config(ruta: Path | None = None) -> Config:
    return Config.model_validate(leer_json(ruta or DATOS / "config.json"))
