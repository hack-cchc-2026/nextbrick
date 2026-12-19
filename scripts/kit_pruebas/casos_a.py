"""Licitaciones media y compleja del kit (obra A · Edificio Mirador Los Aromos, Ñuñoa, región 13).

Todos los oferentes, RUT y correos son inventados (dominio reservado `.example`)."""

from __future__ import annotations

from kit_pruebas.modelo import Licitacion, Oferta
from kit_pruebas.partidas import A_SANITARIAS, A_TERMINACIONES
from kit_pruebas.rut import rut

APO, ALC, ALL, GAS, CAL, BOM, INC, PEL = (p.codigo for p in A_SANITARIAS)
_T = {p.item: p.codigo for p in A_TERMINACIONES}
POR60, PIN, VEN, MCO, ART = _T["4.4"], _T["4.8"], _T["4.10"], _T["4.13"], _T["4.15"]
_M2 = tuple(p.codigo for p in A_TERMINACIONES if p.unidad == "m2")
_ML = tuple(p.codigo for p in A_TERMINACIONES if p.unidad == "ml")
_UN = tuple(p.codigo for p in A_TERMINACIONES if p.unidad == "un")

NETO_MAS_IVA = "Valores netos, más IVA."

A_SANITARIAS_LIC = Licitacion(
    clave="A-sanitarias", nivel="media",
    nombre="Instalaciones sanitarias y gas · Edificio Mirador Los Aromos (kit)",
    obra="Edificio Mirador Los Aromos (ficticio)", region="13",
    especialidad="sanitarias", partidas=A_SANITARIAS,
    ofertas=(
        Oferta("AS1", "cot-1-cordillera.xlsx", "Sanitarias Cordillera Ltda.", rut(76358014),
               "estudios@sanitariascordillera.example", "xlsx-codigo", nivel=1.0,
               que_tiene="Excel con columna «Código NB» (el código manda sobre el texto), en "
                         "pesos y neto. Oferta limpia de referencia.",
               notas=(NETO_MAS_IVA, "Plazo de ejecución: 12 meses.",
                      "Validez de la oferta: 30 días.", "Anticipo 10%.")),
        Oferta("AS2", "cot-2-macul-uf-iva.xlsx", "Aguas y Gas Macul SpA", rut(77066312),
               "ventas@aguasygasmacul.example", "xlsx-uf", moneda="UF", iva="incluido",
               nivel=1.02,
               que_tiene="Excel en UF y con IVA incluido (filas total neto, IVA y total): hay "
                         "que convertir a pesos y sacar el IVA.",
               notas=("Valores en UF, IVA incluido.", "Validez de la oferta: 30 días."),
               espera=(("iva_o_moneda", None),)),
        Oferta("AS3", "cot-3-presion-andina.pdf", "Presión Andina Ltda.", rut(76987431),
               "propuestas@presionandina.example", "pdf", nivel=0.98,
               extra=(("Sello cortafuego en pasadas de shafts", "gl", 1, 180.0),),
               que_tiene="PDF con tabla y condiciones completas (plazo, forma de pago, "
                         "retención, boleta de garantía, reajuste UF). Agrega una partida que "
                         "el estudio no pide (sello cortafuego).",
               notas=(NETO_MAS_IVA, "Plazo de ejecución: 10 meses.",
                      "Forma de pago: estados de pago mensuales a 30 días.",
                      "Retención 10% hasta la recepción definitiva.",
                      "Boleta de garantía 5% del contrato.",
                      "Precios reajustables según UF.", "Validez de la oferta: 45 días."),
               espera=(("codigo_dudoso", None),)),
        Oferta("AS4", "cot-4-nuble-norte.xlsx", "Instalaciones Ñuble Norte SpA", rut(77201598),
               "contacto@nublenorte.example", "xlsx-estandar", cantidad={ALC: 140}, nivel=1.01,
               textos={BOM: "Equipo hidropack con estanque de acumulación"},
               que_tiene="Excel en pesos. Llama a la sala de bombas con un nombre que el "
                         "catálogo no conoce (hasta que alguien confirme su código, la sala "
                         "de bombas figura omitida) y cotiza alcantarillado para 140 "
                         "departamentos (el estudio pide 108).",
               notas=(NETO_MAS_IVA, "Validez de la oferta: 30 días."),
               espera=(("codigo_dudoso", None), ("omision", BOM), ("cantidad_alta", ALC))),
        Oferta("AS5", "cot-5-maipo.csv", "Fluidos Maipo Ltda.", rut(76615229),
               "ventas@fluidosmaipo.example", "csv-puntoycoma", precio={CAL: 2.3}, nivel=0.97,
               que_tiene="CSV en pesos. Calefont a 2,3 veces el precio normal, deja el retiro "
                         "de residuos por cuenta del mandante y pide 25 % de anticipo.",
               notas=(NETO_MAS_IVA,
                      "Retiro de residuos y escombros será por cuenta del mandante.",
                      "Anticipo 25% contra firma.", "Validez de la oferta: 20 días."),
               espera=(("precio_fuera_de_rango", CAL), ("anticipo_alto", None))),
        Oferta("AS6", "cot-6-correo-pudahuel.xlsx", "Hidráulica Pudahuel SpA", rut(76473186),
               "ventas@hidraulicapudahuel.example", "xlsx-estandar", por_correo=True,
               nivel=1.03,
               que_tiene="Llega por correo (Postmark) como adjunto. Excel limpio, en pesos.",
               notas=(NETO_MAS_IVA, "Validez de la oferta: 30 días.")),
    ),
)

A_TERMINACIONES_LIC = Licitacion(
    clave="A-terminaciones", nivel="compleja",
    nombre="Terminaciones · Edificio Mirador Los Aromos (kit)",
    obra="Edificio Mirador Los Aromos (ficticio)", region="13",
    especialidad="terminaciones", partidas=A_TERMINACIONES,
    ofertas=(
        Oferta("T1", "cot-1-nunoa-multihoja.xlsx", "Terminaciones Ñuñoa SpA", rut(76829547),
               "estudios@terminacionesnunoa.example", "xlsx-multihoja", recargos=(0.12, 0.06),
               nivel=0.85,
               que_tiene="Excel con dos hojas (Resumen y Detalle). El detalle va por capítulos "
                         "con subtotales, gastos generales 12 %, utilidades 6 %, total neto, "
                         "IVA y total. Oferta limpia de referencia.",
               notas=(NETO_MAS_IVA, "Plazo de ejecución: 14 meses.",
                      "Validez de la oferta: 30 días.", "Anticipo 15%.",
                      "Retención 5%.")),
        Oferta("T2", "cot-2-quilin.csv", "Revestimientos Quilín Ltda.", rut(77543019),
               "ventas@quilin.example", "csv-puntoycoma", estilo="sinonimo", nivel=1.0,
               unidades={"m2": "m²", "ml": "m", "un": "und"}, globales=(ART,),
               que_tiene="CSV con descripciones propias (sinónimos registrados), unidades "
                         "escritas distinto (m², m en vez de ml, und) y los artefactos "
                         "sanitarios como un global sin desglose.",
               notas=(NETO_MAS_IVA, "Validez de la oferta: 30 días."),
               espera=(("global_sin_desglose", ART),)),
        Oferta("T3", "cot-3-penalolen-uf.xlsx", "Acabados Peñalolén SpA", rut(76390872),
               "propuestas@acabadospenalolen.example", "xlsx-uf", moneda="UF", error_suma=True,
               nivel=1.01,
               que_tiene="Excel en UF con un error de suma: una línea no da cantidad × P.U. y "
                         "el total neto no cuadra.",
               notas=("Valores netos en UF, más IVA.", "Validez de la oferta: 30 días."),
               espera=(("iva_o_moneda", None),),
               avisos=("cantidad × P.U.", "no da el neto declarado")),
        Oferta("T4", "cot-4-vitacura.pdf", "Obras Finas Vitacura Ltda.", rut(77812664),
               "contacto@obrasfinasvitacura.example", "pdf", iva="no_declarado", nivel=1.0,
               que_tiene="PDF de dos páginas (la tabla sigue en la segunda sin encabezado). "
                         "No dice si trae IVA y sus precios quedan ~19 % sobre los demás; "
                         "validez de 10 días.",
               notas=("Plazo de ejecución: 16 meses.", "Validez de la oferta: 10 días."),
               espera=(("iva_o_moneda", None), ("validez_corta", None))),
        Oferta("T5", "cot-5-interiores-macul.xlsx", "Interiores Macul SpA", rut(76152938),
               "ventas@interioresmacul.example", "xlsx-estandar", omite=(VEN, MCO),
               cantidad={PIN: 14000}, precio={POR60: 0.5}, nivel=0.98,
               que_tiene="Excel en pesos. No cotiza ventanas ni muebles de cocina (los excluye "
                         "por escrito), cubica 14.000 m² de pintura (el estudio pide 20.938,5) "
                         "y el porcelanato de zonas húmedas viene a la mitad del precio normal.",
               notas=(NETO_MAS_IVA,
                      "No incluye ventanas PVC termopanel ni muebles de cocina base y mural.",
                      "Validez de la oferta: 30 días."),
               espera=(("omision", VEN), ("omision", MCO), ("exclusion", VEN),
                       ("exclusion", MCO), ("cantidad_baja", PIN),
                       ("precio_fuera_de_rango", POR60))),
        Oferta("T6", "cot-6-correo-providencia.xlsx", "Terminaciones Providencia SpA",
               rut(76504713), "ventas@terminacionesprovidencia.example", "xlsx-estandar",
               por_correo=True, nivel=0.99,
               que_tiene="Llega por correo (Postmark) como adjunto. Excel limpio, en pesos.",
               notas=(NETO_MAS_IVA, "Validez de la oferta: 30 días.")),
    ),
)
