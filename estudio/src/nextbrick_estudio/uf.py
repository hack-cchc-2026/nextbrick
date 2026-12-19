"""UF del día: mindicador.cl (público, sin clave) con respaldo fijo marcado como ficticio."""

from __future__ import annotations

import json
import logging
import urllib.request
from collections.abc import Callable

from nextbrick_estudio.config import ConfigUF
from nextbrick_estudio.modelos import Fuente, ValorUF

logger = logging.getLogger("nextbrick.estudio.uf")

LectorURL = Callable[[str, float], bytes]


def _leer_url(url: str, timeout_s: float) -> bytes:
    pedido = urllib.request.Request(url, headers={"User-Agent": "nextbrick-estudio"})
    with urllib.request.urlopen(pedido, timeout=timeout_s) as r:  # noqa: S310 - URL fija de config
        return r.read()


def uf_respaldo(config: ConfigUF) -> ValorUF:
    r = config.respaldo
    return ValorUF(fecha=r.fecha, valor_clp=r.valor_clp, fuente=Fuente(texto=r.fuente),
                   ficticio=r.ficticio)


def _desde_mindicador(cuerpo: bytes, url: str) -> ValorUF | None:
    serie = json.loads(cuerpo).get("serie") or []
    if not serie:
        return None
    ultimo = serie[0]
    valor = float(ultimo["valor"])
    if valor <= 0:
        return None
    return ValorUF(
        fecha=str(ultimo["fecha"])[:10], valor_clp=valor,
        fuente=Fuente(texto="mindicador.cl (Banco Central de Chile)", url=url), ficticio=False,
    )


def obtener_uf(config: ConfigUF, leer: LectorURL = _leer_url) -> ValorUF:
    """Intenta mindicador.cl con un timeout corto; si falla, el valor fijo de la config."""
    try:
        uf = _desde_mindicador(leer(config.url, config.timeout_s), config.url)
    except Exception:  # noqa: BLE001 - red, JSON o formato: todo cae al respaldo
        logger.warning("mindicador.cl no respondió; se usa la UF de respaldo", exc_info=True)
        uf = None
    return uf or uf_respaldo(config)
