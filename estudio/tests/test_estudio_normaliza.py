"""Paso 03: el código NextBrick sale del diccionario; el modelo solo propone; nunca se fuerza."""

from __future__ import annotations

import pytest

from nextbrick_estudio.modelos import LineaCruda, Metodo, Origen, TipoLinea
from nextbrick_estudio.numeros import normalizar_texto
from nextbrick_estudio.normaliza import Catalogo, Propuesta, con_sinonimo, normalizar_linea
from nextbrick_estudio.pipeline import Recursos


def _linea(texto: str, unidad: str | None = "m", tipo: TipoLinea = TipoLinea.PARTIDA) -> LineaCruda:
    return LineaCruda(descripcion=texto, unidad=unidad, cantidad=100.0, pu=1000.0, total=100000.0,
                      tipo=tipo, origen=Origen(archivo="x.xlsx", hoja="H", fila=3))


def _normalizar(recursos: Recursos, cruda: LineaCruda, proponer=None):  # noqa: ANN001, ANN202
    return normalizar_linea(cruda, recursos.diccionario, recursos.catalogo, proponer,
                            recursos.config.confianza_minima_codigo)


@pytest.mark.parametrize("texto", [
    "Tubería PVC sanitario D=110 mm", "Cañeria PVC 110 alcantarillado",
    "Tub. PVC Ø110 aguas servidas", "Red alcantarillado PVC 110 mm", "PVC sanitario 110",
    "TUB. PVC ø 110 AGUAS SERVIDAS",
])
def test_variantes_de_un_sinonimo_llegan_al_mismo_codigo(recursos: Recursos, texto: str) -> None:
    linea = _normalizar(recursos, _linea(texto))
    assert linea.codigo == "NB-ALC-PVC-110"
    assert linea.metodo == Metodo.DICCIONARIO and not linea.dudosa


def test_texto_ajeno_queda_dudoso_sin_codigo_forzado(recursos: Recursos) -> None:
    linea = _normalizar(recursos, _linea("Arriendo de grúa torre"))
    assert linea.codigo is None and linea.dudosa


def test_modelo_seguro_solo_sugiere_y_la_linea_sigue_dudosa(recursos: Recursos) -> None:
    """La sugerencia del modelo nunca se aplica sola: la confirma una persona (paso 08)."""
    def proponer(cruda: LineaCruda, catalogo: Catalogo) -> Propuesta:
        return "NB-APF-PPR-032", 0.9

    linea = _normalizar(recursos, _linea("Cañ. fusión 32 AF"), proponer)
    assert (linea.codigo, linea.metodo, linea.dudosa) == ("NB-APF-PPR-032", Metodo.MODELO, True)
    assert linea.confianza == 0.9


def test_modelo_bajo_el_umbral_deja_candidato_pero_dudoso(recursos: Recursos) -> None:
    linea = _normalizar(recursos, _linea("Cañ. fusión 32 AF"), lambda c, k: ("NB-APF-PPR-032", 0.71))
    assert linea.codigo == "NB-APF-PPR-032" and linea.dudosa and linea.confianza == 0.71


def test_codigo_inventado_por_el_modelo_se_ignora(recursos: Recursos) -> None:
    linea = _normalizar(recursos, _linea("Cosa rara"), lambda c, k: ("NB-XXX-YYY-999", 0.99))
    assert linea.codigo is None and linea.dudosa


def test_si_el_modelo_falla_la_linea_queda_para_una_persona(recursos: Recursos) -> None:
    def falla(cruda: LineaCruda, catalogo: Catalogo) -> Propuesta:
        raise TimeoutError("sin red")

    linea = _normalizar(recursos, _linea("Cosa rara"), falla)
    assert linea.codigo is None and linea.dudosa


def test_subtotales_y_recargos_no_llevan_codigo(recursos: Recursos) -> None:
    linea = _normalizar(recursos, _linea("Gastos generales 8%", None, TipoLinea.RECARGO))
    assert linea.codigo is None and not linea.dudosa


def test_lo_que_confirma_la_persona_entra_al_diccionario(recursos: Recursos) -> None:
    nuevo = con_sinonimo(recursos.diccionario, "Cañ. fusión 32 AF", "NB-APF-PPR-032")
    linea = normalizar_linea(_linea("cañ fusion 32 af"), nuevo, recursos.catalogo, None, 0.75)
    assert linea.codigo == "NB-APF-PPR-032"
    assert normalizar_texto("Cañ. fusión 32 AF") not in recursos.diccionario  # no se mutó


def test_sin_modelo_sugiere_candidato_parecido_pero_sigue_dudoso(recursos: Recursos) -> None:
    linea = _normalizar(recursos, _linea("Tubería sanitaria 75 tipo pesado"))
    assert linea.codigo == "NB-ALC-PVC-075" and linea.dudosa
    assert 0 < linea.confianza < recursos.config.confianza_minima_codigo


def test_sugerencia_local_exige_las_mismas_medidas(recursos: Recursos) -> None:
    linea = _normalizar(recursos, _linea("Tubería sanitaria 90 tipo pesado"))
    assert linea.codigo is None and linea.dudosa


PRECIOS_REF = {"NB-ALC-PVC-075": 6650.0, "NB-ALC-PVC-110": 9560.0}


def test_sin_diametro_el_modelo_seguro_no_alcanza_la_confianza_minima(recursos: Recursos) -> None:
    linea = normalizar_linea(_linea("Tubería sanitaria tipo pesado"), recursos.diccionario,
                             recursos.catalogo, lambda c, k: ("NB-ALC-PVC-110", 0.97),
                             recursos.config.confianza_minima_codigo, PRECIOS_REF)
    assert linea.dudosa and linea.confianza < recursos.config.confianza_minima_codigo
    assert linea.codigo == "NB-ALC-PVC-075"  # el P.U. ofertado (1000) queda más cerca del 75


def test_con_diametro_el_modelo_seguro_sugiere_el_codigo(recursos: Recursos) -> None:
    linea = _normalizar(recursos, _linea("Tubería sanitaria 110 tipo pesado"),
                        lambda c, k: ("NB-ALC-PVC-110", 0.97))
    assert (linea.codigo, linea.dudosa, linea.confianza) == ("NB-ALC-PVC-110", True, 0.97)


def test_sin_medida_pero_codigo_unico_el_modelo_sugiere_el_codigo(recursos: Recursos) -> None:
    linea = _normalizar(recursos, _linea("Retiro de escombros varios", "m3"),
                        lambda c, k: ("NB-RES-RET-000", 0.9))
    assert (linea.codigo, linea.dudosa) == ("NB-RES-RET-000", True)


def test_sin_modelo_ni_diametro_sugiere_por_precio_de_referencia(recursos: Recursos) -> None:
    cruda = _linea("Tubería sanitaria tipo pesado").model_copy(update={"pu": 7041.0})
    linea = normalizar_linea(cruda, recursos.diccionario, recursos.catalogo, None,
                             recursos.config.confianza_minima_codigo, PRECIOS_REF)
    assert linea.codigo == "NB-ALC-PVC-075" and linea.dudosa
    assert 0 < linea.confianza < recursos.config.confianza_minima_codigo


def test_sin_diametro_ni_precio_de_referencia_no_adivina(recursos: Recursos) -> None:
    linea = _normalizar(recursos, _linea("Tubería sanitaria tipo pesado"))
    assert linea.codigo is None and linea.dudosa


def test_metodo_dice_de_donde_salio_el_candidato(recursos: Recursos) -> None:
    """La fuente del hallazgo dudoso no puede atribuirle al modelo lo que no propuso."""
    local = _normalizar(recursos, _linea("Tubería sanitaria 75 tipo pesado"))
    modelo = _normalizar(recursos, _linea("Cañ. fusión 32 AF"), lambda c, k: ("NB-APF-PPR-032", 0.71))
    acotado = normalizar_linea(_linea("Tubería sanitaria tipo pesado"), recursos.diccionario,
                               recursos.catalogo, lambda c, k: ("NB-ALC-PVC-110", 0.97),
                               recursos.config.confianza_minima_codigo, PRECIOS_REF)
    nada = _normalizar(recursos, _linea("Arriendo de grúa torre"))
    assert local.metodo == Metodo.SUGERENCIA_LOCAL
    assert modelo.metodo == Metodo.MODELO
    assert acotado.metodo == Metodo.MODELO_ACOTADO
    assert nada.metodo == Metodo.SIN_CODIGO
