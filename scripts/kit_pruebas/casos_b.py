"""Licitaciones simples del kit (obra B · Condominio Parque Los Boldos, Biobío, región 08).

Todos los oferentes, RUT y correos son inventados (dominio reservado `.example`)."""

from __future__ import annotations

from kit_pruebas.modelo import Licitacion, Oferta
from kit_pruebas.partidas import B_ELECTRICAS, B_SANITARIAS
from kit_pruebas.rut import rut

APO, ALC, ALL, GAS, CAL = (p.codigo for p in B_SANITARIAS)
INT, SCO, CDE, EMP = (p.codigo for p in B_ELECTRICAS)

NETO_MAS_IVA = "Valores netos, más IVA."

B_SANITARIAS_LIC = Licitacion(
    clave="B-sanitarias", nivel="simple",
    nombre="Instalaciones sanitarias y gas · Condominio Parque Los Boldos (kit)",
    obra="Condominio Parque Los Boldos (ficticio)", region="08",
    especialidad="sanitarias", partidas=B_SANITARIAS,
    precio_comun={GAS: 1.22}, alertas_presupuesto=(GAS,),
    ofertas=(
        Oferta("S1", "cot-1-andalue.xlsx", "Hidráulica Andalué Ltda.", rut(76941203),
               "ventas@andalue.example", "xlsx-estandar", nivel=0.99,
               que_tiene="Excel ordenado, en pesos, neto con filas de neto, IVA y total. "
                         "Condiciones normales. Es la oferta «limpia» de referencia.",
               notas=(NETO_MAS_IVA, "Plazo de ejecución: 120 días.",
                      "Validez de la oferta: 30 días.", "Anticipo 10% contra firma.",
                      "Retención 5% hasta la recepción.",
                      "Forma de pago: estados de pago mensuales.")),
        Oferta("S2", "cot-2-biobio-sur.csv", "Instalaciones Biobío Sur SpA", rut(77318452),
               "cotizaciones@biobiosur.example", "csv-puntoycoma", iva="incluido",
               estilo="sinonimo", nivel=1.01,
               que_tiene="CSV separado por «;», precios CON IVA incluido (filas total neto, "
                         "IVA y total) y descripciones con otro nombre (sinónimos registrados "
                         "en el catálogo del kit).",
               notas=("Precios con IVA incluido.", "Validez 20 días.", "Sin anticipo."),
               espera=(("iva_o_moneda", None),)),
        Oferta("S3", "cot-3-lomas-coloradas.xlsx", "Gasfitería Lomas Coloradas SpA",
               rut(76502817), "presupuestos@lomascoloradas.example", "xlsx-invertida",
               omite=(CAL,), nivel=0.97,
               que_tiene="Excel con las columnas en otro orden (Total primero). No cotiza el "
                         "calefont y lo excluye por escrito; excluye retiro de residuos; "
                         "validez de 7 días y anticipo de 30 %.",
               notas=(NETO_MAS_IVA,
                      "No incluye calefont ionizado 11 L tiro forzado: lo suministra el "
                      "mandante.",
                      "Excluye retiro de residuos a botadero.",
                      "Validez de la oferta: 7 días.", "Anticipo 30% contra firma de contrato.",
                      "Plazo de ejecución: 150 días."),
               espera=(("omision", CAL), ("exclusion", CAL), ("validez_corta", None),
                       ("anticipo_alto", None))),
        Oferta("S4", "cot-4-penco.pdf", "Termofusión Penco Ltda.", rut(78120339),
               "contacto@termofusionpenco.example", "pdf", cantidad={APO: 8}, error_suma=True,
               nivel=1.0,
               que_tiene="PDF con tabla. Cotiza agua potable para 8 departamentos (el estudio "
                         "pide 12) y el total neto declarado no cuadra con la suma de sus "
                         "líneas (una línea mal multiplicada).",
               notas=(NETO_MAS_IVA, "Plazo de ejecución: 4 meses.",
                      "Validez de la oferta: 30 días."),
               espera=(("cantidad_baja", APO),),
               avisos=("cantidad × P.U.", "no da el neto declarado")),
        Oferta("S5", "cot-5-correo-hualqui.xlsx", "Sanitarios Hualqui SpA", rut(76884521),
               "ventas@sanitarioshualqui.example", "xlsx-estandar", por_correo=True,
               nivel=1.02,
               que_tiene="Llega por correo (Postmark) como adjunto. Excel limpio, en pesos.",
               notas=(NETO_MAS_IVA, "Validez de la oferta: 30 días.")),
    ),
)

B_ELECTRICAS_LIC = Licitacion(
    clave="B-electricas", nivel="simple",
    nombre="Instalaciones eléctricas · Condominio Parque Los Boldos (kit)",
    obra="Condominio Parque Los Boldos (ficticio)", region="08",
    especialidad="electricas", partidas=B_ELECTRICAS,
    ofertas=(
        Oferta("E1", "cot-1-pehuen-uf.xlsx", "Electro Pehuén SpA", rut(76733904),
               "ventas@electropehuen.example", "xlsx-uf", moneda="UF", nivel=1.0,
               que_tiene="Excel con precios en UF (P.U. (UF), Total (UF)), neto más IVA.",
               notas=("Valores netos en UF, más IVA.", "Plazo de ejecución: 100 días.",
                      "Validez de la oferta: 30 días."),
               espera=(("iva_o_moneda", None),)),
        Oferta("E2", "cot-2-tumbes.xlsx", "Montajes Eléctricos Tumbes Ltda.", rut(77452610),
               "estudios@tumbes.example", "xlsx-recargos", recargos=(0.10, 0.05), nivel=0.87,
               que_tiene="Excel con P.U. a costo directo, subtotales por grupo y filas de "
                         "gastos generales (10 %) y utilidades (5 %) antes del neto.",
               notas=(NETO_MAS_IVA, "Validez de la oferta: 45 días.",
                      "Reajuste: precios fijos, sin reajuste.")),
        Oferta("E3", "cot-3-quiriquina.csv", "Instalaciones Quiriquina SpA", rut(76219085),
               "contacto@quiriquina.example", "csv-coma", globales=(INT,), nivel=1.01,
               que_tiene="CSV separado por comas (con comillas). Cotiza la instalación interior "
                         "como un global (1 gl) sin desglose por departamento.",
               notas=(NETO_MAS_IVA, "Plazo de ejecución: 90 días.",
                      "Boleta de garantía de fiel cumplimiento 5%."),
               espera=(("global_sin_desglose", INT),)),
        Oferta("E4", "cot-4-hualpen.xlsx", "Redes y Corrientes Hualpén Ltda.", rut(77905146),
               "ventas@hualpen-redes.example", "xlsx-estandar", precio={CDE: 2.4}, nivel=0.99,
               extra=(("Arriendo de alzahombre para trabajos en altura", "un", 2, 9.0),),
               que_tiene="Excel en pesos. Corrientes débiles a 2,4 veces el precio normal y una "
                         "partida que el estudio no pide (arriendo de alzahombre).",
               notas=(NETO_MAS_IVA, "Validez de la oferta: 30 días."),
               espera=(("precio_fuera_de_rango", CDE), ("codigo_dudoso", None))),
        Oferta("E5", "cot-5-correo-chiguayante.xlsx", "Eléctrica Chiguayante SpA",
               rut(76640277), "ventas@electricachiguayante.example", "xlsx-estandar",
               por_correo=True, nivel=0.98,
               que_tiene="Llega por correo (Postmark) como adjunto. Excel limpio, en pesos.",
               notas=(NETO_MAS_IVA, "Validez de la oferta: 30 días.")),
    ),
)
