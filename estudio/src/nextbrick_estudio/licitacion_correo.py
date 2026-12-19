"""Crear una licitación desde un correo que la pide con `[NB:nueva]`, `[NB:licitacion]` o
`+nueva` (ver `ingesta_correo`; la heurística o el modelo solo la sugieren, no la crean).

Usa el mismo camino que `POST /licitaciones` (`auditoria.crear_licitacion` ->
`Servicio.crear_licitacion`): misma lectura del itemizado, mismos códigos locales cuando no hay
catálogo y mismo evento de auditoría. Lo propio del correo:
  - nombre: el asunto sin `[NB:…]` ni `RV:`, `RE:`, `FW:`, `FWD:`; si queda muy corto, el
    nombre del archivo del itemizado;
  - región y comuna: del cuerpo, si un patrón simple las encuentra («Región del Maule»,
    «Región: RM», «Región VIII», «Comuna: Talca»); si no, quedan vacías;
  - `origen = correo` y, en su JSON, `correo.id_mensaje`: si el proveedor reintenta el mismo
    mensaje, se devuelve la licitación ya creada en vez de crear otra.
  - si el itemizado es el de una obra de demo (Coigües: `itemizado-coigues.xlsx`;
    Lota: `itemizado-lota.xlsx`), no se arma
    otra: `reinicio_demo.crear_desde_correo` restaura su respaldo `cero` con el mismo id.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from nextbrick_estudio import auditoria, reinicio_demo
from nextbrick_estudio import licitaciones_creadas as creadas
from nextbrick_estudio.clasificacion_correo import LecturaAdjunto
from nextbrick_estudio.historico_lectura import a_region
from nextbrick_estudio.servicio import Servicio

AUTOR = "correo"
NOMBRE_POR_DEFECTO = "Licitación recibida por correo"
MAX_CUERPO = 5000
MAX_PALABRAS_REGION = 5
MAX_PALABRAS_COMUNA = 4

_ETIQUETAS_ASUNTO = re.compile(r"\[\s*NB\s*:[^\]]*\]", re.IGNORECASE)
_PREFIJOS_ASUNTO = re.compile(r"^\s*(?:(?:rv|re|fw|fwd|tr|enc)\s*:\s*)+", re.IGNORECASE)
_REGION = re.compile(r"\bregi[oó]n\b\s*[:\-]?\s*([^\n\r,.;()]{1,60})", re.IGNORECASE)
_COMUNA = re.compile(r"\bcomuna\b\s*(?:de\s+)?[:\-]?\s*([A-Za-zÁÉÍÓÚÑÜáéíóúñü' ]{2,40})",
                     re.IGNORECASE)


class SinItemizado(ValueError):
    """El correo no trae un adjunto xlsx, xls o csv que sirva de itemizado."""


@dataclass(frozen=True)
class Creada:
    licitacion_id: str
    partidas: int
    archivo: str
    ya_existia: bool = False


def nombre_desde_asunto(asunto: str | None, archivo: str | None = None) -> str:
    """`RV: [NB:nueva] Climatización Los Coigües` -> `Climatización Los Coigües`."""
    limpio = _ETIQUETAS_ASUNTO.sub(" ", asunto or "")
    limpio = " ".join(_PREFIJOS_ASUNTO.sub("", " ".join(limpio.split())).split())
    minimo, maximo = creadas.LARGO_NOMBRE
    if len(limpio) >= minimo:
        return limpio[:maximo].rstrip()
    tronco = " ".join(Path(archivo or "").stem.replace("_", " ").replace("-", " ").split())
    return tronco[:maximo] if len(tronco) >= minimo else NOMBRE_POR_DEFECTO


def region_del_texto(texto: str | None) -> str:
    """Código de región (`07`) si el cuerpo la nombra; '' si no."""
    for encontrado in _REGION.finditer((texto or "")[:MAX_CUERPO]):
        palabras = encontrado.group(1).split()[:MAX_PALABRAS_REGION]
        for n in range(len(palabras), 0, -1):
            codigo = a_region("region " + " ".join(palabras[:n]))
            if codigo in creadas.REGIONES:
                return codigo
    return ""


def comuna_del_texto(texto: str | None) -> str:
    encontrado = _COMUNA.search((texto or "")[:MAX_CUERPO])
    if not encontrado:
        return ""
    return " ".join(encontrado.group(1).split()[:MAX_PALABRAS_COMUNA])[:creadas.MAX_LARGO_TEXTO]


def ya_creada(servicio: Servicio, id_mensaje: str | None) -> Mapping[str, Any] | None:
    """La licitación creada desde este mismo mensaje (reintento del proveedor), si existe."""
    if not id_mensaje:
        return None
    return next((d for d in servicio.repo.licitaciones_creadas()
                 if (d.get("correo") or {}).get("id_mensaje") == id_mensaje), None)


def elegir_itemizado(adjuntos: Sequence[Mapping[str, Any]],
                     lecturas: Sequence[LecturaAdjunto]) -> Mapping[str, Any]:
    """El adjunto que mejor sirve de itemizado: planilla, menos precios y más partidas."""
    por_nombre = {l.nombre: l for l in lecturas}
    candidatos = [a for a in adjuntos
                  if Path(a["nombre"]).suffix.lower() in creadas.EXTENSIONES]
    if not candidatos:
        raise SinItemizado("El correo no trae el itemizado en Excel o CSV (xlsx, xls o csv): "
                           "no se creó la licitación.")

    def orden(a: Mapping[str, Any]) -> tuple[float, int]:
        l = por_nombre.get(a["nombre"])
        return (l.proporcion_precio, -(l.partidas or 0)) if l else (1.0, 0)
    return min(candidatos, key=orden)


def crear(servicio: Servicio, asunto: str, texto: str, id_mensaje: str | None,
          bandeja_id: str, archivo: str, contenido: bytes) -> Creada:
    """Crea la licitación (o devuelve la ya creada por este mensaje). Lanza
    `creadas.ItemizadoIlegible`, `creadas.DemasiadasLicitaciones` o `SubidaInvalida`."""
    previa = ya_creada(servicio, id_mensaje)
    if previa is not None:
        lic = previa["licitacion"]
        return Creada(lic["id"], sum(1 for _ in previa.get("itemizado") or ()),
                      str(previa.get("archivo_itemizado") or archivo), ya_existia=True)
    nombre_archivo = creadas.nombre_itemizado(archivo)
    contenido = creadas.validar_tamano(contenido)
    extra = {"correo": {"id_mensaje": id_mensaje, "bandeja_id": bandeja_id}}
    demo = reinicio_demo.crear_desde_correo(servicio, nombre_archivo, contenido, extra["correo"],
                                            AUTOR)
    if demo is not None:
        return Creada(demo["id"], demo["partidas"], nombre_archivo, ya_existia=demo["ya_existia"])
    campos = {"nombre": nombre_desde_asunto(asunto, nombre_archivo), "obra": "",
              "region": region_del_texto(texto), "comuna": comuna_del_texto(texto),
              "especialidad": "", "criterio": creadas.CRITERIO_POR_DEFECTO, "origen": "correo"}
    respuesta = auditoria.crear_licitacion(
        servicio, campos, nombre_archivo, contenido, AUTOR, extra=extra)
    return Creada(respuesta["id"], int(respuesta.get("partidas") or 0), nombre_archivo)
