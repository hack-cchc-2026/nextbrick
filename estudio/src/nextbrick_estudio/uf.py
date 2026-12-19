"""UF del día: mindicador.cl (público, sin clave) con respaldo fijo marcado como ficticio.

Orden de intentos: `/api/uf` (rápida), un reintento, y luego `/api/uf/{dd-mm-aaaa}` (más lenta,
se usa solo si la general falla). El primer valor válido del día
queda en una caché en memoria; el respaldo nunca se guarda, para que la siguiente llamada vuelva
a intentar la red. Cada fallo se registra con su motivo (logs de Vercel).
"""

from __future__ import annotations

import json
import logging
import ssl
import urllib.request
from collections.abc import Callable
from datetime import date, datetime, timedelta, timezone

from nextbrick_estudio.config import ConfigUF
from nextbrick_estudio.modelos import Fuente, ValorUF
from nextbrick_estudio.textos import cifra, fecha

logger = logging.getLogger("nextbrick.estudio.uf")

LectorURL = Callable[[str, float], bytes]
Hoy = Callable[[], date]

USER_AGENT = "Mozilla/5.0 (compatible; NextBrick/1.0)"
REINTENTOS = 1
# Chile continental: UTC-3 en verano, UTC-4 en invierno. Si no hay base de zonas horarias,
# UTC-3 basta para elegir el día (solo cambia la fecha entre las 00:00 y las 01:00 en invierno).
_UTC_CHILE_RESPALDO = timezone(timedelta(hours=-3))

_cache: dict[str, ValorUF] = {}


def _contexto_ssl() -> ssl.SSLContext:
    """Usa los certificados de certifi si están (los del sistema pueden faltar en Vercel)."""
    try:
        import certifi
    except ImportError:
        return ssl.create_default_context()
    return ssl.create_default_context(cafile=certifi.where())


def _leer_url(url: str, timeout_s: float) -> bytes:
    pedido = urllib.request.Request(url, headers={"User-Agent": USER_AGENT,
                                                  "Accept": "application/json"})
    with urllib.request.urlopen(pedido, timeout=timeout_s,  # noqa: S310 - URL fija de config
                                context=_contexto_ssl()) as r:
        return r.read()


def hoy_en_chile() -> date:
    try:
        from zoneinfo import ZoneInfo
        zona = ZoneInfo("America/Santiago")
    except Exception:  # noqa: BLE001 - sin tzdata en el entorno
        zona = _UTC_CHILE_RESPALDO
    return datetime.now(zona).date()


def limpiar_cache() -> None:
    _cache.clear()


def fuente_legible(uf: ValorUF) -> Fuente:
    """La cita de la UF para «De dónde lo saqué», con la fecha como el resto de la app:
    «UF del 18 de diciembre: $41.574,08 · mindicador.cl (Banco Central de Chile)»."""
    return Fuente(texto=f"UF del {fecha(uf.fecha)}: ${cifra(uf.valor_clp, 2)} · {uf.fuente.texto}",
                  url=uf.fuente.url)


def uf_respaldo(config: ConfigUF) -> ValorUF:
    r = config.respaldo
    return ValorUF(fecha=r.fecha, valor_clp=r.valor_clp, fuente=Fuente(texto=r.fuente),
                   ficticio=r.ficticio)


def _desde_mindicador(cuerpo: bytes, url: str) -> ValorUF:
    serie = json.loads(cuerpo).get("serie") or []
    if not serie:
        raise ValueError("respuesta sin serie")
    ultimo = serie[0]
    valor = float(ultimo["valor"])
    if valor <= 0:
        raise ValueError(f"valor no positivo: {valor}")
    return ValorUF(
        fecha=str(ultimo["fecha"])[:10], valor_clp=valor,
        fuente=Fuente(texto="mindicador.cl (Banco Central de Chile)", url=url), ficticio=False,
    )


def _intentos(config: ConfigUF, dia: date) -> tuple[str, ...]:
    base = config.url.rstrip("/")
    por_fecha = f"{base}/{dia.strftime('%d-%m-%Y')}"
    return (base,) * (1 + REINTENTOS) + (por_fecha,)


def obtener_uf(config: ConfigUF, leer: LectorURL = _leer_url,
               hoy: Hoy = hoy_en_chile) -> ValorUF:
    """UF del día desde mindicador.cl (general, reintento y por fecha); si todo falla, el respaldo."""
    dia = hoy()
    clave = dia.isoformat()
    if clave in _cache:
        return _cache[clave]
    motivos: list[str] = []
    for n, url in enumerate(_intentos(config, dia), start=1):
        try:
            uf = _desde_mindicador(leer(url, config.timeout_s), url)
        except Exception as e:  # noqa: BLE001 - red, SSL, JSON o formato: se intenta lo siguiente
            motivo = f"intento {n} {url}: {type(e).__name__}: {e}"
            logger.warning("UF: falló %s", motivo)
            motivos.append(motivo)
            continue
        _cache[clave] = uf
        return uf
    logger.warning("UF: se usa el respaldo ficticio tras %d intentos fallidos (%s)",
                   len(motivos), " | ".join(motivos))
    return uf_respaldo(config)
