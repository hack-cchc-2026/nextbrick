"""Dell con datos escasos (Lota): las readjudicaciones puntúan el cumplimiento de quien no tiene
otro dato, y un criterio sin dato queda dicho en la respuesta, sin inventar su valor."""

from __future__ import annotations

from nextbrick_estudio.config import cargar_config
from nextbrick_estudio.modelos import Contrato
from nextbrick_estudio.ponderar import FilaRanking, criterios_sin_dato
from nextbrick_estudio.proveedores import indicador_readjudicaciones


def _contrato(readjudicada: bool | None) -> Contrato:
    return Contrato(obra="x", aumento_pct=0, atraso_dias=0, readjudicada=readjudicada,
                    solo_adjudicacion=True)


def test_readjudicaciones_puntua_la_parte_no_readjudicada() -> None:
    config = cargar_config()
    ind = indicador_readjudicaciones((_contrato(True), _contrato(False), _contrato(False),
                                      _contrato(False)), None, config)
    assert ind.puntaje == 0.75 and "1 de sus 4" in ind.explicacion
    assert indicador_readjudicaciones((_contrato(None),), None, config).puntaje is None
    assert config.respaldos == {"cumplimiento": "readjudicaciones"}
    assert "readjudicaciones" not in config.criterios["cumplimiento"]  # no toca a quien tiene dato


def test_respaldo_solo_pesa_para_quien_no_tiene_dato_del_criterio() -> None:
    from nextbrick_estudio.ponderar import pesos_del_oferente, pesos_indicadores

    config = cargar_config()
    pesos = config.presets["cumplimiento"]
    ind = pesos_indicadores(pesos, config)
    sin_dato = pesos_del_oferente({"ppc": None, "readjudicaciones": 0.7}, pesos, ind, config)
    assert sin_dato["readjudicaciones"] == pesos["cumplimiento"]
    con_dato = pesos_del_oferente({"ppc": 0.9, "readjudicaciones": 0.7}, pesos, ind, config)
    assert con_dato == ind


def _fila(por_criterio: dict[str, float | None]) -> FilaRanking:
    return FilaRanking(oferente="A", corto="A", ofertado=1, ajustado=1, puntaje=50,
                       posicion_por_precio=1, posicion_ajustado=1, posicion=1, historial="",
                       sin_historia=True, por_criterio=por_criterio, por_pilar={})


def test_criterio_sin_dato_para_nadie_se_explica() -> None:
    filas = [_fila({"precio_ajustado": 90.0, "plazo": None, "cumplimiento": 80.0}),
             _fila({"precio_ajustado": 70.0, "plazo": None, "cumplimiento": None})]
    sin = criterios_sin_dato(filas, {"precio_ajustado": 40, "plazo": 20, "cumplimiento": 30})
    assert list(sin) == ["plazo"] and "atraso" in sin["plazo"]


def test_a_un_oferente_le_falta_un_criterio_que_otros_tienen() -> None:
    from nextbrick_estudio.ponderar import faltantes_del_oferente

    falta = faltantes_del_oferente({"precio_ajustado": 83.0, "cumplimiento": None},
                                   {"precio_ajustado": 40, "cumplimiento": 30, "condiciones": 0})
    assert list(falta) == ["cumplimiento"] and "readjudicación" in falta["cumplimiento"]
