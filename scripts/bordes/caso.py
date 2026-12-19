"""Cómo se escribe un caso en `casos.json` (lo lee `corredor.py`).

Un caso tiene pasos; cada paso es una llamada a la API y trae su `esperado`. Si `base` es
verdadero, el corredor crea antes la licitación base (itemizado, presupuesto e invitados de
`bordes/base/`). Claves de `esperado` (todas opcionales; ver `corredor.revisar_paso`):
  status, detalle_contiene, partidas_leidas, avisos_contiene, rut_valido, version,
  estado_correo, adjuntos_cargados, duplicado, partidas_dudosas_min, ignoradas,
  hallazgos_tipo, hallazgos_tipo_alguno, hallazgo_en, sin_hallazgos_tipo, omisiones_min,
  sin_hallazgos_otros (ningún otro oferente con ese tipo), cotizaciones, version_vigente,
  neto_clp, max_s, rapido (si el test lo corre).
"""

from __future__ import annotations

from typing import Any

from bordes.base import OFERENTE

Json = dict[str, Any]


def caso(id_: str, grupo: str, titulo: str, deberia: str, pasos: list[Json],
         base: bool = True, rapido: bool = True, nota: str | None = None) -> Json:
    return {"id": id_, "grupo": grupo, "titulo": titulo, "deberia": deberia, "base": base,
            "rapido": rapido, "nota": nota, "pasos": pasos}


def subir(archivo: str | None = None, esperado: Json | None = None,
          oferente: str | None = OFERENTE.nombre, rut: str | None = OFERENTE.rut,
          generar: Json | None = None) -> Json:
    return {"accion": "subir", "archivo": archivo, "generar": generar, "oferente": oferente,
            "rut": rut, "esperado": esperado or {}}


def correo(archivo: str | None = None, esperado: Json | None = None,
           generar: Json | None = None) -> Json:
    return {"accion": "correo", "archivo": archivo, "generar": generar,
            "esperado": esperado or {}}


def crear(itemizado: str, esperado: Json | None = None, region: str = "13",
          nombre: str = "Licitación borde (ficticia)") -> Json:
    return {"accion": "crear_licitacion", "itemizado": itemizado, "region": region,
            "nombre": nombre, "esperado": esperado or {}}


def presupuesto(archivo: str, esperado: Json | None = None) -> Json:
    return {"accion": "presupuesto", "archivo": archivo, "esperado": esperado or {}}


def catalogo(archivo: str, esperado: Json | None = None) -> Json:
    return {"accion": "catalogo", "archivo": archivo, "esperado": esperado or {}}


def leer(ruta: str, esperado: Json | None = None) -> Json:
    """GET /licitaciones/{id}/<ruta> (hallazgos, ranking, cuadro.xlsx, informe.pdf...)."""
    return {"accion": "leer", "ruta": ruta, "esperado": esperado or {}}


OK = [200]
RECHAZO = [400, 413, 415, 422]
