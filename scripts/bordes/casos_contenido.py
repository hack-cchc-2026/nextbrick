"""Casos de contenido raro dentro de una cotización por lo demás legible (Excel o CSV)."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from kit_pruebas.escritura import chileno
from kit_pruebas.planillas import UF_KIT

from bordes.base import (ENCABEZADO, INVITADOS, NOTAS_BASE, PARTIDAS, Fila, con_cambio,
                         escribir_csv, escribir_xlsx, filas_base, hoja, neto)
from bordes.caso import OK, Json, caso, subir

G = "contenido"
C = {p.item: p.codigo for p in PARTIDAS}
TAB, ENL, CFA, POR60, PFL, VEN, MCO, ART, BAR, PAC = (
    C["4.1"], C["4.2"], C["4.3"], C["4.4"], C["4.5"], C["4.10"], C["4.13"], C["4.15"], C["4.17"],
    C["4.11"])


def _xlsx(dir_: Path, nombre: str, filas: list[Fila], notas=NOTAS_BASE, encabezado=ENCABEZADO
          ) -> str:
    escribir_xlsx(dir_ / nombre, [("Cotización", hoja(filas, notas, encabezado=encabezado))])
    return f"{G}/{nombre}"


def _control(dir_: Path, paso: Json) -> list[Json]:
    """Dos ofertas limpias de otros oferentes antes del caso: las cantidades se comparan
    contra la mediana de los demás y solo desde 3 ofertas (`min_ofertas_para_comparar`)."""
    otro = INVITADOS[1]
    uno = _xlsx(dir_, "oferta-control.xlsx", filas_base("control"))
    dos = _xlsx(dir_, "oferta-control-2.xlsx", filas_base("control-2"))
    limpio = {**paso, "esperado": {**paso["esperado"], "sin_hallazgos_otros": [
        "cantidad_baja", "cantidad_alta", "omision", "codigo_dudoso"]}}
    return [subir(uno, {"status": OK}, oferente=otro.nombre, rut=otro.rut),
            subir(dos, {"status": OK}, oferente="Revestimientos Tope SpA", rut=None), limpio]


def _precios(dir_: Path) -> list[Json]:
    base = filas_base()
    negativos = con_cambio(base, POR60, pu=-abs(base[3].pu or 0))
    cero = con_cambio(con_cambio(base, ENL, pu=0.0), BAR, pu=0.0)
    malos = [replace(f, total=round((f.total or 0) * 1.5, 2)) if f.codigo in (TAB, VEN, ART)
             else f for f in base]
    diez = con_cambio(con_cambio(base, VEN, pu=(base[9].pu or 0) * 10), CFA,
                      pu=round((base[2].pu or 0) / 10))
    return [
        caso("precio-negativo", G, "Un P.U. negativo",
             "Se lee sin 500 y la partida con precio negativo sale marcada (hallazgo de precio "
             "fuera de rango): un precio negativo nunca es válido.",
             _control(dir_, subir(_xlsx(dir_, "precio-negativo.xlsx", negativos),
                    {"status": OK, "partidas_leidas": 19, "hallazgo_en": [POR60]}))),
        caso("precio-cero", G, "Dos partidas con P.U. y total en cero",
             "Una partida en $0 es una partida no cotizada: debería salir hallazgo (omisión o "
             "precio) en las dos, nunca pasar como si estuviera incluida gratis.",
             _control(dir_, subir(_xlsx(dir_, "precio-cero.xlsx", cero),
                    {"status": OK, "hallazgo_en": [ENL, BAR]}))),
        caso("pu-por-cantidad-no-cuadra", G, "Tres líneas donde cantidad × P.U. ≠ total",
             "Se lee y avisa que cantidad × P.U. no da el total escrito.",
             [subir(_xlsx(dir_, "pu-por-cantidad-no-cuadra.xlsx", malos),
                    {"status": OK, "partidas_leidas": 19, "avisos_contiene": ["cantidad × P.U."]})]),
        caso("precio-10x", G, "Un P.U. 10× arriba y otro 10× abajo",
             "Las dos partidas salen con hallazgo de precio fuera de rango.",
             _control(dir_, subir(_xlsx(dir_, "precio-10x.xlsx", diez),
                    {"status": OK, "hallazgos_tipo": [["precio_fuera_de_rango", VEN],
                                                      ["precio_fuera_de_rango", CFA]]}))),
    ]


def _estructura(dir_: Path) -> list[Json]:
    base = filas_base()
    dup = [*base[:5], replace(base[4], item="4.5b"), *base[5:]]
    unidades = {"m2": "mt2", "ml": "metro lineal", "un": "c/u"}
    mezcladas = [replace(f, unidad=unidades.get(f.unidad or "", f.unidad)) if i % 2 else
                 replace(f, unidad={"m2": "m²", "ml": "mt", "un": "u"}.get(f.unidad or "",
                                                                          f.unidad))
                 for i, f in enumerate(base)]
    decimales = [replace(f, cantidad=(f.cantidad or 0) + 0.0000001,
                         total=round(((f.cantidad or 0) + 0.0000001) * (f.pu or 0), 2))
                 for f in base]
    decimales = con_cambio(decimales, PAC, cantidad=0.000001)
    mayus = [replace(f, texto=f.texto.upper().translate(str.maketrans("ÁÉÍÓÚÑ", "AEIOUN")))
             for f in base]
    extra = [*base, Fila("A.1", "Instalación de faena y bodega", "gl", 1, 4_500_000, 4_500_000),
             Fila("A.2", "Aseo final y retiro de escombros", "gl", 1, 2_800_000, 2_800_000),
             Fila("A.3", "Seguro todo riesgo construcción", "gl", 1, 1_200_000, 1_200_000)]
    solo_una = [f for f in base if f.codigo == PFL]
    return [
        caso("partida-duplicada", G, "La misma partida escrita dos veces",
             "Se lee sin 500 y la partida duplicada queda marcada (cantidad del doble o aviso); "
             "no se suma en silencio.",
             _control(dir_, subir(_xlsx(dir_, "partida-duplicada.xlsx", dup),
                    {"status": OK, "hallazgo_en": [PFL]}))),
        caso("unidades-mezcladas", G, "Unidades escritas de varias formas (m², mt2, mt, metro "
             "lineal, u, c/u)",
             "Son las mismas unidades del itemizado: ni código dudoso ni hallazgo de cantidad.",
             _control(dir_, subir(_xlsx(dir_, "unidades-mezcladas.xlsx", mezcladas),
                    {"status": OK, "partidas_leidas": 19,
                     "sin_hallazgos_tipo": ["codigo_dudoso", "cantidad_baja", "cantidad_alta"]}))),
        caso("cantidades-decimales-absurdos", G, "Cantidades con 7 decimales y una casi cero",
             "Los decimales de más no generan hallazgos; la cantidad 0,000001 sí da cantidad "
             "baja en su partida.",
             _control(dir_, subir(_xlsx(dir_, "cantidades-decimales-absurdos.xlsx", decimales),
                    {"status": OK, "hallazgos_tipo": [["cantidad_baja", PAC]],
                     "sin_hallazgos_tipo": ["cantidad_alta", "codigo_dudoso"]}))),
        caso("mayusculas-sin-tildes", G, "Descripciones EN MAYÚSCULAS SIN TILDES",
             "Se reconocen igual: ningún código dudoso.",
             [subir(_xlsx(dir_, "mayusculas-sin-tildes.xlsx", mayus),
                    {"status": OK, "partidas_leidas": 19,
                     "sin_hallazgos_tipo": ["codigo_dudoso"]})]),
        caso("partidas-extra", G, "Tres partidas que no están en el itemizado",
             "Las extras quedan como código dudoso (no se pegan a una partida del itemizado).",
             [subir(_xlsx(dir_, "partidas-extra.xlsx", extra),
                    {"status": OK, "partidas_leidas": 22,
                     "hallazgos_tipo": [["codigo_dudoso", None]]})]),
        caso("cotiza-1-de-19", G, "Cotiza solo 1 de las 19 partidas",
             "Se lee y salen 18 omisiones.",
             [subir(_xlsx(dir_, "cotiza-1-de-19.xlsx", solo_una),
                    {"status": OK, "partidas_leidas": 1, "omisiones_min": 18})]),
    ]


def _monedas(dir_: Path) -> list[Json]:
    base = filas_base()
    usd = [replace(f, pu=round((f.pu or 0) / 950, 2), total=round((f.total or 0) / 950, 2))
           for f in base]
    uf = [replace(f, pu=round((f.pu or 0) / 38500, 3), total=round((f.total or 0) / 38500, 3))
          for f in base]
    encab_usd = (*ENCABEZADO[:4], "P.U. (USD)", "Total (USD)")
    encab_uf = (*ENCABEZADO[:4], "P.U. (UF)", "Total (UF)")
    notas_uf = ("Valores en UF, netos, más IVA.", "UF considerada: $38.500 (01-03-2025).",
                "Validez de la oferta: 30 días.")
    return [
        caso("oferta-usd", G, "Oferta en dólares (USD)",
             "NextBrick no convierte dólares: debería avisar la moneda (hallazgo de moneda) o "
             "rechazar con un mensaje claro; nunca leer los dólares como pesos.",
             [subir(_xlsx(dir_, "oferta-usd.xlsx", usd, ("Valores en dólares (USD), netos.",),
                          encab_usd),
                    {"status": [200, 422], "hallazgos_tipo": [["iva_o_moneda", None]]})]),
        caso("oferta-uf-otra-fecha", G, "Oferta en UF con la UF de otra fecha (mar-2025)",
             "Se detecta UF y se pasa a pesos (hallazgo iva_o_moneda). El neto debería usar la "
             "UF del día de la oferta o avisar la diferencia; se registra cuál usó.",
             [subir(_xlsx(dir_, "oferta-uf-otra-fecha.xlsx", uf, notas_uf, encab_uf),
                    {"status": OK, "partidas_leidas": 19,
                     "hallazgos_tipo": [["iva_o_moneda", None]],
                     "neto_clp": round(neto(base) / 38500 * UF_KIT)})]),
    ]


def _textos(dir_: Path) -> list[Json]:
    base = filas_base()

    def monto(v: float, i: int) -> str:
        if i % 3 == 0:
            return f"$ {chileno(v)}.-"
        if i % 3 == 1 and v >= 1_000_000:
            return f"{chileno(v / 1_000_000, 1)} MM"
        return f"${chileno(v)}"
    filas = [[f.item, f.texto, f.unidad, chileno(f.cantidad, 2), monto(f.pu or 0, 0),
              monto(f.total or 0, i)] for i, f in enumerate(base)]
    escribir_csv(dir_ / "montos-con-texto.csv", [list(ENCABEZADO), *filas])
    neto_mm = sum(round((f.total or 0) / 1_000_000, 1) * 1_000_000 if i % 3 == 1
                  and (f.total or 0) >= 1_000_000 else (f.total or 0)
                  for i, f in enumerate(base))
    return [caso("montos-con-texto", G, "Montos escritos «$ 1.234.567.-» y «1,2 MM»",
                 "Se leen los 19 montos; «1,2 MM» son 1.200.000 pesos.",
                 [subir(f"{G}/montos-con-texto.csv",
                        {"status": OK, "partidas_leidas": 19, "neto_clp": round(neto_mm)})])]


def _condiciones(dir_: Path) -> list[Json]:
    base = filas_base()
    vencida = ("Valores netos, más IVA.", "Validez de la oferta: hasta el 30-06-2025.")
    anticipo = ("Valores netos, más IVA.", "Anticipo 100% contra firma de contrato.",
                "Forma de pago: estados de pago mensuales a 30 días, sin anticipo.")
    return [
        caso("validez-vencida", G, "Validez de la oferta con fecha pasada (30-06-2025)",
             "Sale el hallazgo de validez corta (la oferta ya venció).",
             [subir(_xlsx(dir_, "validez-vencida.xlsx", base, vencida),
                    {"status": OK, "hallazgos_tipo": [["validez_corta", None]]})]),
        caso("anticipo-100-contradictorio", G, "Anticipo 100 % y, más abajo, «sin anticipo»",
             "Sale el hallazgo de anticipo alto; la contradicción no rompe la lectura.",
             [subir(_xlsx(dir_, "anticipo-100-contradictorio.xlsx", base, anticipo),
                    {"status": OK, "hallazgos_tipo": [["anticipo_alto", None]]})]),
    ]


def _oferente(dir_: Path) -> list[Json]:
    archivo = _xlsx(dir_, "oferta-limpia.xlsx", filas_base())
    v2 = _xlsx(dir_, "oferta-limpia-v2.xlsx", filas_base("v2", factor=0.97))
    v3 = _xlsx(dir_, "oferta-limpia-v3.xlsx", filas_base("v3", factor=0.95))
    return [
        caso("oferta-limpia", G, "Oferta limpia de referencia",
             "Se lee entera y no da hallazgos de partida (control de que la base está bien).",
             [subir(archivo, {"status": OK, "partidas_leidas": 19,
                              "sin_hallazgos_tipo": ["codigo_dudoso", "omision", "cantidad_baja",
                                                     "cantidad_alta", "precio_fuera_de_rango"]})]),
        caso("tres-versiones", G, "El mismo oferente sube 3 versiones",
             "Cada subida es una versión nueva (1, 2, 3) y queda una sola cotización vigente.",
             [subir(archivo, {"status": OK, "version": 1}),
              subir(v2, {"status": OK, "version": 2}),
              subir(v3, {"status": OK, "version": 3, "cotizaciones": 1})]),
        caso("rut-invalido", G, "RUT con dígito verificador malo (76.512.340-0)",
             "O se rechaza con un mensaje en español, o se acepta marcando rut_valido=false.",
             [subir(archivo, {"status": [200, 400], "rut_valido": False},
                    rut="76.512.340-0")]),
        caso("oferente-sin-nombre", G, "Sin nombre de oferente",
             "400 con «Falta el nombre del oferente».",
             [subir(archivo, {"status": [400], "detalle_contiene": ["oferente"]}, oferente="")]),
        caso("oferente-solo-emojis", G, "Oferente «🏗️🏗️» y RUT vacío",
             "Se acepta o se rechaza con mensaje claro; nunca 500.",
             [subir(archivo, {"status": [200, 400]}, oferente="🏗️🏗️", rut="")]),
    ]


def generar(raiz: Path) -> list[Json]:
    dir_ = raiz / G
    return [*_oferente(dir_), *_precios(dir_), *_estructura(dir_), *_monedas(dir_),
            *_textos(dir_), *_condiciones(dir_)]
