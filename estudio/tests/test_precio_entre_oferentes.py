"""Precio fuera de rango entre oferentes de la misma licitación (sin histórico).

Reales: clavos a $300 contra $2–5 de los demás (2446-835-LE24) y tarugos por caja 113× la
mediana (434-52-LE25) no levantaban nada porque no había histórico de esas partidas."""

from __future__ import annotations

from nextbrick_estudio.comparar import comparador_por_region
from nextbrick_estudio.config import Config
from nextbrick_estudio.modelos import (
    Alerta, Cotizacion, Linea, LineaCruda, Metodo, Origen, Recepcion, RegistroPrecio, TipoAlerta,
    TipoLinea, ValorUF,
)

CLAVO = "NB-FER-CLA-001"
REGION = "07"


def _cot(oferente: str, pu: float, cantidad: float = 100) -> Cotizacion:
    cruda = LineaCruda(descripcion="Clavo corriente 4\"", unidad="kg", cantidad=cantidad, pu=pu,
                       total=pu * cantidad, tipo=TipoLinea.PARTIDA,
                       origen=Origen(archivo=f"{oferente}.csv", fila=3))
    linea = Linea(cruda=cruda, codigo=CLAVO, unidad="kg", confianza=1.0,
                  metodo=Metodo.DICCIONARIO, dudosa=False)
    rec = Recepcion(licitacion_id="x", oferente=oferente, rut="1-9", corto=oferente,
                    archivo=f"{oferente}.csv", hash="h", recibido_en="2025-01-01T00:00:00")
    return Cotizacion(recepcion=rec, lineas=(linea,), total_declarado=None,
                      neto_ofertado=pu * cantidad)


def _precios(config: Config, uf: ValorUF, pus: dict[str, float],
             historicos: tuple[RegistroPrecio, ...] = ()) -> list[Alerta]:
    comparar = comparador_por_region(REGION, {})
    cots = [_cot(o, pu) for o, pu in pus.items()]
    return [a for a in comparar(cots, (), historicos, uf, config) if a.tipo == TipoAlerta.PRECIO]


def test_pu_100_veces_la_mediana_de_los_otros_levanta_precio(recursos, uf: ValorUF) -> None:
    [a] = _precios(recursos.config, uf, {"A": 2, "B": 3, "C": 5, "D": 300})
    assert (a.oferente, a.codigo, a.valor, a.referencia) == ("D", CLAVO, 300, 3)
    assert a.pu_mediana_oferentes == 3 and a.pu_historico_mediana is None
    assert "100 veces la mediana de los otros 3 oferentes" in a.fuentes[0].texto


def test_pu_muy_bajo_tambien_levanta(recursos, uf: ValorUF) -> None:
    [a] = _precios(recursos.config, uf, {"A": 1000, "B": 1100, "C": 900, "D": 250})
    assert a.oferente == "D" and a.delta_pct < 0
    assert "0,25 veces" in a.fuentes[0].texto


def test_con_tres_ofertas_el_extremo_no_contagia_a_los_normales(recursos, uf: ValorUF) -> None:
    """Con 3 ofertas la mediana de «los otros dos» de una oferta normal incluye al extremo:
    solo se marca si además está lejos de la mediana de todas."""
    alertas = _precios(recursos.config, uf, {"A": 2, "B": 3, "C": 300})
    assert [a.oferente for a in alertas] == ["C"]


def test_menos_de_tres_ofertas_o_dentro_de_rango_no_levanta(recursos, uf: ValorUF) -> None:
    assert _precios(recursos.config, uf, {"A": 2, "B": 300}) == []
    assert _precios(recursos.config, uf, {"A": 100, "B": 120, "C": 250, "D": 90}) == []


def test_con_historico_no_se_duplica(recursos, uf: ValorUF) -> None:
    historia = tuple(RegistroPrecio(codigo=CLAVO, region=REGION, fecha="2024-01-01",
                                    precio_uf=3 / uf.valor_clp, unidad="kg", obra=f"Obra {n}",
                                    fuente="prueba", ficticio=True) for n in range(3))
    alertas = _precios(recursos.config, uf, {"A": 3, "B": 3, "C": 3.5, "D": 300}, historia)
    assert [(a.oferente, a.pu_historico_mediana is not None) for a in alertas] == [("D", True)]
