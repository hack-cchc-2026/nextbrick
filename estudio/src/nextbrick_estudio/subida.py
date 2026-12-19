"""Subir una cotización desde la web a una licitación existente (pasos 01–03 para un archivo).

Valida lo que manda el navegador (extensión, tamaño, oferente) y reusa la misma lectura que la
demo (`pipeline.leer_y_normalizar`: Excel/CSV por heurística, solo código; PDF por tablas y, si
hace falta, el modelo). Si hay modelo, sugiere un código para a lo más `MAX_SUGERENCIAS_MODELO`
líneas dudosas; la sugerencia la confirma una persona. Con modelo también interpreta la prosa de
condiciones comerciales que el código no entendió (`condiciones_modelo`). No guarda el binario:
lo que se persiste es la cotización ya leída y normalizada.
"""

from __future__ import annotations

import hashlib
import logging
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from nextbrick_estudio import proveedores
from nextbrick_estudio.condiciones_modelo import interpretar
from nextbrick_estudio.emparejar_local import emparejar
from nextbrick_estudio.historicos import precios_referencia_clp
from nextbrick_estudio.interprete import Interprete
from nextbrick_estudio.lectura_pdf import AVISO_SIN_MODELO
from nextbrick_estudio.modelos import Cotizacion, Recepcion, Resultado, TipoLinea
from nextbrick_estudio.normaliza import con_tope
from nextbrick_estudio import no_oferta
from nextbrick_estudio.pipeline import Recursos, leer_y_normalizar
from nextbrick_estudio.seguridad_archivos import ContenidoExcesivo, ContenidoInvalido, revisar

logger = logging.getLogger("nextbrick.estudio.subida")

EXTENSIONES = (".xlsx", ".xls", ".csv", ".pdf")
MAX_BYTES = 5 * 1024 * 1024
MAX_LARGO_OFERENTE = 80
MAX_LARGO_NOMBRE_ARCHIVO = 80
RUT_DESCONOCIDO = proveedores.RUT_DESCONOCIDO  # la ficha se busca por nombre (`clave_proveedor`)
PARTIDAS = (TipoLinea.PARTIDA, TipoLinea.GLOBAL)
_SIN_TABLA = "No se encontró una tabla de precios"
MAX_SUGERENCIAS_MODELO = 20  # líneas dudosas por archivo a las que el modelo sugiere código


class SubidaInvalida(ValueError):
    """Lo que mandó el navegador no sirve (400)."""


class ArchivoMuyGrande(SubidaInvalida):
    """El archivo supera `MAX_BYTES` (413)."""


class ArchivoIlegible(ValueError):
    """El archivo llegó bien pero no se pudo leer una tabla de precios (422)."""


def validar_oferente(oferente: str | None) -> str:
    """Recorta y colapsa espacios; exige texto y un largo razonable."""
    limpio = " ".join((oferente or "").split())
    if not limpio:
        raise SubidaInvalida("Falta el nombre del oferente (campo «oferente»).")
    if len(limpio) > MAX_LARGO_OFERENTE:
        raise SubidaInvalida(
            f"El nombre del oferente es muy largo (máximo {MAX_LARGO_OFERENTE} caracteres).")
    return limpio


def nombre_seguro(nombre: str | None) -> str:
    """Solo el nombre base, sin rutas ni caracteres raros, con la extensión validada."""
    base = Path((nombre or "").replace("\\", "/")).name.strip()
    extension = Path(base).suffix.lower()
    if extension not in EXTENSIONES:
        raise SubidaInvalida(
            f"Formato no admitido ({extension or 'sin extensión'}). Sube un archivo "
            f"{', '.join(e.lstrip('.') for e in EXTENSIONES)}.")
    tronco = re.sub(r"[^\w.\- ]+", "_", Path(base).stem).strip(" ._") or "cotizacion"
    return f"{tronco[:MAX_LARGO_NOMBRE_ARCHIVO]}{extension}"


def validar_tamano(contenido: bytes) -> bytes:
    if not contenido:
        raise SubidaInvalida("El archivo viene vacío.")
    if len(contenido) > MAX_BYTES:
        raise ArchivoMuyGrande(
            f"El archivo pesa más de {MAX_BYTES // (1024 * 1024)} MB. Sube uno más liviano.")
    return contenido


def validar_contenido(nombre_archivo: str, contenido: bytes) -> bytes:
    """El contenido calza con la extensión y no es una bomba (ver `seguridad_archivos`).
    `nombre_archivo` ya pasó por `nombre_seguro`; solo se mira su extensión."""
    try:
        revisar(Path(nombre_archivo).suffix, contenido)
    except ContenidoExcesivo as e:
        raise ArchivoMuyGrande(str(e)) from e
    except ContenidoInvalido as e:
        raise SubidaInvalida(str(e)) from e
    return contenido


def _recepcion(licitacion_id: str, oferente: str, archivo: str, contenido: bytes,
               rut: str | None = None) -> Recepcion:
    return Recepcion(
        licitacion_id=licitacion_id, oferente=oferente, rut=rut or RUT_DESCONOCIDO,
        corto=oferente,
        archivo=archivo, hash=hashlib.sha256(contenido).hexdigest(),
        recibido_en=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    )


def leer(base: Resultado, oferente: str, nombre_archivo: str, contenido: bytes,
         recursos: Recursos, interprete: Interprete | None,
         rut: str | None = None) -> Cotizacion:
    """Lee y normaliza el archivo con el mismo camino que la demo. Lanza `ArchivoIlegible`.
    Sin `rut`, la recepción queda con `RUT_DESCONOCIDO` (la ficha se busca por nombre)."""
    recepcion = _recepcion(base.licitacion.id, oferente, nombre_archivo, contenido, rut)
    precios_ref = precios_referencia_clp(recursos.historicos, base.licitacion.region,
                                         base.uf.valor_clp)
    proponer = con_tope(interprete.proponer_codigo if interprete else None,
                        MAX_SUGERENCIAS_MODELO)
    with tempfile.TemporaryDirectory(prefix="nb-subida-") as tmp:
        carpeta = Path(tmp)
        (carpeta / "cotizaciones").mkdir()
        (carpeta / "cotizaciones" / nombre_archivo).write_bytes(contenido)
        try:
            cot = leer_y_normalizar(carpeta, recepcion, recursos, proponer, precios_ref)
        except ContenidoExcesivo as e:  # más filas u hojas de las que se leen
            raise ArchivoIlegible(str(e)) from e
        except Exception as e:  # noqa: BLE001 - xlsx dañado, CSV sin separador, otra codificación
            logger.warning("No se pudo leer la cotización subida %s", nombre_archivo,
                           exc_info=True)
            raise ArchivoIlegible(
                f"No se pudo leer {nombre_archivo}: revisa que sea un Excel, CSV (UTF-8, "
                "separado por ; o ,) o PDF válido.") from e
    cot = emparejar(cot, base.itemizado)  # licitación sin catálogo: partidas locales
    if partidas_leidas(cot) == 0:
        pdf_sin_modelo = next((a for a in cot.avisos_lectura if a.startswith(AVISO_SIN_MODELO)),
                              None)
        if pdf_sin_modelo:  # el PDF necesitaba al modelo y no estuvo (o falló): pide el Excel
            raise ArchivoIlegible(pdf_sin_modelo)
        if cot.no_ofertadas:  # todas sus partidas traen P.U. simbólico: no oferta nada
            raise ArchivoIlegible(
                f"Todas las partidas de {nombre_archivo} traen P.U. de "
                f"{no_oferta.pesos(no_oferta.MAX_PU_NO_OFERTA)} o menos (marcador de «no oferta "
                "esta línea»): no hay precios que comparar.")
        otros = " ".join(a for a in cot.avisos_lectura if not a.startswith(_SIN_TABLA))
        raise ArchivoIlegible(
            f"{_SIN_TABLA} en {nombre_archivo}. Se espera una tabla con encabezados de "
            f"descripción, cantidad, unidad y precio unitario o total.{' ' + otros if otros else ''}")
    return _con_condiciones_interpretadas(cot, base, interprete)


def _con_condiciones_interpretadas(cot: Cotizacion, base: Resultado,
                                   interprete: Interprete | None) -> Cotizacion:
    """Si hay modelo y quedó prosa de condiciones sin interpretar, se la pasa (una llamada)."""
    cond = cot.condiciones
    if interprete is None or cond is None or not cond.exclusiones_texto:
        return cot
    partidas = {i.codigo: base.nombres_partidas.get(i.codigo, i.cruda.descripcion)
                for i in base.itemizado if i.codigo}
    return cot.model_copy(update={"condiciones": interpretar(cond, partidas)})


def partidas_leidas(cot: Cotizacion) -> int:
    return sum(1 for l in cot.lineas if l.cruda.tipo in PARTIDAS)
