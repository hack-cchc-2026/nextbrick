"""Tabla de la demo «Alto Maule · Eléctricas» (datos sintéticos, región del Maule).

Segunda licitación de la demo, para mostrar que el motor no está hecho a la medida de un caso:
otra especialidad (instalaciones eléctricas), otra región (07) y otros cuatro oferentes, todos
inventados. Oferentes en orden: Faradio Montajes (FM), Ohmnia Eléctrica (OE),
Voltamar Instalaciones (VI), Ampere Lontué (AL).

La historia: Voltamar es la más barata en papel porque midió menos conductor y menos enchufes y
no cotizó la malla de tierra; con el precio ajustado pasa Faradio. Ohmnia cobra el tablero de
departamento muy sobre lo ya pagado, y Ampere duplica las luminarias y escribe una línea de
conductor que el diccionario no conoce (queda dudosa para una persona).

Condiciones comerciales: Faradio limpias; Ohmnia pide 25 % de anticipo; Voltamar vence en 10 días
y pide 100 días (el estudio fija 90); Ampere excluye la declaración TE1 que el itemizado pide.

Moneda e IVA: Faradio cotiza con IVA incluido y Ampere en UF (mismos montos netos). El motor
los lleva a neto en CLP antes de comparar, así que el ranking no cambia; cada caso queda como
hallazgo `iva_o_moneda` para que una persona lo vea y confirme.
"""

from __future__ import annotations

LICITACION = {"id": "alto-maule-electricas", "nombre": "Eléctricas", "obra": "Alto Maule",
              "region": "07", "comuna": "Talca", "ficticio": True,
              "plazo_dias": 90, "adjudicacion_probable": "2027-01-15"}
ESPECIALIDAD = "Instalaciones eléctricas"
SIN_CODIGO = frozenset({"NB-ESC-ACE-000", "NB-PRU-ELE-000"})

_COMUN = {"obra": LICITACION["obra"], "especialidad": ESPECIALIDAD}
OFERENTES = (
    {"clave": "FM", "oferente": "Faradio Montajes", "corto": "Faradio",
     "rut": "76.606.606-6", "archivo": "FM-cotizacion-0087.xlsx", "factor": 0.96,
     "formato": "limpia_con_iva", "recibido_en": "2026-12-16T10:05:00-03:00",
     "condiciones": ("Plazo de ejecución: 90 días corridos.",
                     "Validez de la oferta: 60 días.",
                     "Forma de pago: estados de pago mensuales contra avance.",
                     "Anticipo 10%.",
                     "Retención 5% hasta la recepción.",
                     "Reajuste según UF.",
                     "Valores con IVA incluido."),
     **_COMUN},
    {"clave": "OE", "oferente": "Ohmnia Eléctrica", "corto": "Ohmnia",
     "rut": "77.707.707-7", "archivo": "OHMNIA-P-1120.csv", "factor": 1.04,
     "formato": "csv_chileno", "razon_social": "Ohmnia Eléctrica SpA", "numero": "1120",
     "recibido_en": "2026-12-16T15:48:00-03:00",
     "condiciones": ("Plazo de ejecución: 85 días corridos.",
                     "Validez de la oferta: 45 días.",
                     "Forma de pago: anticipo 25% y saldo en estados de pago mensuales.",
                     "Sin reajuste.",
                     "Valores no incluyen IVA."),
     **_COMUN},
    {"clave": "VI", "oferente": "Voltamar Instalaciones", "corto": "Voltamar",
     "rut": "76.808.808-8", "archivo": "VOLTAMAR COT 77.xlsx", "factor": 1.00,
     "formato": "con_titulos", "razon_social": "VOLTAMAR INSTALACIONES LTDA.", "numero": "77",
     "recibido_en": "2026-12-17T09:30:00-03:00",
     "condiciones": ("Plazo de ejecución: 100 días corridos.",
                     "Forma de pago: estados de pago mensuales contra avance.",
                     "Sin anticipo.",
                     "Reajuste según IPC.",
                     "Valores netos, más IVA."),
     "validez": "Validez: 10 días", **_COMUN},
    {"clave": "AL", "oferente": "Ampere Lontué", "corto": "Ampere",
     "rut": "78.909.909-9", "archivo": "ampere_lontue_ppto.xlsx", "factor": 1.02,
     "formato": "por_secciones_uf", "razon_social": "Ampere Lontué Ltda.",
     "secciones": ("CANALIZACIONES Y CONDUCTORES", "TABLEROS, ARTEFACTOS Y PRUEBAS"),
     "recibido_en": "2026-12-18T12:15:00-03:00",
     "condiciones": ("Plazo de ejecución: 90 días corridos.",
                     "Validez de la oferta: 30 días.",
                     "Forma de pago: estados de pago mensuales contra avance.",
                     "Anticipo 10%.",
                     "Excluye: trámites y declaración TE1 ante la SEC, empalme eléctrico.",
                     "Valores netos, más IVA."),
     **_COMUN},
)

# codigo, nombre, unidad, cantidad del itemizado, P.U. base CLP, pilar, textos (FM, OE, VI, AL)
PARTIDAS = (
    ("NB-CAN-PVC-020", "Canalización conduit PVC 20 mm", "m", 5200, 1850, None, (
        "Canalización tubo conduit PVC 20 mm", "Conduit PVC 20mm", "CANALIZ. PVC Ø20",
        "Ducto PVC 20 mm embutido")),
    ("NB-CAN-PVC-025", "Canalización conduit PVC 25 mm", "m", 2600, 2300, None, (
        "Canalización tubo conduit PVC 25 mm", "Conduit PVC 25mm", "CANALIZ. PVC Ø25",
        "Ducto PVC 25 mm embutido")),
    ("NB-CAN-EMT-032", "Canalización EMT 32 mm a la vista", "m", 420, 6900, None, (
        "Canalización EMT 32 mm a la vista", "Tuberia EMT 32", "CANALIZ. EMT Ø32 SOBREPUESTA",
        "Ducto metálico EMT 32 mm")),
    ("NB-CON-CU-025", "Conductor cobre 2,5 mm² (enchufes)", "m", 14800, 720, None, (
        "Conductor Cu THHN 2,5 mm²", "Cable 2,5 mm2 THHN", "COND. CU 2,5 MM2",
        "Cableado 2,5 mm² circuitos de enchufes")),
    ("NB-CON-CU-040", "Conductor cobre 4 mm² (cocina y calefón)", "m", 6200, 1050, None, (
        "Conductor Cu THHN 4 mm²", "Cable 4 mm2 THHN", "COND. CU 4 MM2",
        "Cableado 4 mm² circuitos de fuerza")),
    ("NB-ALI-CU-016", "Alimentador cobre 16 mm²", "m", 950, 5400, None, (
        "Alimentador Cu 16 mm²", "Alimentador 16 mm2", "ALIMENTADOR CU 16 MM2",
        "Alimentadores 16 mm² a tableros")),
    ("NB-ENC-CEN-000", "Centro de enchufe", "un", 980, 14500, None, (
        "Centro de enchufe 10/16 A", "Centros enchufe", "CENTROS DE ENCHUFE",
        "Punto de enchufe instalado")),
    ("NB-ILU-CEN-000", "Centro de iluminación", "un", 760, 13800, None, (
        "Centro de iluminación", "Centros alumbrado", "CENTROS DE ALUMBRADO",
        "Punto de iluminación instalado")),
    ("NB-TAB-DIS-000", "Tablero de distribución de departamento", "un", 48, 210000, None, (
        "Tablero distribución departamento", "Tablero depto", "TABLERO DISTRIBUCIÓN DPTO.",
        "Tablero eléctrico por departamento")),
    ("NB-TAB-GEN-000", "Tablero general de servicios comunes", "un", 4, 2400000, None, (
        "Tablero general servicios comunes", "Tablero general SSCC", "T.G. SERVICIOS COMUNES",
        "Tablero general de comunes")),
    ("NB-TIE-MAL-000", "Malla de puesta a tierra", "un", 2, 850000, None, (
        "Malla de puesta a tierra", "Malla tierra", None, "Sistema de puesta a tierra")),
    ("NB-LUM-LED-018", "Luminaria LED 18 W espacios comunes", "un", 220, 32000, None, (
        "Luminaria LED 18 W espacios comunes", "Equipo LED 18W", "LUMINARIA LED 18W",
        "Luminarias LED 18 W pasillos")),
    ("NB-ESC-ACE-000", "Escalerilla portaconductores", "m", 380, 15500, None, (
        "Escalerilla portaconductores galvanizada", "Escalerilla", "ESCALERILLA PORTACONDUCTORES",
        "Bandeja portacables")),
    ("NB-PRU-ELE-000", "Pruebas, mediciones y declaración TE1", "un", 48, 28000, None, (
        "Pruebas, mediciones y declaración TE1", "Pruebas y TE1", "MEDICIONES Y TRAMITACIÓN TE1",
        "Certificación y pruebas eléctricas")),
    ("NB-RES-RET-000", "Retiro de residuos a botadero autorizado", "m3", 60, 18500,
     "medio_ambiente", (
        "Retiro de residuos a botadero autorizado", "Retiro de escombros",
        "RETIRO DE RESIDUOS", "Retiro de excedentes y residuos")),
)

# Lo que el oferente escribió de verdad cuando no calza con el diccionario semilla (paso 03):
# la línea queda dudosa para una persona.
TEXTOS_COTIZACION = {("NB-CON-CU-040", "AL"): "Conductor cobre libre de halógeno"}

CANTIDADES = {
    "NB-CON-CU-025": {"FM": 14800, "OE": 15120, "VI": 8200, "AL": 14650},
    "NB-ENC-CEN-000": {"FM": 980, "OE": 984, "VI": 520, "AL": 976},
    "NB-LUM-LED-018": {"FM": 220, "OE": 222, "VI": 218, "AL": 440},
}
PRECIOS = {("NB-TAB-DIS-000", "OE"): 540000}
GLOBALES: frozenset[tuple[str, str]] = frozenset()

UNIDADES = {
    "FM": {"m": "m", "m3": "m3", "un": "un", "kg": "kg", "gl": "gl"},
    "OE": {"m": "mt", "m3": "m3", "un": "c/u", "kg": "kg", "gl": "gl"},
    "VI": {"m": "ML", "m3": "M3", "un": "UN", "kg": "KG", "gl": "GL"},
    "AL": {"m": "ml", "m3": "m³", "un": "Ud", "kg": "kg", "gl": "gl"},
}

OBRAS_HISTORIA = ("Condominio Las Rastras", "Edificio Plaza Talca", "Villa Río Claro",
                  "Torre Alameda Curicó", "Parque Linares")
