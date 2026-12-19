"""Lo que se carga antes de las cotizaciones: catálogo, histórico, itemizado, presupuesto,
invitados, y los correos de prueba (formato Postmark inbound). Todo ficticio."""

from __future__ import annotations

import base64
import json
import random
from pathlib import Path

from kit_pruebas.escritura import chileno, escribir_csv
from kit_pruebas.modelo import Licitacion, Oferta
from kit_pruebas.partidas import catalogo_del_kit
from kit_pruebas.planillas import SEMILLA
from kit_pruebas.rut import rut

MARCA_LICITACION = "{{LICITACION_ID}}"
DESTINO_CORREO = "cotizaciones@nextbrick.example"
TIPOS = {".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
         ".csv": "text/csv", ".pdf": "application/pdf"}
# Histórico: cuatro contratos por partida, alrededor del P.U. de la organización (mediana 1,0).
FACTORES_HISTORICO = (0.97, 0.99, 1.01, 1.03)
FECHAS_HISTORICO = ("2025-03-14", "2025-08-22", "2026-01-19", "2026-06-30")
OBRAS_HISTORICO = {"08": ("Edificio Lomas de Chepe", "Condominio Andalién", "Torre Collao",
                          "Condominio Hualqui Alto"),
                   "13": ("Edificio Plaza Egaña", "Torre Irarrázaval", "Edificio Los Jardines",
                          "Condominio Quilín")}
RUTS_HISTORICO = (rut(76111305), rut(77222418), rut(76333529), rut(77444632))


def catalogo_csv(ruta: Path) -> Path:
    filas = [["Código", "Nombre", "Unidad", "Especialidad", "Sinónimos"],
             *([p.codigo, p.nombre, p.unidad, p.especialidad, p.sinonimo]
               for p in catalogo_del_kit())]
    return escribir_csv(ruta, filas, ";")


def historico_precios_csv(ruta: Path, licitaciones: tuple[Licitacion, ...]) -> Path:
    filas = [["Histórico de precios pagados (FICTICIO - kit de pruebas NextBrick)"],
             ["fecha", "region", "rut_proveedor", "obra", "codigo", "descripcion", "unidad",
              "precio_unitario", "moneda"]]
    vistos: set[tuple[str, str]] = set()
    for lic in licitaciones:
        for p in lic.partidas:
            if (lic.region, p.codigo) in vistos:
                continue
            vistos.add((lic.region, p.codigo))
            for fecha, obra, rut_, f in zip(FECHAS_HISTORICO, OBRAS_HISTORICO[lic.region],
                                            RUTS_HISTORICO, FACTORES_HISTORICO, strict=True):
                filas.append([fecha, lic.region, rut_, obra, p.codigo, p.nombre, p.unidad,
                              chileno(round(p.pu_uf * f, 4), 4), "UF"])
    return escribir_csv(ruta, filas, ";")


def historico_proveedores_csv(ruta: Path, licitaciones: tuple[Licitacion, ...]) -> Path:
    """Contratos cerrados de los oferentes del kit: aumento de obra, atraso y PPC."""
    rng = random.Random(f"{SEMILLA}-proveedores")
    filas = [["rut", "razon_social", "obra", "aumento_obra_pct", "atraso_dias", "ppc",
              "semanas_ppc"]]
    for lic in licitaciones:
        obras = OBRAS_HISTORICO[lic.region]
        for of in lic.ofertas:
            for obra in obras[: rng.randint(1, 3)]:
                filas.append([of.rut, of.oferente, obra, rng.randint(0, 14), rng.randint(0, 35),
                              rng.randint(55, 95), rng.randint(12, 40)])
    return escribir_csv(ruta, filas, ";")


def itemizado_csv(ruta: Path, lic: Licitacion) -> Path:
    filas = [[f"Itemizado del estudio · {lic.nombre} (FICTICIO)"],
             ["Código", "Descripción", "Unidad", "Cantidad"],
             *([p.codigo, p.nombre, p.unidad, chileno(p.cantidad, 2)] for p in lic.partidas)]
    return escribir_csv(ruta, filas, ";")


def presupuesto_csv(ruta: Path, lic: Licitacion) -> Path:
    """P.U. de la organización en UF (el backend los pasa a pesos con la UF del día)."""
    filas = [[f"Presupuesto del estudio · {lic.nombre} (FICTICIO)"],
             ["Código", "Descripción", "Unidad", "Cantidad", "P.U. presupuesto (UF)"],
             *([p.codigo, p.nombre, p.unidad, chileno(p.cantidad, 2), chileno(p.pu_uf, 4)]
               for p in lic.partidas)]
    return escribir_csv(ruta, filas, ";")


def invitados_json(ruta: Path, lic: Licitacion) -> Path:
    datos = [{"nombre": of.oferente, "rut": of.rut, "contacto": of.contacto}
             for of in lic.ofertas]
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return ruta


def correo_postmark(adjunto: Path, of: Oferta, asunto: str, para: str, id_mensaje: str) -> dict:
    contenido = adjunto.read_bytes()
    return {
        "From": of.contacto, "FromName": of.oferente, "To": para, "OriginalRecipient": para,
        "Subject": asunto, "MessageID": id_mensaje, "Date": "Sat, 19 Dec 2026 09:00:00 -0300",
        "TextBody": f"Estimados: adjuntamos nuestra cotización. Saludos, {of.oferente} "
                    "(correo ficticio del kit de pruebas).",
        "Attachments": [{"Name": adjunto.name, "ContentType": TIPOS[adjunto.suffix],
                         "Content": base64.b64encode(contenido).decode("ascii"),
                         "ContentLength": len(contenido)}],
    }


def escribir_json(ruta: Path, datos: object) -> Path:
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return ruta


def correo_licitacion(carpeta: Path, lic: Licitacion, of: Oferta) -> Path:
    asunto = f"Cotización {lic.especialidad} - {lic.obra} [NB:{MARCA_LICITACION}]"
    datos = correo_postmark(carpeta / of.archivo, of, asunto, DESTINO_CORREO,
                            f"<kit-{lic.clave.lower()}-{of.clave.lower()}@kit.example>")
    return escribir_json(carpeta / f"correo-{of.clave.lower()}.json", datos)


def correo_sin_licitacion(ruta: Path, adjunto: Path, of: Oferta) -> Path:
    """Sin código [NB:…] ni dirección cotizaciones+<id>@: cae a la bandeja como sin_licitacion."""
    datos = correo_postmark(adjunto, of, "Cotización instalaciones (sin referencia)",
                            DESTINO_CORREO, "<kit-sin-licitacion@kit.example>")
    return escribir_json(ruta, datos)
