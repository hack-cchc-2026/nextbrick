"""Casos del webhook de correo (formato Postmark salvo que se diga). El corredor reemplaza
`{{LICITACION_ID}}` por la licitación base recién creada."""

from __future__ import annotations

import base64
from pathlib import Path

from bordes.base import (DESTINO, INVITADOS, MARCA_LICITACION, adjunto_postmark,
                         asunto_con_codigo, correo_postmark, escribir_csv, escribir_json,
                         escribir_xlsx, filas_base, hoja)
from bordes.caso import OK, Json, caso, correo

G = "correo"
LIMITE = INVITADOS[1]


def _limpio(dir_: Path) -> bytes:
    escribir_xlsx(dir_ / "oferta-limpia.xlsx", [("Cotización", hoja(filas_base("correo")))])
    escribir_csv(dir_ / "oferta-limpia.csv", hoja(filas_base("correo"), texto=True))
    return (dir_ / "oferta-limpia.xlsx").read_bytes()


def _por_capitulo(dir_: Path) -> list[dict]:
    """La oferta partida en 5 archivos (uno por grupo de partidas), como mandan algunos."""
    filas = filas_base("capitulos")
    grupos = [filas[i:i + 4] for i in range(0, len(filas), 4)]
    adjuntos = []
    for n, grupo in enumerate(grupos, start=1):
        ruta = dir_ / f"capitulo-{n}.xlsx"
        escribir_xlsx(ruta, [("Cotización", hoja(grupo))])
        adjuntos.append(adjunto_postmark(ruta.name, ruta.read_bytes()))
    return adjuntos


def _json(dir_: Path, nombre: str, datos: dict) -> str:
    escribir_json(dir_ / nombre, datos)
    return f"{G}/{nombre}"


def _cloudmailin(adjunto: bytes) -> dict:
    return {"envelope": {"to": f"cotizaciones+{MARCA_LICITACION}@nextbrick.example",
                         "from": LIMITE.contacto},
            "headers": {"from": f"{LIMITE.nombre} <{LIMITE.contacto}>",
                        "to": [DESTINO, "otro@nextbrick.example"],
                        "subject": "Re: RV: cotización (sin código en el asunto)",
                        "date": "Sat, 19 Dec 2026 10:00:00 -0300",
                        "message_id": "<borde-cloudmailin@bordes.example>"},
            "plain": "Correo FICTICIO.",
            "attachments": [{"file_name": "oferta.xlsx", "content_type": "application/"
                             "vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                             "content": base64.b64encode(adjunto).decode("ascii")}]}


def generar(raiz: Path) -> list[Json]:
    dir_ = raiz / G
    xlsx = _limpio(dir_)
    limpio = adjunto_postmark("oferta.xlsx", xlsx)
    raro = ("Cotización N°123 (versión FINAL final) – Ñandú & Cía. #1 😀 ／..\\ "
            + "x" * 180 + ".xlsx")
    pm = correo_postmark
    procesado: Json = {"status": OK, "estado_correo": "procesado", "adjuntos_cargados": 1}
    return [
        caso("correo-sin-adjuntos", G, "Correo sin adjuntos",
             "Queda en la bandeja como sin_adjunto.",
             [correo(_json(dir_, "sin-adjuntos.json", pm(asunto_con_codigo(), [], "<b1@b.example>")),
                     {"status": OK, "estado_correo": "sin_adjunto"})]),
        caso("correo-adjunto-no-soportado", G, "Solo trae un .docx y una firma .png",
             "sin_adjunto, con los dos adjuntos anotados como omitidos.",
             [correo(_json(dir_, "adjunto-no-soportado.json", pm(asunto_con_codigo(), [
                 adjunto_postmark("cotizacion.docx", b"PK\x03\x04 docx ficticio"),
                 adjunto_postmark("firma.png", b"\x89PNG\r\n\x1a\n ficticio")],
                 "<b2@b.example>")), {"status": OK, "estado_correo": "sin_adjunto"})]),
        caso("correo-codigo-inexistente", G, "Asunto con [NB:no-existe-999]",
             "sin_licitacion, con un motivo que nombra el código.",
             [correo(_json(dir_, "codigo-inexistente.json", pm(
                 "Cotización [NB:no-existe-999]", [limpio], "<b3@b.example>")),
                 {"status": OK, "estado_correo": "sin_licitacion",
                  "detalle_contiene": ["no-existe-999"]})]),
        caso("correo-dos-codigos", G, "Asunto con dos códigos de licitación",
             "Es ambiguo: debería quedar en la bandeja (sin_licitacion) para que una persona "
             "elija, no cargarse en la primera en silencio.",
             [correo(_json(dir_, "dos-codigos.json", pm(
                 f"[NB:otra-licitacion-borde] y [NB:{MARCA_LICITACION}] cotización",
                 [limpio], "<b4@b.example>")),
                 {"status": OK, "estado_correo": "sin_licitacion"})]),
        caso("correo-asunto-emojis", G, "Asunto con emojis y tildes",
             "Se rutea y procesa igual.",
             [correo(_json(dir_, "asunto-emojis.json", pm(
                 asunto_con_codigo("🏗️ Cotización Terminaciones — Ñuñoa ✅ «urgente»"),
                 [limpio], "<b5@b.example>")), procesado)]),
        caso("correo-remitente-mayusculas", G, "Remitente en MAYÚSCULAS y sin nombre",
             "Calza con el invitado por su correo (sin importar mayúsculas).",
             [correo(_json(dir_, "remitente-mayusculas.json", pm(
                 asunto_con_codigo(), [limpio], "<b6@b.example>",
                 de=LIMITE.contacto.upper(), nombre="")),
                 {**procesado, "oferente": LIMITE.nombre})]),
        caso("correo-adjunto-nombre-raro", G, "Adjunto con nombre de 250 caracteres, emoji, "
             "barras y tildes",
             "El nombre se sanea y el adjunto se carga.",
             [correo(_json(dir_, "adjunto-nombre-raro.json", pm(
                 asunto_con_codigo(), [adjunto_postmark(raro[:250], xlsx)], "<b7@b.example>")),
                 procesado)]),
        caso("correo-repetido", G, "El mismo correo (mismo Message-ID) llega dos veces",
             "El segundo responde duplicado=true y no carga otra versión.",
             [correo(_json(dir_, "repetido.json", pm(asunto_con_codigo(), [limpio],
                                                     "<repetido@b.example>")), procesado),
              correo(f"{G}/repetido.json", {"status": OK, "duplicado": True,
                                            "version_vigente": 1})]),
        caso("correo-base64-invalido", G, "Adjunto .xlsx con base64 roto",
             "Queda como error con motivo; nunca 500 ni 503.",
             [correo(_json(dir_, "base64-invalido.json", pm(asunto_con_codigo(), [
                 {"Name": "oferta.xlsx", "ContentType": "application/octet-stream",
                  "Content": "esto no es base64 !!!"}], "<b9@b.example>")),
                 {"status": OK, "estado_correo": "error"})]),
        caso("correo-cinco-adjuntos", G, "Una oferta partida en 5 adjuntos (uno por grupo de "
             "partidas)",
             "Los 5 se cargan y la oferta queda con las 19 partidas (o al menos un aviso); "
             "no debería quedarse solo con el último archivo y marcar 15 omisiones.",
             [correo(_json(dir_, "cinco-adjuntos.json", pm(
                 asunto_con_codigo(), _por_capitulo(dir_), "<b10@b.example>")),
                 {"status": OK, "estado_correo": "procesado", "adjuntos_cargados": 5,
                  "sin_hallazgos_tipo": ["omision"]})]),
        caso("correo-cloudmailin-codigo-en-direccion", G, "CloudMailin: código en la dirección "
             "(cotizaciones+<id>@) y `to` como lista",
             "Se rutea por la dirección del sobre y se procesa.",
             [correo(_json(dir_, "cloudmailin-direccion.json", _cloudmailin(xlsx)), procesado)]),
        caso("correo-sobre-512kb", G, "Correo de ~600 KB (sobre el tope de CloudMailin gratis)",
             "CloudMailin gratis lo rechaza antes de llegar (512 KB): este caso solo prueba que "
             "el backend, si le llega, lo procesa. Se arma en la corrida (no se versiona).",
             [correo(generar={"tipo": "correo_relleno", "base": f"{G}/oferta-limpia.csv",
                              "bytes": 600_000}, esperado={**procesado, "max_s": 15})],
             rapido=False),
    ]

