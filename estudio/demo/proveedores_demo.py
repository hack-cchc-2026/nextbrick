"""Fichas sintéticas de proveedores (PPC y CNC del Last Planner, cierres de contrato).

Hidro Norte (sanitarias) y Ampere Lontué (eléctricas) no aparecen: son los oferentes sin
historia con la empresa.
"""

from __future__ import annotations

_LPS = {"texto": "Reuniones semanales de obra (Last Planner System) · dato sintético", "url": None}
_CIERRES = {"texto": "Cierres de contrato de obras anteriores · dato sintético", "url": None}
_MUTUAL = {"texto": "Certificado de tasa de accidentabilidad de su mutualidad · dato sintético",
           "url": None}
_DT = {"texto": "Certificado F30-1, Dirección del Trabajo · dato sintético",
       "url": "https://www.dt.gob.cl"}


def _ficha(nombre: str, ppc: float, semanas: int, cnc: list[tuple[str, int]],
           contratos: list[dict], tasa: float, f30: bool) -> dict:
    return {
        "nombre": nombre, "ficticio": True,
        "ppc": {"valor": ppc, "semanas": semanas, "fuente": _LPS},
        "cnc": [{"causa": c, "semanas": n} for c, n in cnc],
        "contratos": contratos, "fuente_contratos": _CIERRES,
        "accidentabilidad": {"tasa": tasa, "fuente": _MUTUAL},
        "f30_1": {"vigente": f30, "fecha": "2026-12-01", "fuente": _DT},
    }


PROVEEDORES = {
    "76.111.111-1": _ficha(
        "Sanitaria Cordillera", 86, 30, [("clima", 2), ("falta de información", 2)],
        [{"obra": "Edificio Costanera", "aumento_pct": 0, "atraso_dias": 0},
         {"obra": "Parque Quilpué", "aumento_pct": 0, "atraso_dias": 0},
         {"obra": "Condominio Los Aromos", "aumento_pct": 0, "atraso_dias": 0}],
        2.1, True),
    "76.333.333-3": _ficha(
        "Redes del Pacífico", 64, 25,
        [("falta de mano de obra", 5), ("falta de material", 3), ("falta de información", 1)],
        [{"obra": "Condominio Los Aromos", "aumento_pct": 14, "atraso_dias": 0,
          "partidas_con_aumento": ["NB-ALC-PVC-110", "NB-APF-PPR-032"]},
         {"obra": "Torre Bahía", "aumento_pct": 9, "atraso_dias": 21,
          "partidas_con_aumento": ["NB-ALC-PVC-110"]},
         {"obra": "Centro Médico Norte", "aumento_pct": 0, "atraso_dias": 0}],
        3.8, True),
    "78.444.444-4": _ficha(
        "Instala Sur", 74, 12, [("falta de equipos", 2), ("clima", 1)],
        [{"obra": "Torre Bahía", "aumento_pct": 0, "atraso_dias": 12}],
        3.0, True),
    "76.555.555-5": _ficha(
        "Aqua Montaje", 78, 20, [("falta de material", 2)],
        [{"obra": "Centro Médico Norte", "aumento_pct": 0, "atraso_dias": 0},
         {"obra": "Edificio Costanera", "aumento_pct": 0, "atraso_dias": 0}],
        2.4, True),
    # Licitación «Alto Maule · Eléctricas» (región 07)
    "76.606.606-6": _ficha(
        "Faradio Montajes", 85, 28, [("clima", 1), ("falta de información", 2)],
        [{"obra": "Edificio Plaza Talca", "aumento_pct": 0, "atraso_dias": 0},
         {"obra": "Villa Río Claro", "aumento_pct": 0, "atraso_dias": 0}],
        1.9, True),
    "77.707.707-7": _ficha(
        "Ohmnia Eléctrica", 82, 18, [("falta de material", 2)],
        [{"obra": "Parque Linares", "aumento_pct": 0, "atraso_dias": 0}],
        2.6, True),
    "76.808.808-8": _ficha(
        "Voltamar Instalaciones", 63, 22,
        [("falta de mano de obra", 4), ("falta de material", 3)],
        [{"obra": "Condominio Las Rastras", "aumento_pct": 12, "atraso_dias": 0,
          "partidas_con_aumento": ["NB-CON-CU-025", "NB-ENC-CEN-000"]},
         {"obra": "Torre Alameda Curicó", "aumento_pct": 8, "atraso_dias": 15,
          "partidas_con_aumento": ["NB-CON-CU-025"]}],
        4.1, True),
}
