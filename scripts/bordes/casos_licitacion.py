"""Casos de la licitación (itemizado, presupuesto, región) y de escala (200 partidas × 15
oferentes, 1.000 filas, tope de subida)."""

from __future__ import annotations

import random
from dataclasses import replace
from pathlib import Path

from kit_pruebas.escritura import chileno
from kit_pruebas.partidas import Partida
from kit_pruebas.planillas import UF_KIT
from kit_pruebas.rut import rut

from bordes.base import (PARTIDAS, SEMILLA, Fila, escribir_csv, escribir_xlsx,
                         hoja, itemizado_filas, presupuesto_filas)
from bordes.caso import OK, RECHAZO, Json, caso, catalogo, crear, leer, presupuesto, subir

G_LIC, G_ESC = "licitacion", "escala"
N_GRANDE, N_OFERENTES, PISOS = 200, 15, 52
SECTORES = ("Torre A", "Torre B", "Torre C", "Subterráneo", "Áreas comunes", "Fachada norte",
            "Fachada sur", "Estacionamientos", "Sala de basura", "Quincho", "Piscina")


def _partidas_grandes() -> tuple[Partida, ...]:
    """200 partidas con código propio del caso (NB-BRD-TER-NNN): las 19 base × sectores."""
    salida = []
    for n in range(N_GRANDE):
        p = PARTIDAS[n % len(PARTIDAS)]
        sector = SECTORES[n // len(PARTIDAS)]
        salida.append(replace(p, item=f"{n + 1}", codigo=f"NB-BRD-TER-{n + 1:03d}",
                              nombre=f"{p.nombre} · {sector}", sinonimo=f"{p.sinonimo} {sector}",
                              cantidad=round(p.cantidad / 10, 2)))
    return tuple(salida)


def _escala_200(raiz: Path) -> Json:
    dir_ = raiz / G_ESC / "licitacion-200"
    partidas = _partidas_grandes()
    escribir_csv(dir_ / "catalogo-200.csv", [
        ["Código", "Nombre", "Unidad", "Especialidad", "Sinónimos"],
        *([p.codigo, p.nombre, p.unidad, p.especialidad, p.sinonimo] for p in partidas)])
    escribir_csv(dir_ / "itemizado-200.csv", itemizado_filas(partidas))
    pasos = [catalogo(f"{G_ESC}/licitacion-200/catalogo-200.csv", {"status": OK}),
             crear(f"{G_ESC}/licitacion-200/itemizado-200.csv",
                   {"status": [201], "partidas": N_GRANDE, "max_s": 15})]
    for k in range(N_OFERENTES):
        rng = random.Random(f"{SEMILLA}-200-{k}")
        filas = [["Código NB", "Descripción", "Unidad", "Cantidad", "P.U.", "Total"]]
        for p in partidas:
            pu = round(p.pu_uf * UF_KIT * rng.uniform(0.9, 1.1))
            filas.append([p.codigo, p.nombre, p.unidad, chileno(p.cantidad, 2), chileno(pu),
                          chileno(round(p.cantidad * pu))])
        nombre = f"oferente-{k + 1:02d}.csv"
        escribir_csv(dir_ / nombre, filas)
        pasos.append(subir(f"{G_ESC}/licitacion-200/{nombre}",
                           {"status": OK, "partidas_leidas": N_GRANDE, "max_s": 15},
                           oferente=f"Oferente Escala {k + 1:02d} SpA", rut=rut(76600000 + k)))
    pasos += [leer("hallazgos", {"status": OK, "max_s": 5}),
              leer("ranking", {"status": OK, "max_s": 5}),
              leer("cuadro.xlsx", {"status": OK, "max_s": 15}),
              leer("informe.pdf", {"status": OK, "max_s": 15})]
    return caso("escala-200-partidas-15-oferentes", G_ESC,
                "Licitación de 200 partidas con 15 oferentes",
                "Crea la licitación, carga las 15 ofertas (200 partidas cada una) y responde "
                "hallazgos, ranking, cuadro Excel e informe PDF en tiempos razonables.",
                pasos, base=False, rapido=False)


def _mil_filas(raiz: Path) -> Json:
    """19 partidas desglosadas por piso: 19 × 52 + 12 = 1.000 filas; las sumas calzan."""
    filas: list[Fila] = []
    rng = random.Random(f"{SEMILLA}-mil")
    for i, p in enumerate(PARTIDAS):
        partes = PISOS + (1 if i < 12 else 0)
        pu = float(round(p.pu_uf * UF_KIT * rng.uniform(0.97, 1.03)))
        cant = round(p.cantidad / partes, 4)
        for k in range(partes):
            ultimo = round(p.cantidad - cant * (partes - 1), 4)
            c = ultimo if k == partes - 1 else cant
            lugar = f"Piso {k + 1:02d}" if k < PISOS else "Áreas comunes"
            filas.append(Fila(f"{p.item}.{k + 1}", f"{p.nombre} · {lugar}", p.unidad, c, pu,
                              round(c * pu, 2), p.codigo))
    escribir_xlsx(raiz / G_ESC / "cotizacion-1000-filas.xlsx",
                  [("Cotización", hoja(filas))])
    return caso("cotizacion-1000-filas", G_ESC, "Cotización de 1.000 filas (desglose por piso)",
                "Lee las 1.000 filas en un tiempo razonable. Cada fila es una partida del "
                "itemizado con «· Piso NN» al final: debería reconocerse (sin 1.000 códigos "
                "dudosos) y, como las cantidades suman lo del itemizado, sin hallazgos de "
                "cantidad ni omisiones.",
                [subir(f"{G_ESC}/cotizacion-1000-filas.xlsx",
                       {"status": OK, "partidas_leidas": 1000, "max_s": 20,
                        "sin_hallazgos_tipo": ["cantidad_baja", "cantidad_alta", "omision",
                                               "codigo_dudoso"]})],
                rapido=False)


def _topes(raiz: Path) -> list[Json]:
    def gen(n: int) -> Json:
        return {"tipo": "relleno_csv", "base": "correo/oferta-limpia.csv", "bytes": n}
    return [
        caso("tope-bajo-vercel", G_ESC, "CSV de 4,4 MB (bajo el tope de 4,5 MB de Vercel)",
             "Se lee: 19 partidas (el resto son notas).",
             [subir(generar=gen(4_400_000), esperado={"status": OK, "partidas_leidas": 19,
                                                      "max_s": 20})], rapido=False),
        caso("tope-entre-vercel-y-backend", G_ESC,
             "CSV de 4,6 MB (sobre Vercel, bajo los 5 MB del backend)",
             "En producción Vercel corta todo cuerpo sobre 4,5 MB con su propio 413 en inglés "
             "(FUNCTION_PAYLOAD_TOO_LARGE) antes de llegar al backend, que acepta hasta 5 MB: "
             "entre 4,5 y 5 MB el usuario ve el error de Vercel. Debería: el front avisar antes "
             "de subir y el backend alinear su tope bajo 4,5 MB. En memoria responde 200 "
             "(documenta la brecha).",
             [subir(generar=gen(4_600_000), esperado={"status": [413],
                                                      "detalle_contiene": ["MB"]})],
             rapido=False),
        caso("tope-sobre-backend", G_ESC, "CSV de 5 MB + 1 byte",
             "413 «El archivo pesa más de 5 MB».",
             [subir(generar=gen(5 * 1024 * 1024 + 1),
                    esperado={"status": [413], "detalle_contiene": ["MB"]})]),
    ]


def _licitacion(raiz: Path) -> list[Json]:
    dir_ = raiz / G_LIC
    filas = itemizado_filas()
    repetidos = [*filas, [PARTIDAS[0].codigo, PARTIDAS[0].nombre + " (segunda etapa)",
                          PARTIDAS[0].unidad, "1.200"]]
    escribir_csv(dir_ / "itemizado-codigos-repetidos.csv", repetidos)
    escribir_csv(dir_ / "itemizado-vacio.csv", filas[:2])
    extra = [*presupuesto_filas(), ["NB-XXX-NOE-001", "Partida que no está en el itemizado",
                                    "gl", "1", "100"],
             ["NB-XXX-NOE-002", "Otra partida fuera del itemizado", "m2", "50", "1,5"]]
    escribir_csv(dir_ / "presupuesto-con-partidas-fuera.csv", extra)
    itemizado_base = "base/itemizado.csv"
    return [
        caso("itemizado-codigos-repetidos", G_LIC, "Itemizado con un código repetido",
             "Se crea, pero el código repetido queda marcado como dudoso (o se rechaza con "
             "mensaje claro); nunca se pisa una partida con la otra en silencio.",
             [crear(f"{G_LIC}/itemizado-codigos-repetidos.csv",
                    {"status": [201, 422], "partidas_dudosas_min": 1})], base=False),
        caso("itemizado-vacio", G_LIC, "Itemizado solo con encabezado",
             "422 en español: no trae partidas.",
             [crear(f"{G_LIC}/itemizado-vacio.csv", {"status": [422],
                                                      "detalle_contiene": ["itemizado"]})],
             base=False),
        caso("presupuesto-partidas-fuera", G_LIC, "Presupuesto con 2 partidas fuera del "
             "itemizado",
             "Carga las 19 y lista las 2 ignoradas.",
             [presupuesto(f"{G_LIC}/presupuesto-con-partidas-fuera.csv",
                          {"status": OK, "ignoradas": ["Partida que no está en el itemizado",
                                                         "Otra partida fuera del itemizado"]})]),
        caso("region-inexistente", G_LIC, "Región «17»",
             "400 «La región debe ser un código entre 01 y 16».",
             [crear(itemizado_base, {"status": [400], "detalle_contiene": ["región"]},
                    region="17")], base=False),
        caso("region-texto", G_LIC, "Región escrita «Región de Ñuble»",
             "400 con el mismo mensaje (o se acepta si se reconoce el nombre: 16).",
             [crear(itemizado_base, {"status": [201, 400]}, region="Región de Ñuble")],
             base=False),
        caso("nombre-licitacion-vacio", G_LIC, "Nombre de licitación de 1 carácter",
             "400 que pida entre 3 y 120 caracteres.",
             [crear(itemizado_base, {"status": RECHAZO, "detalle_contiene": ["nombre"]},
                    nombre="x")], base=False),
    ]


def generar(raiz: Path) -> list[Json]:
    return [_escala_200(raiz), _mil_filas(raiz), *_topes(raiz), *_licitacion(raiz)]

