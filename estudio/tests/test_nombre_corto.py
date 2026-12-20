"""Nombre corto del oferente desde su razón social."""

from __future__ import annotations

import pytest

from nextbrick_estudio.modelos import Recepcion
from nextbrick_estudio.nombre_corto import nombre_corto


@pytest.mark.parametrize(("razon", "corto"), [
    ("TRANSPORTES LOGISTICOS CONCEPCION LIMITADA", "Transportes Logísticos Concepción"),
    ("COMERCIALIZADORA NUEVO DÍA SPA", "Nuevo Día"),
    ("MULTIFER SPA", "Multifer"),
    ("MOSIL LIMITADA", "Mosil"),
    ("PROAC SPA", "PROAC"),
    ("OSAN SPA", "OSAN"),
    ("CONSTRUCTORA E INMOBILIARIA EGC SPA", "Constructora e Inmobiliaria EGC"),
    ("Comercial Ferretera Sur Ltda.", "Ferretera Sur"),
    ("COMERCIAL E INVERSIONES JAÑA SPA", "Inversiones Jaña"),
    ("Servicios Andes E.I.R.L.", "Servicios Andes"),
    ("CONSTRUCTORA C.VIGAL SPA", "Constructora C.Vigal"),
    ("MT SERVICIOS SPA", "MT Servicios"),
    ("Térmica Llaima Ltda.", "Térmica Llaima"),
    ("Climatérmica Cautín SpA", "Climatérmica Cautín"),
    ("Constructora Andes S.A.", "Constructora Andes"),
    ("Empresa individual 1", "Empresa individual 1"),
    ("SPA", "SPA"),  # solo la forma societaria: no queda otra cosa que mostrar
])
def test_nombre_corto(razon: str, corto: str) -> None:
    assert nombre_corto(razon) == corto


def test_recepcion_sin_corto_propio_lo_deriva_y_respeta_uno_dado() -> None:
    base = {"licitacion_id": "x", "rut": "1-9", "archivo": "a.csv", "hash": "h",
            "recibido_en": "2026-12-19"}
    assert Recepcion(**base, oferente="PROAC SPA", corto="PROAC SPA").corto == "PROAC"
    assert Recepcion(**base, oferente="PROAC SPA", corto="Pro").corto == "Pro"
