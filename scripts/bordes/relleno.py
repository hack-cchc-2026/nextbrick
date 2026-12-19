"""Archivos grandes que no se versionan: se arman en la corrida a partir de uno chico.

  relleno_csv     la cotización CSV base + filas de notas sin números hasta `bytes` exactos.
  correo_relleno  un correo Postmark con ese CSV adjunto; `bytes` es el tamaño del adjunto.
"""

from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import Any

MARCA = "{{LICITACION_ID}}"
# ~300 bytes por fila: 4,4 MB quedan bajo el tope de 20.000 filas del lector.
NOTA = (";Nota de relleno ficticia: condiciones generales de la propuesta, sin precios. "
        + "Texto de anexo técnico que algunos oferentes pegan al final de la planilla. " * 3
        + ";;;;\n")


def csv_relleno(raiz: Path, base: str, bytes_: int) -> bytes:
    inicio = (raiz / base).read_bytes()
    nota = NOTA.encode("utf-8")
    faltan = max(bytes_ - len(inicio), 0)
    cuerpo = inicio + nota * (faltan // len(nota))
    return cuerpo + b";" * (bytes_ - len(cuerpo))


def correo_relleno(raiz: Path, base: str, bytes_: int) -> bytes:
    adjunto = csv_relleno(raiz, base, bytes_)
    correo = {"From": "ventas@acabadosborde.example", "FromName": "Acabados Borde SpA",
              "To": "cotizaciones@nextbrick.example", "Subject": f"Cotización [NB:{MARCA}]",
              "MessageID": f"<relleno-{bytes_}@bordes.example>",
              "Attachments": [{"Name": "oferta-grande.csv", "ContentType": "text/csv",
                               "Content": base64.b64encode(adjunto).decode("ascii")}]}
    return json.dumps(correo).encode("utf-8")


def armar(raiz: Path, generar: dict[str, Any]) -> tuple[str, bytes, str]:
    tipo, base, n = generar["tipo"], generar["base"], int(generar["bytes"])
    if tipo == "relleno_csv":
        return f"oferta-{n}.csv", csv_relleno(raiz, base, n), "text/csv"
    if tipo == "correo_relleno":
        return "correo.json", correo_relleno(raiz, base, n), "application/json"
    raise ValueError(f"generador desconocido: {tipo}")
