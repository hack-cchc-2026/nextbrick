"""Igual que `armar_licitacion.py`, pero con una anonimización más estricta (repo público).

Además de reemplazar nombre y RUT de las personas naturales, este envoltorio:
- borra el texto libre que escribió una persona natural (`DescripcionProveedor`, `Nombre de la Oferta`),
  porque a veces trae su nombre completo;
- quita correos y teléfonos de cualquier campo de texto, sea de empresa o de persona;
- pone la razón social en `NombreProveedor` (ese campo a veces trae una persona de contacto);
- trata como persona natural a las empresas individuales (E.I.R.L.) y a las sociedades cuya razón
  social es el nombre de una persona: «Empresa individual N», RUT `XX.XXX.XXX-X` y texto libre omitido.
  Las E.I.R.L. se detectan por la razón social; las demás se eligieron a mano y van como hash
  SHA-256 del RUT (16 primeros caracteres) para no dejar su nombre ni RUT en el repo. Criterio: nombre
  de pila + apellido, o dos apellidos («Pérez y Soto», «Navarro Bravo»); un solo apellido no cuenta.

Uso: python -I armar_licitacion_seguro.py CARPETA_EXTRAIDA CARPETA_SALIDA NUMERO ESPECIALIDAD
"""
import hashlib
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import armar_licitacion as base  # noqa: E402

RUT_ANONIMO = "XX.XXX.XXX-X"
TEXTO_OMITIDO = "[texto libre omitido: oferente persona natural]"
EIRL = re.compile(r"E\.?\s?I\.?\s?R\.?\s?L\b|EMPRESA\s+IND", re.IGNORECASE)
HASH_RUT_NOMBRE_PERSONA = frozenset({
    "0990fae54fd6ad63", "0c6fe45dd4a747ae", "0debbe6a67305aa4", "19fb54fcb2e5928c", "1b58ca2807af6d7c",
    "1de092a9e551904a", "404ecdacef95c6b4", "48948b9eb6257634", "4ac4bb616b2cca18", "4f149a1830448702",
    "537a90c727cb5c6c", "542ee8125c3f616e", "5c1ef2636d9763d8", "5ddb567f65f0ee0f", "6ae885a20f3483ac",
    "6d1b2108f9ee5b16", "77bc8ce97315db35", "77db437c33c8f905", "7902b6d6dcb56962", "8c1af326cd311f98",
    "9dfb3a176a0eeba9", "9e446100a7f59ecb", "a370d3b9a7e8b7bc", "b4021777234011c0", "b730cbd90622e513",
    "c6cc9394ed405c6a", "c86eaa052273d921", "cd625233ffa6f855", "d7bd6cd63f327a72", "e0a10cb7070db063",
    "e12152de8a5c6e3f", "e56c704eb54a866b", "f28cc785e6755aa7", "fb36465d81ce398a",
})
COLUMNAS_PERSONA = ("NombreProveedor", "RazonSocialProveedor", "CodigoProveedor", "CodigoSucursalProveedor")
CAMPOS_LIBRES_PERSONA = ("DescripcionProveedor", "Nombre de la Oferta")
CORREO = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
# Solo formatos claramente telefónicos (con +56 o un 9 de celular separado), para no tocar montos.
TELEFONO = re.compile(r"\+?56[\s-]?\(?\d{1,2}\)?[\s-]?\d{3,4}[\s-]?\d{4}\b|\b9[\s-]\d{4}[\s-]?\d{4}\b")
NUMERO = re.compile(r"^\s*-?[\d.,eE+-]+\s*$")


def sin_contactos(texto: str) -> str:
    if NUMERO.match(texto or ""):
        return texto
    return TELEFONO.sub("[teléfono omitido]", CORREO.sub("[correo omitido]", texto or ""))


def limpiar_fila(fila: dict) -> dict:
    nueva = {k: sin_contactos(v) if isinstance(v, str) else v for k, v in fila.items()}
    nueva["NombreProveedor"] = nueva.get("RazonSocialProveedor") or ""
    if fila.get("RutProveedor") == RUT_ANONIMO:
        nueva.update({c: TEXTO_OMITIDO for c in CAMPOS_LIBRES_PERSONA})
    return nueva


def hash_rut(rut: str) -> str:
    return hashlib.sha256(rut.strip().upper().encode()).hexdigest()[:16]


def es_empresa_individual(fila: dict) -> bool:
    rut = fila.get("RutProveedor") or ""
    if not rut or rut in ("NA", RUT_ANONIMO):
        return False
    razon = f"{fila.get('RazonSocialProveedor') or ''} {fila.get('NombreProveedor') or ''}"
    return bool(EIRL.search(razon)) or hash_rut(rut) in HASH_RUT_NOMBRE_PERSONA


def anonimizar_empresas_individuales(filas: list[dict]) -> tuple[list[dict], dict[str, str]]:
    alias: dict[str, str] = {}
    salida = []
    for f in filas:
        if es_empresa_individual(f):
            nombre = alias.setdefault(f["RutProveedor"].upper(), f"Empresa individual {len(alias) + 1}")
            f = {**f, **{c: "" for c in COLUMNAS_PERSONA}, "RutProveedor": RUT_ANONIMO,
                 "NombreProveedor": nombre, "RazonSocialProveedor": nombre}
        salida.append(f)
    return salida, alias


_anonimizar_base = base.anonimizar


def anonimizar(filas: list[dict]) -> tuple[list[dict], dict[str, str]]:
    salida, alias = _anonimizar_base(filas)
    salida, alias_empresas = anonimizar_empresas_individuales(salida)
    return [limpiar_fila(f) for f in salida], {**alias, **alias_empresas}


base.anonimizar = anonimizar

if __name__ == "__main__":
    base.main(*sys.argv[1:5])
