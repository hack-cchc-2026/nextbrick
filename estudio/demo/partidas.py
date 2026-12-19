"""Tabla de la demo «Mirador del Puerto · Sanitarias» (datos sintéticos).

Oferentes en orden: Sanitaria Cordillera (SC), Hidro Norte (HN), Redes del Pacífico (RDP),
Instala Sur (IS), Aqua Montaje (AM). Las cantidades y precios marcados en `HISTORIA` son los
de la historia de la demo; el resto se genera con una variación chica y reproducible.
"""

from __future__ import annotations

OFERENTES = (
    {"clave": "SC", "oferente": "Sanitaria Cordillera", "corto": "Cordillera",
     "rut": "76.111.111-1", "archivo": "COT-SC-2026-118.xlsx", "factor": 1.00,
     "recibido_en": "2026-12-15T09:12:00-03:00",
     "condiciones": ("Plazo de ejecución: 110 días corridos desde la entrega de terreno.",
                     "Validez de la oferta: 45 días.",
                     "Forma de pago: estados de pago mensuales contra avance, a 30 días.",
                     "Anticipo 10% contra boleta de garantía por el mismo monto.",
                     "Retención 5% hasta la recepción provisoria.",
                     "Boleta de garantía de fiel cumplimiento 5% del contrato.",
                     "Valores en UF, reajuste según UF a la fecha de cada estado de pago.",
                     "Valores netos, más IVA.")},
    {"clave": "HN", "oferente": "Hidro Norte", "corto": "Hidro Norte",
     "rut": "77.222.222-2", "archivo": "HN-2291.csv", "factor": 1.06,
     "recibido_en": "2026-12-15T11:40:00-03:00",
     "condiciones": ("Plazo de ejecución: 120 días corridos.",
                     "Validez de la oferta: 30 días.",
                     "Forma de pago: estados de pago quincenales contra avance.",
                     "Sin anticipo.",
                     "Precios fijos en pesos, sin reajuste.",
                     "Valores no incluyen IVA.")},
    {"clave": "RDP", "oferente": "Redes del Pacífico", "corto": "Redes",
     "rut": "76.333.333-3", "archivo": "COT-RDP-0412.xlsx", "factor": 1.03,
     "recibido_en": "2026-12-16T08:05:00-03:00",
     "condiciones": ("Plazo de ejecución: 115 días corridos.",
                     "Forma de pago: estados de pago mensuales contra avance.",
                     "Anticipo 10% a la firma del contrato.",
                     "No incluye retiro de escombros ni transporte a botadero.",
                     "Reajuste mensual según IPC.",
                     "Valores netos, más IVA."),
     "validez": "Validez: 7 días"},
    {"clave": "IS", "oferente": "Instala Sur", "corto": "Instala Sur",
     "rut": "78.444.444-4", "archivo": "ppto IS.xlsx", "factor": 0.93,
     "recibido_en": "2026-12-16T17:30:00-03:00",
     "condiciones": ("Plazo de ejecución: 150 días corridos.",
                     "Validez de la oferta: 30 días.",
                     "Forma de pago: estados de pago mensuales contra avance, retención 5%.",
                     "Anticipo 15% contra boleta de garantía.",
                     ("La rotura y reposición de pavimentos existentes la coordinará el mandante "
                      "con la inspección técnica de obra."))},
    {"clave": "AM", "oferente": "Aqua Montaje", "corto": "Aqua",
     "rut": "76.555.555-5", "archivo": "AM_presup_v2.xlsx", "factor": 1.08,
     "recibido_en": "2026-12-17T10:20:00-03:00",
     "condiciones": ("Plazo de ejecución: 120 días corridos.",
                     "Validez de la oferta: 30 días.",
                     "Forma de pago: 30% de anticipo a la firma y saldo en estados de pago mensuales.",
                     "Boleta de garantía de fiel cumplimiento 10% del contrato.",
                     "Precios fijos, sin reajuste.",
                     "Valores netos, más IVA.")},
)

# Condiciones comerciales (notas bajo la tabla): Cordillera limpias; Redes excluye el retiro de
# escombros (además lo omite) y su oferta vence en 7 días; Instala Sur pide 150 días (el estudio
# fija 120) y deja una nota en prosa sobre pavimentos; Aqua pide 30 % de anticipo.

# codigo, nombre, unidad, cantidad del itemizado, P.U. base CLP, pilar, textos (SC, HN, RDP, IS, AM)
PARTIDAS = (
    ("NB-EXC-ZAN-000", "Excavación de zanjas", "m3", 820, 14500, None, (
        "Excavación de zanjas en terreno semiduro", "Excavacion zanja", "Excav. zanjas p/ redes",
        "Excavación manual y mecánica de zanjas", "Excavación en zanja")),
    ("NB-REL-ZAN-000", "Relleno compactado de zanjas", "m3", 760, 12800, None, (
        "Relleno compactado de zanjas", "Relleno y compactacion zanjas", "Relleno compactado",
        "Relleno de zanjas con material seleccionado", "Rellenos compactados en zanja")),
    ("NB-ALC-PVC-110", "Cañería PVC 110 mm alcantarillado", "m", 2409, 9720, None, (
        "Tubería PVC sanitario D=110 mm", "Cañeria PVC 110 alcantarillado",
        "Tub. PVC Ø110 aguas servidas", "Red alcantarillado PVC 110 mm", "PVC sanitario 110")),
    ("NB-ALC-PVC-075", "Cañería PVC 75 mm alcantarillado", "m", 1350, 6400, None, (
        "Tubería PVC sanitario D=75 mm", "Cañeria PVC 75 alcantarillado",
        "Tub. PVC Ø75 aguas servidas", "Red alcantarillado PVC 75 mm", "PVC sanitario 75")),
    ("NB-APF-PPR-032", "Cañería PPR 32 mm agua fría", "m", 4106, 5720, None, (
        "Tubería PPR 32 mm agua fría", "Cañeria PPR 32 AF", "Tub. PPR Ø32 agua potable fría",
        "Red agua fría PPR 32", "Termofusión PPR 32 fría")),
    ("NB-APF-PPR-025", "Cañería PPR 25 mm agua fría", "m", 2200, 4800, None, (
        "Tubería PPR 25 mm agua fría", "Cañeria PPR 25 AF", "Tub. PPR Ø25 agua potable fría",
        "Red agua fría PPR 25", "Termofusión PPR 25 fría")),
    ("NB-APF-PPR-020", "Cañería PPR 20 mm agua fría", "m", 3600, 4000, None, (
        "Tubería PPR 20 mm agua fría", "Cañeria PPR 20 AF", "Tub. PPR Ø20 agua potable fría",
        "Red agua fría PPR 20", "Termofusión PPR 20 fría")),
    ("NB-APC-PPR-020", "Cañería PPR 20 mm agua caliente", "m", 3100, 4400, None, (
        "Tubería PPR 20 mm agua caliente", "Cañeria PPR 20 AC", "Tub. PPR Ø20 agua caliente",
        "Red agua caliente PPR 20", "Termofusión PPR 20 caliente")),
    ("NB-MED-CU-032", "Cañería cobre 32 mm batería de medidores", "m", 61, 23220, None, (
        "Cañería cobre tipo L 32 mm medidores", "Cobre 32 medidores",
        "Tub. Cu Ø32 batería medidores", "Red medidores cobre 32", "Cobre tipo L 32 mm")),
    ("NB-RSE-ACE-100", "Red seca acero 100 mm", "m", 180, 52004, None, (
        "Red seca acero D=100 mm", "Cañeria acero 100 red seca", "Tub. acero Ø100 red incendio",
        "Red seca acero 100", "Acero galvanizado 100 red seca")),
    ("NB-SOP-ACE-000", "Soportes y fijaciones metálicas", "kg", 2400, 3300, None, (
        "Soportes y fijaciones metálicas", "Soporteria", "Soportes de cañerías",
        "Fijaciones y soportes", "Soportación metálica")),
    ("NB-CAM-HOR-060", "Cámara de inspección domiciliaria", "un", 48, 385000, None, (
        "Cámara de inspección domiciliaria", "Camaras inspeccion", "Cámaras de inspección (CI)",
        "Cámara inspección hormigón", "Cámaras de inspección")),
    ("NB-ART-INS-000", "Artefactos sanitarios instalados", "un", 412, 31300, None, (
        "Instalación de artefactos sanitarios", "Artefactos sanitarios instalados",
        "Inst. artefactos", "Suministro e instalación de artefactos sanitarios",
        "Montaje artefactos sanitarios")),
    ("NB-PRU-HID-000", "Pruebas hidráulicas y de estanqueidad", "un", 36, 95000, None, (
        "Pruebas hidráulicas y de estanqueidad", "Pruebas de presion", "Pruebas de redes",
        "Pruebas hidráulicas", "Pruebas y certificación de redes")),
    ("NB-RES-RET-000", "Retiro de residuos a botadero autorizado", "m3", 140, 18500,
     "medio_ambiente", (
        "Retiro de residuos y escombros a botadero autorizado", "Retiro de escombros", None,
        "Retiro de excedentes y residuos", "Gestión y retiro de residuos")),
)

# La historia de la demo: (codigo, oferente) → cantidad y/o P.U. fijos.
CANTIDADES = {
    "NB-ALC-PVC-110": {"SC": 2409, "HN": 2568, "RDP": 912, "IS": 2308, "AM": 2410},
    "NB-APF-PPR-032": {"SC": 4107, "HN": 4338, "RDP": 3010, "IS": 3990, "AM": 4105},
    "NB-MED-CU-032": {"SC": 61, "HN": 62, "RDP": 60, "IS": 61, "AM": 228},
    "NB-ART-INS-000": {"SC": 412, "HN": 412, "RDP": 412, "IS": 1, "AM": 412},
}
PRECIOS = {
    ("NB-ALC-PVC-110", "RDP"): 9429,
    ("NB-APF-PPR-032", "RDP"): 5548,
    ("NB-MED-CU-032", "AM"): 25077,
    ("NB-RSE-ACE-100", "HN"): 135200,
    ("NB-ART-INS-000", "IS"): 12892890,
}
GLOBALES = {("NB-ART-INS-000", "IS")}
# Lo que el oferente escribió de verdad cuando no calza con el diccionario semilla (paso 03):
# la línea queda dudosa para una persona.
TEXTOS_COTIZACION = {("NB-ALC-PVC-075", "AM"): "Tubería sanitaria tipo pesado"}

UNIDADES = {  # cómo escribe cada oferente las unidades
    "SC": {"m": "m", "m3": "m3", "un": "un", "kg": "kg", "gl": "gl"},
    "HN": {"m": "mts", "m3": "m3", "un": "c/u", "kg": "kg", "gl": "gl"},
    "RDP": {"m": "ML", "m3": "M3", "un": "UN", "kg": "KG", "gl": "GL"},
    "IS": {"m": "ml", "m3": "m³", "un": "und", "kg": "kg", "gl": "gl"},
    "AM": {"m": "m", "m3": "m3", "un": "Ud", "kg": "kg", "gl": "gl"},
}

OBRAS_HISTORIA = ("Condominio Los Aromos", "Torre Bahía", "Centro Médico Norte",
                  "Edificio Costanera", "Parque Quilpué")
# Acero 100: la mediana histórica es $52.004 en UF de hoy; Hidro Norte cobra $135.200 (+160 %).
ACERO_100_FACTORES = (0.9545, 0.9903, 1.0, 1.0268, 1.0553)
