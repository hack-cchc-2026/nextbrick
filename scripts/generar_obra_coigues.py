"""Genera la obra de demo «Conjunto Los Coigües» en `estudio/ejemplos/obra-coigues/`.

    uv run python scripts/generar_obra_coigues.py

Una licitación de climatización y envolvente térmica en Nueva Imperial (región 09) pensada para
que hablen los cuatro Brickies que revisan (Uni, Compi, Billi y Archi), para que Dell cambie de
ganador según el criterio y para que Cady tenga lotes en la región (Nueva Imperial) donde unas
viviendas caben y otras no. Reutiliza los escritores del kit (`scripts/kit_pruebas`).

Determinista (semilla fija, sin red, sin modelo). TODO es ficticio: obra, oferentes, RUT,
correos (dominio reservado `.example`), precios, condiciones e histórico. El LEEME de la carpeta
se escribe a mano con lo que dio la prueba contra el backend.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from kit_pruebas import escritura, escritura_pdf, insumos  # noqa: E402
from kit_pruebas.modelo import Licitacion, Oferta  # noqa: E402
from kit_pruebas.partidas import Partida  # noqa: E402
from kit_pruebas.planillas import UF_KIT, cierre, lineas, neto_esperado_clp  # noqa: E402
from kit_pruebas.rut import rut  # noqa: E402

CARPETA = Path(__file__).resolve().parents[1] / "estudio" / "ejemplos" / "obra-coigues"
PIE = "Documento ficticio · obra de demo NextBrick «Conjunto Los Coigües» (Nueva Imperial)."
REGION = "09"
ESP = "climatizacion"


def _p(item: str, codigo: str, nombre: str, unidad: str, cantidad: float, pu_uf: float,
       sinonimo: str, especialidad: str = ESP) -> Partida:
    return Partida(item, codigo, nombre, unidad, cantidad, pu_uf, especialidad, sinonimo)


CAL, VEN, AIS, EIF, VTP, HER, TER, RES = (
    "NB-CLI-CAL-008", "NB-CLI-VEN-001", "NB-CLI-AIS-160", "NB-CLI-EIF-050", "NB-CLI-VTP-001",
    "NB-CLI-HER-001", "NB-CLI-TER-001", "NB-RES-RET-000")

# 8 edificios «Pequeño Condominio 3 pisos» = 24 departamentos. P.U. en UF sin IVA.
PARTIDAS = (
    _p("1.1", CAL, "Calefactor a pellet 8 kW con ducto de evacuación", "un", 24, 38.0,
       "Estufa a pellet 8 kW + kit de ducto"),
    _p("1.2", VEN, "Extractor de baño y cocina con ducto a la cubierta", "un", 48, 3.2,
       "Extractor forzado baño/cocina con ducto"),
    _p("2.1", AIS, "Aislación térmica de cielo, lana mineral 160 mm", "m2", 1450, 0.42,
       "Lana mineral 160 mm en entretecho"),
    _p("2.2", EIF, "Sistema EIFS 50 mm en muros perimetrales", "m2", 2600, 1.15,
       "Revestimiento EIFS e=50 mm muros exteriores"),
    _p("2.3", VTP, "Ventana termopanel de PVC (suministro e instalación)", "m2", 310, 5.6,
       "Ventanas PVC con DVH instaladas"),
    _p("2.4", HER, "Sellos de infiltración y prueba de hermeticidad por vivienda", "un", 24,
       2.4, "Sellado de infiltraciones + blower door por depto"),
    _p("1.3", TER, "Termostato programable y puesta en marcha", "un", 24, 1.8,
       "Termostato programable con puesta en marcha"),
    # Código del catálogo base (pilar medio ambiente): activa el indicador de residuos de Dell.
    _p("3.1", RES, "Retiro de residuos a botadero autorizado", "m3", 60, 0.45,
       "Retiro de escombros", especialidad="general"),
)

NETO = "Valores netos, más IVA."

LIC = Licitacion(
    clave="coigues", nivel="demo",
    nombre="Climatización y envolvente térmica · Conjunto Los Coigües",
    obra="Conjunto Habitacional Los Coigües (Nueva Imperial)", region=REGION,
    especialidad=ESP, partidas=PARTIDAS,
    ofertas=(
        Oferta("A", "cot-a-climatermica-cautin.xlsx", "Climatérmica Cautín SpA", rut(76418235),
               "ventas@climatermicacautin.example", "xlsx-estandar", nivel=0.90, omite=(RES,),
               que_tiene="La más barata. Excel ordenado en pesos. No cotiza el retiro de "
                         "residuos y lo excluye por escrito; validez de 10 días y anticipo "
                         "de 30 %.",
               notas=(NETO, "Excluye retiro de residuos a botadero.",
                      "Validez de la oferta: 10 días.", "Anticipo 30% contra firma de contrato.",
                      "Plazo de ejecución: 120 días.", "Forma de pago: estados de pago mensuales."),
               espera=(("omision", RES), ("exclusion", RES), ("validez_corta", None),
                       ("anticipo_alto", None), ("ficha_proveedor", None))),
        Oferta("B", "cot-b-termica-llaima.csv", "Térmica Llaima Ltda.", rut(77562104),
               "cotizaciones@termicallaima.example", "csv-puntoycoma", iva="incluido",
               estilo="sinonimo", nivel=1.02,
               que_tiene="CSV separado por «;», precios CON IVA incluido y descripciones con "
                         "otro nombre (sinónimos del catálogo). La más cara de las serias, "
                         "pero con el mejor historial.",
               notas=("Precios con IVA incluido.", "Validez de la oferta: 30 días.",
                      "Anticipo 10% contra firma.", "Retención 5% hasta la recepción.",
                      "Plazo de ejecución: 110 días."),
               espera=(("iva_o_moneda", None),)),
        Oferta("C", "cot-c-aislaciones-nielol-uf.xlsx", "Aislaciones Ñielol SpA", rut(76935417),
               "ventas@aislacionesnielol.example", "xlsx-uf", moneda="UF", nivel=0.95,
               por_correo=True,
               que_tiene="Llega por correo. Excel con precios en UF, neto más IVA. Precio "
                         "intermedio, condiciones limpias e historial bueno con un aumento chico.",
               notas=("Valores netos en UF, más IVA.", "Validez de la oferta: 30 días.",
                      "Anticipo 10% contra firma.", "Retención 5% hasta la recepción.",
                      "Boleta de garantía de fiel cumplimiento 5%.",
                      "Plazo de ejecución: 100 días."),
               espera=(("iva_o_moneda", None), ("ficha_proveedor", None))),
        Oferta("D", "cot-d-ventanas-imperial.xlsx", "Ventanas y Climas del Imperial Ltda.",
               rut(77840926), "presupuestos@ventanasimperial.example", "xlsx-estandar",
               nivel=1.0, precio={VTP: 1.9}, globales=(HER,), por_correo=True,
               extra=(("Capacitación a usuarios y manual de operación", "un", 24, 0.5),),
               que_tiene="Llega por correo. Excel en pesos. Ventanas termopanel a 1,9 veces el "
                         "precio pagado, la hermeticidad en un global sin desglose y una "
                         "partida que el estudio no pide.",
               notas=(NETO, "Validez de la oferta: 30 días.", "Plazo de ejecución: 130 días."),
               espera=(("precio_fuera_de_rango", VTP), ("global_sin_desglose", HER),
                       ("codigo_dudoso", None))),
        Oferta("E", "cot-e-envolventes-tolten.pdf", "Envolventes Toltén SpA", rut(76207358),
               "contacto@envolventestolten.example", "pdf", nivel=1.0, cantidad={EIF: 1850},
               que_tiene="PDF con tabla. Cubica el EIFS en 1.850 m² (el estudio pide 2.600): "
                         "parece barata porque midió menos.",
               notas=(NETO, "Validez de la oferta: 30 días.", "Plazo de ejecución: 4 meses."),
               espera=(("cantidad_baja", EIF),)),
    ),
)

# Histórico de contratos cerrados (paso 05, Archi). D y E no tienen historia con la empresa.
OBRAS = ("Villa Los Robles de Carahue", "Condominio Pulmahue", "Edificio Labranza Norte")
HISTORIAL = {
    "A": ((6, 18, 68, 20), (4, 10, 72, 24), (0, 8, 70, 18)),
    "B": ((0, 0, 91, 30), (0, 0, 92, 26), (0, 0, 90, 22)),
    "C": ((4, 9, 82, 20), (1, 5, 79, 16)),
}
FACTORES_HISTORICO = (0.97, 0.99, 1.01, 1.03)
FECHAS_HISTORICO = ("2025-04-10", "2025-09-02", "2026-02-16", "2026-07-21")
OBRAS_HISTORICO = ("Villa Los Robles de Carahue", "Condominio Pulmahue",
                   "Edificio Labranza Norte", "Conjunto Padre Las Casas Oriente")
RUTS_HISTORICO = (rut(76550412), rut(77661523), rut(76772634), rut(77883745))


def catalogo_csv(ruta: Path) -> Path:
    """Solo las partidas nuevas (NB-CLI-*): el retiro de residuos ya está en el catálogo base."""
    filas = [["Código", "Nombre", "Unidad", "Especialidad", "Sinónimos"],
             *([p.codigo, p.nombre, p.unidad, p.especialidad, p.sinonimo]
               for p in PARTIDAS if p.especialidad == ESP)]
    return escritura.escribir_csv(ruta, filas, ";")


def historico_precios_csv(ruta: Path) -> Path:
    filas = [["Histórico de precios pagados (FICTICIO - obra de demo Los Coigües)"],
             ["fecha", "region", "rut_proveedor", "obra", "codigo", "descripcion", "unidad",
              "precio_unitario", "moneda"]]
    for p in PARTIDAS:
        if p.especialidad != ESP:
            continue
        for fecha, obra, rut_, f in zip(FECHAS_HISTORICO, OBRAS_HISTORICO, RUTS_HISTORICO,
                                        FACTORES_HISTORICO, strict=True):
            filas.append([fecha, REGION, rut_, obra, p.codigo, p.nombre, p.unidad,
                          escritura.chileno(round(p.pu_uf * f, 4), 4), "UF"])
    return escritura.escribir_csv(ruta, filas, ";")


def historico_proveedores_csv(ruta: Path) -> Path:
    filas = [["rut", "razon_social", "obra", "aumento_obra_pct", "atraso_dias", "ppc",
              "semanas_ppc"]]
    por_clave = {of.clave: of for of in LIC.ofertas}
    for clave, contratos in HISTORIAL.items():
        of = por_clave[clave]
        for obra, (aumento, atraso, ppc, semanas) in zip(OBRAS, contratos, strict=False):
            filas.append([of.rut, of.oferente, obra, aumento, atraso, ppc, semanas])
    return escritura.escribir_csv(ruta, filas, ";")


def escribir_cotizacion(of: Oferta) -> dict:
    filas = lineas(LIC, of)
    cierre_ = cierre(filas, of)
    numero = f"LC{of.clave}-2026"
    ruta = CARPETA / of.archivo
    if of.formato == "pdf":
        escritura_pdf.cotizacion_pdf(ruta, of, filas, cierre_, numero)
    elif of.formato.startswith("csv"):
        escritura.cotizacion_csv(ruta, of, filas, cierre_, numero)
    else:
        escritura.cotizacion_xlsx(ruta, of, filas, cierre_, numero)
    return {"clave": of.clave, "archivo": of.archivo, "oferente": of.oferente, "rut": of.rut,
            "contacto": of.contacto, "formato": of.formato, "por_correo": of.por_correo,
            "correo": f"correo-{of.clave.lower()}.json" if of.por_correo else None,
            "neto_clp_esperado": neto_esperado_clp(filas, of),
            "espera": [{"tipo": t, "codigo": c} for t, c in of.espera]}


def generar() -> Path:
    escritura.PIE = escritura_pdf.PIE = PIE  # pie propio en vez del del kit
    CARPETA.mkdir(parents=True, exist_ok=True)
    for viejo in CARPETA.glob("cot-*"):
        viejo.unlink()
    catalogo_csv(CARPETA / "catalogo.csv")
    historico_precios_csv(CARPETA / "historico-precios.csv")
    historico_proveedores_csv(CARPETA / "historico-proveedores.csv")
    insumos.itemizado_csv(CARPETA / "itemizado.csv", LIC)
    insumos.presupuesto_csv(CARPETA / "presupuesto.csv", LIC)
    insumos.invitados_json(CARPETA / "invitados.json", LIC)
    ofertas = [escribir_cotizacion(of) for of in LIC.ofertas]
    for of in LIC.ofertas:
        if of.por_correo:
            insumos.correo_licitacion(CARPETA, LIC, of)
    insumos.escribir_json(CARPETA / "caso.json", {
        "nota": "Obra de demo Los Coigües (FICTICIA). La carga scripts/cargar_obra_coigues.py.",
        "uf_generacion": UF_KIT, "nombre": LIC.nombre, "obra": LIC.obra, "region": REGION,
        "especialidad": ESP, "criterio_mandante": "equilibrado",
        "marca_licitacion": insumos.MARCA_LICITACION, "ofertas": ofertas})
    return CARPETA


if __name__ == "__main__":
    print(f"Obra escrita en {generar()}")
