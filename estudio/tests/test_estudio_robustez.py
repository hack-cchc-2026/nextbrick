"""Arreglos de la revisión: globales solo con total, falla del modelo, neto 0 e ids estables."""

from __future__ import annotations

from pathlib import Path

from nextbrick_estudio.comparar import alertas_global
from nextbrick_estudio.lectura import leer_cotizacion, neto_ofertado
from nextbrick_estudio.modelos import Cotizacion, Recepcion, Resultado, TipoAlerta, TipoLinea
from nextbrick_estudio.normaliza import normalizar
from nextbrick_estudio.pipeline import Recursos


def _recepcion(oferente: str = "Global SpA") -> Recepcion:
    return Recepcion(licitacion_id="x", oferente=oferente, rut="1-9", corto=oferente,
                     archivo="g.csv", hash="h", recibido_en="2026-01-01")


def test_global_solo_con_total_cuenta_en_el_neto_y_alerta(tmp_path: Path, recursos: Recursos,
                                                          resultado: Resultado) -> None:
    archivo = tmp_path / "g.csv"
    archivo.write_text(
        "Codigo;Descripcion;Unid;Cantidad;P.U.;Total\n"
        "NB-ALC-PVC-110;PVC sanitario 110;m;10;1.000;10.000\n"
        "NB-ART-INS-000;Instalación global artefactos;gl;;;12.000.000\n"
        "NB-RES-RET-000;Retiro global de residuos;;;;500.000\n"
        ";Total neto;;;;12.510.000\n", encoding="utf-8")
    lineas, declarado, avisos = leer_cotizacion(archivo)
    tipos = {l.descripcion: l.tipo for l in lineas}
    assert tipos["Instalación global artefactos"] == TipoLinea.GLOBAL
    assert tipos["Retiro global de residuos"] == TipoLinea.GLOBAL
    assert tipos["Total neto"] == TipoLinea.SUBTOTAL
    assert neto_ofertado(lineas) == 12_510_000 == declarado and avisos == ()
    cot = Cotizacion(recepcion=_recepcion(), total_declarado=declarado,
                     neto_ofertado=neto_ofertado(lineas),
                     lineas=normalizar(lineas, recursos.diccionario, recursos.catalogo))
    alertas = alertas_global([cot], resultado.itemizado)
    assert (TipoAlerta.GLOBAL, "NB-ART-INS-000") in {(a.tipo, a.codigo) for a in alertas}


def test_falla_del_mapeador_del_modelo_no_rompe_la_lectura(tmp_path: Path) -> None:
    archivo = tmp_path / "raro.csv"
    archivo.write_text("Glosa larga;X;Y;Z;W\nPVC sanitario 110;m;10;1.000;10.000\n", encoding="utf-8")

    def mapeador_roto(_: tuple) -> None:
        raise ValueError("respuesta inválida del modelo")

    lineas, declarado, avisos = leer_cotizacion(archivo, mapeador=mapeador_roto)
    assert lineas == () and declarado is None
    assert "No se encontró una tabla" in avisos[0]


def test_oferta_sin_neto_queda_fuera_del_ranking_sin_romperlo(resultado: Resultado,
                                                              recursos: Recursos) -> None:
    from nextbrick_estudio.ajuste import ajustados
    from nextbrick_estudio.ponderar import ranking

    vacia = Cotizacion(recepcion=_recepcion("Ilegible Ltda"), lineas=(), total_declarado=None,
                       neto_ofertado=0, avisos_lectura=("No se encontró una tabla de precios",))
    cots = (*resultado.cotizaciones, vacia)
    rk = ranking(cots, ajustados(cots, resultado.alertas), resultado.fichas, "precio",
                 recursos.config)
    assert [s.oferente for s in rk.sin_datos] == ["Ilegible Ltda"] and rk.sin_datos[0].razon
    assert "Ilegible Ltda" not in {f.oferente for f in rk.filas}
    assert sorted(f.posicion for f in rk.filas) == [1, 2, 3, 4, 5]


def test_ids_por_contenido_estables_y_seguros_para_url(resultado: Resultado, recursos: Recursos,
                                                       uf) -> None:  # noqa: ANN001
    import re

    from conftest import LICITACION_DEMO

    from nextbrick_estudio.pipeline import procesar

    ids = [a.id for a in resultado.alertas]
    assert len(set(ids)) == len(ids)
    assert all(re.fullmatch(r"[a-z0-9_-]+", i) for i in ids)
    assert "mirador-sanitarias-cantidad_baja-redes-del-pacifico-nb-alc-pvc-110" in ids
    # Un umbral más estricto agrega hallazgos, pero los de antes conservan su id.
    estricto = recursos.model_copy(update={
        "config": recursos.config.model_copy(update={"umbral_cantidad_pct": 2})})
    otros = {a.id for a in procesar(LICITACION_DEMO, estricto, uf).alertas}
    assert set(ids) <= otros and len(otros) > len(ids)
