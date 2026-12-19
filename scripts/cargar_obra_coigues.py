"""Carga la obra de demo «Conjunto Los Coigües» por la API pública, como lo haría una persona.

    # local (backend en memoria levantado con INGESTA_SECRETO=algo-local):
    INGESTA_SECRETO=algo-local uv run python scripts/cargar_obra_coigues.py http://127.0.0.1:18840
    # producción: las cotizaciones «por correo» se mandan de verdad a CloudMailin por SMTP
    uv run python scripts/cargar_obra_coigues.py https://nextbrick-tawny.vercel.app --correo smtp

Pasos: catálogo, histórico (modo «sumar»: no toca lo que ya hay), crear la licitación,
presupuesto, invitados, las cotizaciones de la web (una cada ~21 s por el límite de 3 por minuto)
y las de correo. Con `--correo postmark` (por omisión) las de correo van como JSON Postmark al
webhook con `X-Ingesta-Secreto` (el secreto SOLO de la variable de entorno INGESTA_SECRETO); con
`--correo smtp` se envían al MX de CloudMailin con `[NB:<id>]` en el asunto. Al final imprime el id.
"""

from __future__ import annotations

import argparse
import json
import os
import smtplib
import sys
import time
from email.message import EmailMessage
from email.utils import formataddr
from pathlib import Path

import httpx

CARPETA = Path(__file__).resolve().parents[1] / "estudio" / "ejemplos" / "obra-coigues"
BUZON = "bea451aa98e9d8257ebc@cloudmailin.net"
MX_CLOUDMAILIN = "us.cloudmailin.net"
PAUSA_SUBIDAS_S = 21
TIPOS = {".xlsx": ("application", "vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
         ".csv": ("text", "csv"), ".pdf": ("application", "pdf")}


def _ok(r: httpx.Response, paso: str) -> dict:
    if r.status_code >= 400:
        sys.exit(f"{paso}: HTTP {r.status_code} · {r.text[:400]}")
    print(f"✓ {paso} ({r.status_code})")
    return r.json()


def _archivo(nombre: str) -> dict:
    return {"archivo": (nombre, (CARPETA / nombre).read_bytes())}


def preparar(c: httpx.Client, caso: dict) -> str:
    _ok(c.post("/catalogo/importar", files=_archivo("catalogo.csv")), "catálogo")
    _ok(c.post("/historico/precios", params={"modo": "sumar"},
               files=_archivo("historico-precios.csv")), "histórico de precios")
    _ok(c.post("/historico/proveedores", params={"modo": "sumar"},
               files=_archivo("historico-proveedores.csv")), "histórico de proveedores")
    lic = _ok(c.post("/licitaciones", data={
        "nombre": caso["nombre"], "obra": caso["obra"], "region": caso["region"],
        "especialidad": caso["especialidad"], "criterio_mandante": caso["criterio_mandante"]},
        files={"itemizado": ("itemizado.csv", (CARPETA / "itemizado.csv").read_bytes())}),
        "licitación creada")
    lid = lic["id"]
    _ok(c.put(f"/licitaciones/{lid}/presupuesto", files=_archivo("presupuesto.csv")),
        "presupuesto")
    _ok(c.post(f"/licitaciones/{lid}/invitados",
               json=json.loads((CARPETA / "invitados.json").read_text(encoding="utf-8"))),
        "invitados")
    return lid


def subir_web(c: httpx.Client, lid: str, ofertas: list[dict]) -> None:
    for i, of in enumerate(ofertas):
        if i:
            time.sleep(PAUSA_SUBIDAS_S)
        r = c.post(f"/licitaciones/{lid}/cotizaciones",
                   data={"oferente": of["oferente"], "rut": of["rut"]},
                   files=_archivo(of["archivo"]))
        d = _ok(r, f"cotización {of['archivo']}")
        print(f"   partidas: {d.get('partidas_leidas')} · hallazgos nuevos: "
              f"{len(d.get('hallazgos_nuevos') or [])}")


def correo_postmark(base: str, lid: str, of: dict) -> None:
    secreto = os.environ.get("INGESTA_SECRETO", "").strip()
    if not secreto:
        sys.exit("Falta INGESTA_SECRETO en el entorno para el correo Postmark.")
    texto = (CARPETA / of["correo"]).read_text(encoding="utf-8").replace(
        "{{LICITACION_ID}}", lid)
    r = httpx.post(f"{base}/api/estudio/ingesta/correo", content=texto.encode(),
                   headers={"Content-Type": "application/json", "X-Ingesta-Secreto": secreto},
                   timeout=180)
    d = _ok(r, f"correo {of['correo']}")
    print(f"   estado: {d.get('estado')} · oferente: {d.get('oferente')}")


def correo_smtp(lid: str, caso: dict, of: dict) -> None:
    m = EmailMessage()
    m["From"] = formataddr((of["oferente"], of["contacto"]))
    m["To"] = BUZON
    m["Subject"] = f"[NB:{lid}] Cotización climatización - {caso['obra']}"
    m.set_content(f"Estimados: adjuntamos nuestra cotización para {caso['obra']}. Saludos, "
                  f"{of['oferente']} (correo ficticio de la obra de demo NextBrick).")
    ruta = CARPETA / of["archivo"]
    tipo, sub = TIPOS[ruta.suffix]
    m.add_attachment(ruta.read_bytes(), maintype=tipo, subtype=sub, filename=ruta.name)
    with smtplib.SMTP(MX_CLOUDMAILIN, 25, timeout=30) as s:
        s.ehlo("nextbrick-prueba.local")
        if s.has_extn("starttls"):
            s.starttls()
            s.ehlo("nextbrick-prueba.local")
        print(f"✓ correo SMTP {ruta.name}: {s.send_message(m) or 'aceptado'}")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("url_base", help="p. ej. http://127.0.0.1:18840")
    p.add_argument("--correo", choices=("postmark", "smtp", "no"), default="postmark")
    p.add_argument("--licitacion", help="usar una licitación ya creada (solo sube)")
    args = p.parse_args()
    base = args.url_base.rstrip("/")
    caso = json.loads((CARPETA / "caso.json").read_text(encoding="utf-8"))
    with httpx.Client(base_url=f"{base}/api/estudio", timeout=180) as c:
        lid = args.licitacion or preparar(c, caso)
        subir_web(c, lid, [o for o in caso["ofertas"] if not o["por_correo"]])
    for of in (o for o in caso["ofertas"] if o["por_correo"]):
        if args.correo == "postmark":
            time.sleep(PAUSA_SUBIDAS_S)
            correo_postmark(base, lid, of)
        elif args.correo == "smtp":
            correo_smtp(lid, caso, of)
    print(f"\nLicitación: {lid}\nApp: {base}/?obra={lid}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
