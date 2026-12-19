"""Genera el kit de pruebas en `estudio/ejemplos/kit/`: `uv run python scripts/generar_kit.py`.

Determinista (semilla fija, sin red, sin modelo): correrlo dos veces deja los mismos archivos.
Los datos de partidas vienen de la Documentación Tipo Hack 2026 CChC (ficticia), copiados en
`kit_pruebas/partidas.py`; oferentes, RUT, precios y condiciones son inventados. El LEEME
general (`estudio/ejemplos/kit/LEEME.md`) se escribe a mano; la tabla de casos se reescribe
entre las marcas `<!-- casos -->`.
"""

from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from kit_pruebas import insumos, leeme  # noqa: E402
from kit_pruebas.casos_a import A_SANITARIAS_LIC, A_TERMINACIONES_LIC  # noqa: E402
from kit_pruebas.casos_b import B_ELECTRICAS_LIC, B_SANITARIAS_LIC  # noqa: E402
from kit_pruebas.escritura import cotizacion_csv, cotizacion_xlsx  # noqa: E402
from kit_pruebas.escritura_pdf import cotizacion_pdf  # noqa: E402
from kit_pruebas.modelo import Licitacion, Oferta  # noqa: E402
from kit_pruebas.planillas import UF_KIT, cierre, lineas, neto_esperado_clp  # noqa: E402

KIT = Path(__file__).resolve().parents[1] / "estudio" / "ejemplos" / "kit"
LICITACIONES = (B_SANITARIAS_LIC, B_ELECTRICAS_LIC, A_SANITARIAS_LIC, A_TERMINACIONES_LIC)
PARTIR_PDF_EN = 10  # filas de la primera página en el PDF de dos páginas
MARCAS = re.compile(r"(<!-- casos -->\n).*?(<!-- /casos -->)", re.S)


def escribir_cotizacion(carpeta: Path, lic: Licitacion, of: Oferta) -> dict:
    filas = lineas(lic, of)
    cierre_ = cierre(filas, of)
    numero = f"{lic.clave[:1]}{of.clave}-2026"
    ruta = carpeta / of.archivo
    if of.formato == "pdf":
        partir = PARTIR_PDF_EN if len(filas) > PARTIR_PDF_EN * 1.5 else None
        cotizacion_pdf(ruta, of, filas, cierre_, numero, partir)
    elif of.formato.startswith("csv"):
        cotizacion_csv(ruta, of, filas, cierre_, numero)
    else:
        cotizacion_xlsx(ruta, of, filas, cierre_, numero)
    return {"archivo": of.archivo, "oferente": of.oferente, "rut": of.rut,
            "formato": of.formato, "moneda": of.moneda, "iva": of.iva,
            "por_correo": of.por_correo,
            "correo": f"correo-{of.clave.lower()}.json" if of.por_correo else None,
            "partidas_esperadas": len(filas), "neto_clp_esperado": neto_esperado_clp(filas, of),
            "espera": [{"tipo": t, "codigo": c} for t, c in of.espera],
            "avisos": list(of.avisos)}


def escribir_licitacion(lic: Licitacion) -> dict:
    carpeta = KIT / lic.clave
    carpeta.mkdir(parents=True)
    insumos.itemizado_csv(carpeta / "itemizado.csv", lic)
    insumos.presupuesto_csv(carpeta / "presupuesto.csv", lic)
    insumos.invitados_json(carpeta / "invitados.json", lic)
    ofertas = [escribir_cotizacion(carpeta, lic, of) for of in lic.ofertas]
    for of in lic.ofertas:
        if of.por_correo:
            insumos.correo_licitacion(carpeta, lic, of)
    (carpeta / "LEEME.md").write_text(leeme.leeme_licitacion(lic), encoding="utf-8")
    return {"clave": lic.clave, "carpeta": lic.clave, "nombre": lic.nombre, "obra": lic.obra,
            "region": lic.region, "especialidad": lic.especialidad, "nivel": lic.nivel,
            "partidas": len(lic.partidas), "alertas_presupuesto": list(lic.alertas_presupuesto),
            "ofertas": ofertas}


def actualizar_leeme_general() -> None:
    ruta = KIT / "LEEME.md"
    if not ruta.exists():
        return
    tabla = "\n".join(["| Licitación | Cotización | Formato | Qué debería salir |",
                       "|---|---|---|---|",
                       *(leeme.fila_tabla(lic, of) for lic in LICITACIONES for of in lic.ofertas)])
    texto = ruta.read_text(encoding="utf-8")
    ruta.write_text(MARCAS.sub(lambda m: f"{m.group(1)}{tabla}\n{m.group(2)}", texto),
                    encoding="utf-8")


def generar() -> Path:
    ruta_leeme = KIT / "LEEME.md"
    leeme_general = ruta_leeme.read_text(encoding="utf-8") if ruta_leeme.exists() else None
    if KIT.exists():
        shutil.rmtree(KIT)
    KIT.mkdir(parents=True)
    if leeme_general is not None:
        (KIT / "LEEME.md").write_text(leeme_general, encoding="utf-8")
    insumos.catalogo_csv(KIT / "catalogo.csv")
    insumos.historico_precios_csv(KIT / "historico-precios.csv", LICITACIONES)
    insumos.historico_proveedores_csv(KIT / "historico-proveedores.csv", LICITACIONES)
    casos = [escribir_licitacion(lic) for lic in LICITACIONES]
    sin_lic = B_SANITARIAS_LIC.ofertas[-1]
    insumos.correo_sin_licitacion(KIT / "correo-sin-licitacion.json",
                                  KIT / B_SANITARIAS_LIC.clave / sin_lic.archivo, sin_lic)
    insumos.escribir_json(KIT / "casos.json", {
        "nota": "Casos del kit (FICTICIO). Lo lee estudio/tests/test_kit_pruebas.py.",
        "uf_kit": UF_KIT, "marca_licitacion": insumos.MARCA_LICITACION,
        "correo_sin_licitacion": "correo-sin-licitacion.json", "licitaciones": casos})
    actualizar_leeme_general()
    return KIT


if __name__ == "__main__":
    print(f"Kit escrito en {generar()}")
