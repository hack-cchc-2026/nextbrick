"""Pasos 04–06 sobre la demo: la historia sale del código, sin falsas alarmas."""

from __future__ import annotations

from collections.abc import Sequence

import pytest
from conftest import LICITACION_DEMO

from nextbrick_estudio.ajuste import ajustados
from nextbrick_estudio.config import Config
from nextbrick_estudio.modelos import Alerta, Resultado, TipoAlerta, ValorUF
from nextbrick_estudio.pipeline import Recursos, procesar
from nextbrick_estudio.ponderar import Ranking, ranking
from nextbrick_estudio.proveedores import ficha


def _de(alertas: Sequence[Alerta], oferente: str) -> list[tuple[TipoAlerta, str | None]]:
    return [(a.tipo, a.codigo) for a in alertas if a.oferente == oferente]


def _ranking(r: Resultado, config: Config, preset: str, descartadas: set[str] = frozenset()) -> Ranking:
    return ranking(r.cotizaciones, ajustados(r.cotizaciones, r.alertas, descartadas), r.fichas,
                   preset, config)


def test_redes_midio_menos_pvc_110_y_ppr_32(resultado: Resultado) -> None:
    bajas = {a.codigo: a for a in resultado.alertas
             if a.oferente == "Redes del Pacífico" and a.tipo == TipoAlerta.CANTIDAD_BAJA}
    assert set(bajas) == {"NB-ALC-PVC-110", "NB-APF-PPR-032"}
    pvc = bajas["NB-ALC-PVC-110"]
    assert (pvc.valor, pvc.referencia, pvc.delta_pct) == (912, 2409.5, -62.1)
    assert pvc.diferencia_clp == round((2409.5 - 912) * 9429)
    assert len(pvc.comparacion) == 5 and pvc.fuentes


def test_cada_oferente_recibe_solo_su_hallazgo(resultado: Resultado) -> None:
    a = resultado.alertas
    assert _de(a, "Aqua Montaje") == [(TipoAlerta.CODIGO_DUDOSO, "NB-ALC-PVC-075"),
                                      (TipoAlerta.CANTIDAD_ALTA, "NB-MED-CU-032")]
    assert _de(a, "Instala Sur") == [(TipoAlerta.GLOBAL, "NB-ART-INS-000")]
    assert _de(a, "Hidro Norte") == [(TipoAlerta.PRECIO, "NB-RSE-ACE-100")]
    assert (TipoAlerta.OMISION, "NB-RES-RET-000") in _de(a, "Redes del Pacífico")


def test_oferta_limpia_no_tiene_falsas_alarmas(resultado: Resultado) -> None:
    assert _de(resultado.alertas, "Sanitaria Cordillera") == []
    assert len(resultado.alertas) == 7  # 1 del paso 03 + 6 del paso 04


def test_la_demo_tiene_una_partida_dudosa_sin_modelo(resultado: Resultado) -> None:
    """El momento «el agente pregunta»: texto fuera del diccionario, candidato con baja confianza."""
    dudosas = [a for a in resultado.alertas if a.tipo == TipoAlerta.CODIGO_DUDOSO]
    assert len(dudosas) == 1
    d = dudosas[0]
    assert (d.paso, d.oferente, d.codigo) == ("03", "Aqua Montaje", "NB-ALC-PVC-075")
    assert d.texto_original == "Tubería sanitaria tipo pesado"
    assert d.confianza is not None and 0 < d.confianza < 0.75
    assert [f.texto for f in d.fuentes] == [
        "Diccionario de sinónimos NextBrick: sin coincidencia exacta; candidato por sugerencia "
        "local (texto más parecido del diccionario y el catálogo)"]
    assert "modelo" not in d.fuentes[0].texto


def test_omision_incluye_al_que_omitio_en_la_comparacion(resultado: Resultado) -> None:
    om = next(a for a in resultado.alertas if a.tipo == TipoAlerta.OMISION)
    suyo = [c for c in om.comparacion if c.oferente == om.oferente]
    assert len(suyo) == 1 and suyo[0].omitio and suyo[0].cantidad == 0
    assert all(not c.omitio and c.cantidad > 0 for c in om.comparacion if c.oferente != om.oferente)


def test_la_partida_dudosa_no_mueve_los_totales(resultado: Resultado, recursos: Recursos) -> None:
    filas = {f.oferente: f for f in _ranking(resultado, recursos.config, "precio").filas}
    assert (filas["Redes del Pacífico"].ofertado, filas["Redes del Pacífico"].ajustado) == (
        151_148_918, 174_073_983)
    assert filas["Sanitaria Cordillera"].ajustado == 172_815_290


def test_alerta_de_precio_cita_los_contratos_y_la_uf(resultado: Resultado) -> None:
    precio = next(a for a in resultado.alertas if a.tipo == TipoAlerta.PRECIO)
    assert precio.pu_ofertado == 135200 and precio.pu_historico_mediana == 52004
    assert precio.delta_pct == 160.0
    assert "Torre Bahía" in precio.contratos_referencia
    assert any("UF" in f.texto for f in precio.fuentes)


def test_omision_de_residuos_va_al_pilar_medio_ambiente(resultado: Resultado) -> None:
    omision = next(a for a in resultado.alertas if a.tipo == TipoAlerta.OMISION)
    assert omision.pilar == "medio_ambiente" and omision.valor is None
    assert omision.diferencia_clp and omision.diferencia_clp > 0


def test_redes_baja_de_primera_ofertada_a_segunda_ajustada(resultado: Resultado,
                                                           recursos: Recursos) -> None:
    filas = {f.oferente: f for f in _ranking(resultado, recursos.config, "precio").filas}
    redes, cordillera = filas["Redes del Pacífico"], filas["Sanitaria Cordillera"]
    assert redes.posicion_por_precio == 1 and redes.posicion_ajustado == 2
    assert cordillera.posicion_ajustado == 1
    assert redes.ajustado > redes.ofertado
    assert filas["Instala Sur"].ajustado == filas["Instala Sur"].ofertado  # el global no se ajusta


def test_descartar_las_alertas_de_redes_le_devuelve_el_primer_lugar(resultado: Resultado,
                                                                     recursos: Recursos) -> None:
    de_redes = {a.id for a in resultado.alertas if a.oferente == "Redes del Pacífico"}
    rk = _ranking(resultado, recursos.config, "precio", de_redes)
    redes = next(f for f in rk.filas if f.oferente == "Redes del Pacífico")
    assert redes.ajustado == redes.ofertado and redes.posicion_ajustado == 1


def test_presets_cambian_el_orden(resultado: Resultado, recursos: Recursos) -> None:
    orden = {p: [f.oferente for f in _ranking(resultado, recursos.config, p).filas]
             for p in ("precio", "equilibrado", "cumplimiento")}
    assert orden["precio"][:2] == ["Sanitaria Cordillera", "Redes del Pacífico"]
    assert orden["equilibrado"][1] == "Aqua Montaje"
    assert orden["cumplimiento"][-1] == "Redes del Pacífico"
    assert len({tuple(o) for o in orden.values()}) == 3


def test_sin_historia_pilares_nulos_y_pesos_renormalizados(resultado: Resultado,
                                                          recursos: Recursos) -> None:
    hidro = next(f for f in resultado.fichas if f.oferente == "Hidro Norte")
    assert hidro.sin_historia
    puntajes = {i.clave: i.puntaje for i in hidro.indicadores}
    assert puntajes["ppc"] is None and puntajes["aumentos_de_obra"] is None
    rk = _ranking(resultado, recursos.config, "cumplimiento")
    fila = next(f for f in rk.filas if f.oferente == "Hidro Norte")
    assert fila.por_pilar["cadena_de_valor"] is None and fila.por_pilar["seguridad"] is None
    assert fila.historial == "Sin historia contigo"
    # Con datos solo en precio (20) y residuos (5): el puntaje se reparte sobre esos 25 puntos.
    precio, residuos = fila.por_criterio["precio_ajustado"], 100.0
    assert fila.puntaje == round((20 * precio + 5 * residuos) / 25)


def test_ficha_explica_con_ppc_y_cnc(resultado: Resultado) -> None:
    redes = next(f for f in resultado.fichas if f.oferente == "Redes del Pacífico")
    ppc = next(i for i in redes.indicadores if i.clave == "ppc")
    assert redes.ppc == 64 and "falta de mano de obra (5)" in ppc.explicacion
    assert sum(1 for c in redes.contratos if c.aumento_pct > 0) == 2
    residuos = next(i for i in redes.indicadores if i.clave == "residuos")
    assert residuos.puntaje == 0.0


def test_ficha_sin_registro_no_inventa_ceros(resultado: Resultado, recursos: Recursos) -> None:
    cot = resultado.cotizaciones[0]
    vacia = ficha(cot.recepcion, None, None, recursos.config)
    assert vacia.sin_historia and all(i.puntaje is None for i in vacia.indicadores)


def test_comparador_es_enchufable(recursos: Recursos, uf: ValorUF) -> None:
    llamadas = []

    def comparador_externo(cotizaciones, itemizado, historicos, uf, config):  # noqa: ANN001, ANN202
        llamadas.append(len(cotizaciones))
        return ()

    r = procesar(LICITACION_DEMO, recursos, uf, comparador=comparador_externo)
    assert llamadas == [5] and all(a.paso == "03" for a in r.alertas)  # solo quedan las dudosas


def test_umbral_mas_estricto_encuentra_mas(recursos: Recursos, uf: ValorUF) -> None:
    estricto = recursos.model_copy(update={
        "config": recursos.config.model_copy(update={"umbral_cantidad_pct": 2})})
    r = procesar(LICITACION_DEMO, estricto, uf)
    cantidades = [a for a in r.alertas if a.tipo.value.startswith("cantidad")]
    assert len(cantidades) > 3


class _ModeloMuySeguro:
    """Modelo falso que siempre se cree seguro (0,95) con el código que se le indique."""

    def __init__(self, codigo: str) -> None:
        self.codigo = codigo
        self.llamadas: list[str] = []

    def mapear_encabezado(self, grilla: object) -> None:
        return None

    def proponer_codigo(self, linea: object, catalogo: object) -> tuple[str, float]:
        self.llamadas.append(linea.descripcion)  # type: ignore[attr-defined]
        return self.codigo, 0.95


@pytest.mark.parametrize("codigo_modelo", ["NB-ALC-PVC-075", "NB-ALC-PVC-110"])
def test_con_modelo_seguro_la_partida_sin_diametro_sigue_dudosa(
        resultado: Resultado, recursos: Recursos, uf: ValorUF, codigo_modelo: str) -> None:
    """Sin diámetro en el texto nadie puede elegir entre PVC 75 y 110: la historia no cambia."""
    modelo = _ModeloMuySeguro(codigo_modelo)
    con_modelo = procesar(LICITACION_DEMO, recursos, uf, modelo)
    assert modelo.llamadas == ["Tubería sanitaria tipo pesado"]
    assert [(a.id, a.tipo, a.codigo) for a in con_modelo.alertas] == [
        (a.id, a.tipo, a.codigo) for a in resultado.alertas]
    assert len(con_modelo.alertas) == 7  # 1 dudosa (paso 03) + 6 del paso 04
    dudosa = next(a for a in con_modelo.alertas if a.tipo == TipoAlerta.CODIGO_DUDOSO)
    assert dudosa.codigo == "NB-ALC-PVC-075"
    assert dudosa.confianza is not None and dudosa.confianza < recursos.config.confianza_minima_codigo
    for preset in ("precio", "equilibrado", "cumplimiento"):
        assert [f.oferente for f in _ranking(con_modelo, recursos.config, preset).filas] == [
            f.oferente for f in _ranking(resultado, recursos.config, preset).filas]
