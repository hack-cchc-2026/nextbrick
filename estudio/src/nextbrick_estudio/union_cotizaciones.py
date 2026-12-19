"""Una oferta partida en varios adjuntos del MISMO correo y oferente (p. ej. uno por capítulo).

Antes cada adjunto se guardaba como versión nueva y reemplazaba al anterior: quedaba el último y
salían omisiones falsas de lo que venía en los otros. Ahora se combinan en UNA versión:

- Líneas: la unión, en el orden de los adjuntos (cada línea conserva su archivo y fila de origen).
  Una línea idéntica repetida en dos adjuntos (misma descripción, unidad, cantidad y P.U.) cuenta
  una vez; si la misma descripción viene con otros valores, quedan las dos y se avisa.
- Neto ofertado y total declarado: la suma (el total, solo si todos lo declaran).
- Recepción: la del primer adjunto, con los nombres de todos en `archivo` («a.xlsx + b.csv»).
- Condiciones y moneda/IVA: las del primer adjunto que las traiga; si las monedas o el IVA
  difieren entre adjuntos, se avisa (cada adjunto ya se llevó a CLP neto por separado).
"""

from __future__ import annotations

import hashlib
from collections.abc import Sequence

from nextbrick_estudio.modelos import Cotizacion, Linea
from nextbrick_estudio.numeros import normalizar_texto

SEPARADOR_ARCHIVOS = " + "


def _clave(l: Linea) -> tuple:
    c = l.cruda
    return (normalizar_texto(c.descripcion), c.unidad, c.cantidad, c.pu, c.tipo)


def _lineas(cots: Sequence[Cotizacion]) -> tuple[tuple[Linea, ...], tuple[str, ...]]:
    vistas: set[tuple] = set()
    por_texto: dict[str, tuple] = {}
    lineas: list[Linea] = []
    avisos: list[str] = []
    for l in (l for c in cots for l in c.lineas):
        clave = _clave(l)
        if clave in vistas:
            continue
        previa = por_texto.get(clave[0])
        if previa is not None and clave[0] and previa != clave:
            avisos.append(f"«{l.cruda.descripcion.strip()[:60]}» viene en más de un adjunto con "
                          "valores distintos: se dejaron las dos líneas.")
        vistas.add(clave)
        por_texto.setdefault(clave[0], clave)
        lineas.append(l)
    return tuple(lineas), tuple(avisos)


def _aviso_moneda(cots: Sequence[Cotizacion]) -> tuple[str, ...]:
    lecturas = {(c.normalizacion.moneda_original, c.normalizacion.iva_original)
                for c in cots if c.normalizacion is not None}
    if len(lecturas) <= 1:
        return ()
    return ("Los adjuntos vienen con distinta moneda o IVA: cada uno se llevó a pesos netos por "
            "separado; revisa la moneda e IVA.",)


def unir(cots: Sequence[Cotizacion]) -> Cotizacion:
    """Las cotizaciones de un mismo oferente leídas de varios adjuntos, en una sola."""
    if len(cots) == 1:
        return cots[0]
    primera = cots[0]
    lineas, avisos_lineas = _lineas(cots)
    declarados = [c.total_declarado for c in cots]
    archivos = SEPARADOR_ARCHIVOS.join(c.recepcion.archivo for c in cots)
    huella = hashlib.sha256("|".join(c.recepcion.hash for c in cots).encode()).hexdigest()
    return primera.model_copy(update={
        "recepcion": primera.recepcion.model_copy(update={"archivo": archivos, "hash": huella}),
        "lineas": lineas,
        "total_declarado": (sum(declarados) if all(d is not None for d in declarados)
                            else None),
        "neto_ofertado": sum(c.neto_ofertado for c in cots),
        "avisos_lectura": (*(a for c in cots for a in c.avisos_lectura), *avisos_lineas,
                           *_aviso_moneda(cots)),
        "condiciones": next((c.condiciones for c in cots if c.condiciones is not None), None),
        "normalizacion": next((c.normalizacion for c in cots if c.normalizacion is not None),
                              None),
        "no_ofertadas": tuple(l for c in cots for l in c.no_ofertadas),
    })
