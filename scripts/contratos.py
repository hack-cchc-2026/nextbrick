"""Genera `docs/contratos.md` (contratos de `/api/estudio` para el front) desde el OpenAPI.

    uv run python scripts/contratos.py              # regenera docs/contratos.md
    uv run python scripts/contratos.py --ejemplos   # además recaptura los ejemplos de respuesta

El documento sale del OpenAPI de la app (`api.index.crear_app().openapi()`), que ya trae los
metadatos de `estudio/src/nextbrick_estudio/contratos_rutas.py`. Con `--ejemplos` recorre el
flujo completo contra la demo en memoria (sin red, sin modelo, sin base) y guarda respuestas
recortadas en `contratos_ejemplos.json`; el OpenAPI las usa como ejemplo de respuesta.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RAIZ), str(RAIZ / "estudio" / "src")]

PREFIJO = "/api/estudio"
DOC = RAIZ / "docs" / "contratos.md"
EJEMPLOS_DIR = RAIZ / "estudio" / "ejemplos"
URL_BASE = "https://nextbrick-tawny.vercel.app"
LICITACION = "mirador-sanitarias"
MAX_ITEMS = 2
MAX_TEXTO = 200
VARIABLES_FUERA = ("DATABASE_URL", "POSTGRES_URL", "ANTHROPIC_API_KEY", "OPENAI_API_KEY",
                   "LLM_PROVIDER")
SECRETO_FALSO = "secreto-de-ejemplo"  # solo vive en este proceso, para capturar el webhook

# Flujo de uso: título de cada etapa y las áreas (tags) que la forman.
FLUJO = (
    ("1. Crear la licitación", ("licitaciones", "presupuesto")),
    ("2. Invitar oferentes", ("invitados",)),
    ("3. Recibir cotizaciones", ("cotizaciones", "ingesta")),
    ("4. Revisar hallazgos", ("hallazgos", "agente")),
    ("5. Consultar al oferente", ("consultas",)),
    ("6. Negociar y adjudicar", ("adjudicación",)),
    ("7. Informe y exportes", ("exportes",)),
    ("8. Cierre", ("cierre",)),
    ("Memoria de la empresa", ("histórico", "sinónimos", "referencias")),
    ("Auditoría", ("auditoría",)),
    ("Salud", ("salud",)),
)

# Valores de ejemplo para los parámetros de ruta en los curl.
VALORES_RUTA = {"licitacion_id": LICITACION, "hallazgo_id": "<hallazgo_id>",
                "correo_id": "<correo_id>", "sinonimo_id": "<sinonimo_id>",
                "codigo": "<codigo_nb>"}

# Campos de archivo en multipart: qué ejemplo del repo sirve para probarlos.
ARCHIVOS = {
    "POST /licitaciones": {"itemizado": "itemizado-ejemplo.csv"},
    "POST /licitaciones/{licitacion_id}/cotizaciones": {"archivo": "cotizacion-ejemplo.csv"},
    "POST /historico/precios": {"archivo": "historico-precios-ejemplo.csv"},
    "POST /historico/proveedores": {"archivo": "historico-proveedores-ejemplo.csv"},
}
# Ajustes a mano del curl generado: URL distinta, cabeceras o cuerpo de ejemplo.
CURL_AJUSTES: dict[str, dict[str, Any]] = {
    "DELETE /licitaciones/{licitacion_id}": {"ruta": {"licitacion_id": "<id_de_una_creada>"}},
    "POST /ingesta/correo": {
        "cabeceras": ['X-Ingesta-Secreto: $INGESTA_SECRETO'],
        "cuerpo": {"de": "ventas@proveedor.cl", "asunto": "Cotización [NB:mirador-sanitarias]",
                   "adjuntos": [{"nombre": "cotizacion.csv", "tipo": "text/csv",
                                 "contenido_base64": "<base64>"}]}},
    "PUT /licitaciones/{licitacion_id}/presupuesto": {
        "cuerpo": [{"codigo": "<codigo_nb>", "pu_estimado_clp": 15900}]},
    "POST /licitaciones/{licitacion_id}/reiniciar-demo": {
        "ruta": {"licitacion_id": "climatizacion-y-envolvente-termica-conjunto-los-2518f1"},
        "cuerpo": {"punto": "antes_correo"}},
    "GET /licitaciones/{licitacion_id}/cuadro.xlsx": {"salida": "cuadro.xlsx"},
    "GET /licitaciones/{licitacion_id}/informe.pdf": {"salida": "informe.pdf"},
}
CAMPOS_MULTIPART = {
    "nombre": "Edificio de prueba", "obra": "Obra de prueba", "region": "07",
    "especialidad": "sanitarias", "criterio_mandante": "equilibrado",
    "oferente": "Montajes Quebrada Verde",
}


# --- ejemplos --------------------------------------------------------------------------------

def recortar(valor: Any) -> Any:
    """Listas a sus primeros elementos y textos largos cortados: ejemplos legibles."""
    if isinstance(valor, dict):
        return {k: recortar(v) for k, v in valor.items()}
    if isinstance(valor, list):
        return [recortar(v) for v in valor[:MAX_ITEMS]]
    if isinstance(valor, str) and len(valor) > MAX_TEXTO:
        return valor[:MAX_TEXTO] + "…"
    return valor


def _cliente():
    import urllib.request

    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from nextbrick_estudio import gasto
    from nextbrick_estudio.api import crear_router, crear_servicio_demo
    from nextbrick_estudio.ingesta_bandeja import BandejaMemoria
    from nextbrick_estudio.pipeline import cargar_recursos
    from nextbrick_estudio.repositorio import RepositorioMemoria
    from nextbrick_estudio.uf import uf_respaldo

    def sin_red(*_: object, **__: object) -> None:
        raise RuntimeError("La captura de ejemplos no sale a la red")

    urllib.request.urlopen = sin_red  # type: ignore[assignment]
    gasto.usar_almacen(RepositorioMemoria())
    servicio = crear_servicio_demo(uf=uf_respaldo(cargar_recursos().config.uf))
    bandeja = BandejaMemoria()
    app = FastAPI()
    app.include_router(crear_router(lambda: servicio, redactor=lambda: None,
                                    interprete=lambda: None, llm_respuestas=lambda: None,
                                    bandeja_correo=lambda: bandeja), prefix=PREFIJO)
    return TestClient(app)


def _archivo(nombre: str) -> tuple[str, bytes, str]:
    return nombre, (EJEMPLOS_DIR / nombre).read_bytes(), "text/csv"


def capturar() -> dict[str, Any]:
    """Recorre el flujo de uso y devuelve `{"MÉTODO /ruta": respuesta recortada}`."""
    for nombre in VARIABLES_FUERA:
        os.environ.pop(nombre, None)
    os.environ["INGESTA_SECRETO"] = SECRETO_FALSO
    c = _cliente()
    lic = f"/licitaciones/{LICITACION}"
    out: dict[str, Any] = {}

    def guardar(clave: str, pedido: Callable[[], Any]) -> Any:
        r = pedido()
        if r.status_code >= 300:
            print(f"  aviso: {clave} -> {r.status_code} {r.text[:120]}", file=sys.stderr)
            return None
        datos = r.json()
        out[clave] = recortar(datos)
        return datos

    guardar("GET /licitaciones", lambda: c.get(f"{PREFIJO}/licitaciones"))
    creada = guardar("POST /licitaciones", lambda: c.post(
        f"{PREFIJO}/licitaciones", data={k: CAMPOS_MULTIPART[k] for k in (
            "nombre", "obra", "region", "especialidad", "criterio_mandante")},
        files={"itemizado": _archivo("itemizado-ejemplo.csv")}))
    guardar("GET /licitaciones/{licitacion_id}", lambda: c.get(PREFIJO + lic))
    guardar("POST /licitaciones/{licitacion_id}/cotizaciones", lambda: c.post(
        f"{PREFIJO}{lic}/cotizaciones", data={"oferente": CAMPOS_MULTIPART["oferente"]},
        files={"archivo": _archivo("cotizacion-ejemplo.csv")}))
    hallazgos = guardar("GET /licitaciones/{licitacion_id}/hallazgos",
                        lambda: c.get(f"{PREFIJO}{lic}/hallazgos")) or []
    _capturar_consulta(c, lic, hallazgos, guardar)
    guardar("GET /licitaciones/{licitacion_id}/consultas",
            lambda: c.get(f"{PREFIJO}{lic}/consultas"))
    if hallazgos:
        guardar("POST /hallazgos/{hallazgo_id}/decision", lambda: c.post(
            f"{PREFIJO}/hallazgos/{hallazgos[0]['id']}/decision",
            json={"decision": "confirmar", "autor": "Ana"}))
    ranking = guardar("GET /licitaciones/{licitacion_id}/ranking",
                      lambda: c.get(f"{PREFIJO}{lic}/ranking?preset=equilibrado")) or {}
    primero = (ranking.get("oferentes") or [{}])[0].get("oferente")
    if primero:
        guardar("POST /licitaciones/{licitacion_id}/adjudicacion", lambda: c.post(
            f"{PREFIJO}{lic}/adjudicacion", json={"oferente": primero, "autor": "Ana"}))
        guardar("POST /licitaciones/{licitacion_id}/cierre", lambda: c.post(
            f"{PREFIJO}{lic}/cierre", json={"monto_final_clp": 98_500_000,
                                            "fecha_termino": "2026-11-30", "atraso_dias": 12}))
        guardar("GET /licitaciones/{licitacion_id}/cierre", lambda: c.get(f"{PREFIJO}{lic}/cierre"))
    guardar("GET /licitaciones/{licitacion_id}/presupuesto",
            lambda: c.get(f"{PREFIJO}{lic}/presupuesto"))
    guardar("POST /licitaciones/{licitacion_id}/agente", lambda: c.post(f"{PREFIJO}{lic}/agente"))
    guardar("GET /licitaciones/{licitacion_id}/agente", lambda: c.get(f"{PREFIJO}{lic}/agente"))
    guardar("GET /licitaciones/{licitacion_id}/contexto-cad",
            lambda: c.get(f"{PREFIJO}{lic}/contexto-cad"))
    _capturar_memoria(c, guardar)
    # la demo ya está adjudicada (no recibe cotizaciones): el correo se asigna a la creada
    _capturar_ingesta(c, guardar, creada["id"] if creada else LICITACION)
    guardar("GET /licitaciones/{licitacion_id}/auditoria",
            lambda: c.get(f"{PREFIJO}{lic}/auditoria"))
    guardar("GET /auditoria", lambda: c.get(f"{PREFIJO}/auditoria"))
    guardar("POST /licitaciones/{licitacion_id}/reiniciar",
            lambda: c.post(f"{PREFIJO}{lic}/reiniciar"))
    if creada:
        guardar("DELETE /licitaciones/{licitacion_id}",
                lambda: c.delete(f"{PREFIJO}/licitaciones/{creada['id']}"))
    return out


def _capturar_consulta(c, lic: str, hallazgos: list[dict], guardar) -> None:
    for h in hallazgos:
        base = f"{PREFIJO}{lic}/hallazgos/{h['id']}/consulta"
        if c.post(base).status_code != 200:
            continue
        guardar("POST /licitaciones/{licitacion_id}/hallazgos/{hallazgo_id}/consulta",
                lambda: c.post(base))
        guardar("POST /licitaciones/{licitacion_id}/hallazgos/{hallazgo_id}/consulta/enviada",
                lambda: c.post(f"{base}/enviada", json={}))
        guardar("POST /licitaciones/{licitacion_id}/hallazgos/{hallazgo_id}/consulta/respuesta",
                lambda: c.post(f"{base}/respuesta", json={
                    "texto": "Revisamos la cantidad: corresponde a lo del plano."}))
        return


def _capturar_memoria(c, guardar) -> None:
    guardar("GET /precios-publicos", lambda: c.get(f"{PREFIJO}/precios-publicos"))
    codigos = (c.get(f"{PREFIJO}/precios-publicos").json().get("codigos") or [])
    if codigos:
        codigo = codigos[0] if isinstance(codigos[0], str) else codigos[0].get("codigo")
        guardar("GET /precios-publicos/{codigo}",
                lambda: c.get(f"{PREFIJO}/precios-publicos/{codigo}"))
    guardar("GET /historico", lambda: c.get(f"{PREFIJO}/historico"))
    for tipo in ("precios", "proveedores"):
        archivo = ARCHIVOS[f"POST /historico/{tipo}"]["archivo"]
        guardar(f"POST /historico/{tipo}", lambda: c.post(
            f"{PREFIJO}/historico/{tipo}?modo=sumar", files={"archivo": _archivo(archivo)}))
    guardar("DELETE /historico/cargado", lambda: c.delete(f"{PREFIJO}/historico/cargado"))
    sinonimos = guardar("GET /sinonimos", lambda: c.get(f"{PREFIJO}/sinonimos")) or {}
    codigo = ((sinonimos.get("catalogo") or [{}])[0]).get("codigo")
    if codigo:
        nuevo = guardar("POST /sinonimos", lambda: c.post(
            f"{PREFIJO}/sinonimos", json={"texto": "zanja excavada a mano", "codigo": codigo}))
        if nuevo and nuevo.get("id"):
            guardar("DELETE /sinonimos/{sinonimo_id}",
                    lambda: c.delete(f"{PREFIJO}/sinonimos/{nuevo['id']}"))


def _capturar_ingesta(c, guardar, destino: str) -> None:
    adjunto = base64.b64encode((EJEMPLOS_DIR / "cotizacion-ejemplo.csv").read_bytes()).decode()
    correo = {"de": "ventas@desconocido.cl", "para": "cotizaciones@nextbrick.cl",
              "asunto": "Cotización", "adjuntos": [
                  {"nombre": "cotizacion.csv", "tipo": "text/csv", "contenido_base64": adjunto}]}
    recibido = guardar("POST /ingesta/correo", lambda: c.post(
        f"{PREFIJO}/ingesta/correo", json=correo,
        headers={"X-Ingesta-Secreto": SECRETO_FALSO}))
    guardar("GET /ingesta/bandeja", lambda: c.get(f"{PREFIJO}/ingesta/bandeja"))
    if recibido and recibido.get("id"):
        guardar("POST /ingesta/bandeja/{correo_id}/asignar", lambda: c.post(
            f"{PREFIJO}/ingesta/bandeja/{recibido['id']}/asignar",
            json={"licitacion_id": destino, "oferente": "Montajes Quebrada Verde"}))


# --- documento -------------------------------------------------------------------------------

def _resolver(schema: dict, nodo: dict) -> dict:
    ref = nodo.get("$ref")
    if not ref:
        return nodo
    actual: Any = schema
    for parte in ref.lstrip("#/").split("/"):
        actual = actual[parte]
    return actual


def _cuerpo(schema: dict, op: dict) -> tuple[str | None, dict]:
    contenido = (op.get("requestBody") or {}).get("content") or {}
    for tipo in ("application/json", "multipart/form-data"):
        if tipo in contenido:
            return tipo, _resolver(schema, contenido[tipo].get("schema") or {})
    return None, {}


def _entrada(schema: dict, op: dict) -> list[str]:
    lineas = []
    for p in op.get("parameters", []):
        tipo = p.get("schema", {}).get("type", "")
        defecto = p.get("schema", {}).get("default")
        extra = f", por defecto `{defecto}`" if defecto is not None else ""
        lineas.append(f"`{p['name']}` ({p['in']}, {tipo}{extra})")
    tipo, cuerpo = _cuerpo(schema, op)
    if tipo:
        requeridos = set(cuerpo.get("required", []))
        campos = ", ".join(f"`{n}`" + ("" if n in requeridos else "?")
                           for n in cuerpo.get("properties", {}))
        nombre = "multipart" if tipo.startswith("multipart") else "JSON"
        lineas.append(f"cuerpo {nombre}: {campos or '(libre)'}")
    return lineas


def _salida(op: dict) -> tuple[str, Any]:
    respuestas = op.get("responses", {})
    codigo = next((c for c in sorted(respuestas) if c.startswith("2")), "200")
    contenido = respuestas.get(codigo, {}).get("content", {})
    ejemplo = contenido.get("application/json", {}).get("example")
    tipos = ", ".join(t for t in contenido if t != "application/json") or "JSON"
    return codigo, ejemplo if ejemplo is not None else tipos


def _resumen_salida(ejemplo: Any) -> str:
    if isinstance(ejemplo, dict):
        return "objeto con " + ", ".join(f"`{k}`" for k in list(ejemplo)[:12]) + (
            "…" if len(ejemplo) > 12 else "")
    if isinstance(ejemplo, list):
        return "lista" + (f" de objetos con {_resumen_salida(ejemplo[0])[11:]}"
                          if ejemplo and isinstance(ejemplo[0], dict) else "")
    return str(ejemplo)


def _curl(metodo: str, ruta: str, relativa: str, schema: dict, op: dict) -> str:
    clave = f"{metodo.upper()} {relativa}"
    ajuste = CURL_AJUSTES.get(clave, {})
    url = ruta
    for nombre, valor in {**VALORES_RUTA, **ajuste.get("ruta", {})}.items():
        url = url.replace("{" + nombre + "}", valor)
    verbo = "" if metodo == "get" else f" -X {metodo.upper()}"
    partes = [f"curl -s{verbo} \"$API{url}\""]
    if "salida" in ajuste:
        partes.append(f"-o {ajuste['salida']}")
    partes += [f'-H "{h}"' for h in ajuste.get("cabeceras", [])]
    tipo, cuerpo = _cuerpo(schema, op)
    if tipo and tipo.startswith("multipart"):
        archivos = ARCHIVOS.get(clave, {})
        for campo in cuerpo.get("properties", {}):
            if campo in archivos:
                partes.append(f"-F \"{campo}=@estudio/ejemplos/{archivos[campo]}\"")
            elif campo in CAMPOS_MULTIPART:
                partes.append(f"-F \"{campo}={CAMPOS_MULTIPART[campo]}\"")
    elif tipo or "cuerpo" in ajuste:
        muestra = ajuste.get("cuerpo") or {
            n: _valor_muestra(n, cuerpo["properties"][n]) for n in cuerpo.get("required", [])}
        if muestra:
            partes.append("-H 'Content-Type: application/json'")
            partes.append(f"-d '{json.dumps(muestra, ensure_ascii=False)}'")
    return " \\\n  ".join(partes)


def _valor_muestra(nombre: str, prop: dict) -> Any:
    if "enum" in prop:
        return prop["enum"][0]
    muestras = {"decision": "confirmar", "oferente": "Montajes Quebrada Verde",
                "licitacion_id": LICITACION, "texto": "Texto de ejemplo", "codigo": "<codigo_nb>",
                "de": "ventas@proveedor.cl"}
    if nombre in muestras:
        return muestras[nombre]
    return {"number": 1, "integer": 1, "boolean": False}.get(prop.get("type", ""), "...")


def _seccion_ruta(metodo: str, ruta: str, relativa: str, schema: dict, op: dict) -> list[str]:
    codigo, ejemplo = _salida(op)
    lineas = [f"### {op.get('summary', '')}", "", f"`{metodo.upper()} {ruta}`", ""]
    if op.get("description"):
        lineas += [op["description"], ""]
    entrada = _entrada(schema, op)
    lineas.append("- **Entrada:** " + ("; ".join(entrada) if entrada else "nada"))
    salida = _resumen_salida(ejemplo) if not isinstance(ejemplo, str) else ejemplo
    lineas.append(f"- **Salida ({codigo}):** {salida}")
    errores = [f"`{c}` {r.get('description', '')}" for c, r in sorted(op["responses"].items())
               if not c.startswith("2")]
    if errores:
        lineas.append("- **Errores:** " + " · ".join(errores))
    lineas += ["", "```bash", _curl(metodo, ruta, relativa, schema, op), "```", ""]
    if not isinstance(ejemplo, str):
        texto = json.dumps(ejemplo, ensure_ascii=False, indent=2)
        lineas += ["<details><summary>Respuesta de ejemplo (recortada)</summary>", "",
                   "```json", texto, "```", "", "</details>", ""]
    return lineas


def generar(schema: dict) -> tuple[str, int]:
    """Markdown agrupado por flujo y cuántas operaciones documenta."""
    por_area: dict[str, list[tuple[str, str, str, dict]]] = {}
    for ruta, ops in schema["paths"].items():
        if not (ruta.startswith(PREFIJO + "/") or ruta == "/api/salud"):
            continue
        relativa = ruta[len(PREFIJO):] if ruta.startswith(PREFIJO) else ruta
        for metodo, op in ops.items():
            area = (op.get("tags") or ["sin área"])[0]
            por_area.setdefault(area, []).append((metodo, ruta, relativa, op))
    lineas = _encabezado()
    total = 0
    vistas: set[str] = set()
    for titulo, areas in FLUJO:
        ops = [o for a in areas for o in por_area.get(a, [])]
        vistas.update(areas)
        if not ops:
            continue
        lineas += [f"## {titulo}", ""]
        for metodo, ruta, relativa, op in ops:
            lineas += _seccion_ruta(metodo, ruta, relativa, schema, op)
            total += 1
    resto = [o for a, ops in por_area.items() if a not in vistas for o in ops]
    if resto:
        lineas += ["## Otras rutas", ""]
        for metodo, ruta, relativa, op in resto:
            lineas += _seccion_ruta(metodo, ruta, relativa, schema, op)
            total += 1
    return "\n".join(lineas).rstrip() + "\n", total


def _encabezado() -> list[str]:
    return [
        "# Contratos de la API del estudio",
        "",
        "<!-- Generado por scripts/contratos.py desde el OpenAPI. No editar a mano: edita "
        "estudio/src/nextbrick_estudio/contratos_rutas.py y regenera. -->",
        "",
        "Cómo usar `/api/estudio` sin leer el código, en el orden del flujo: crear la "
        "licitación, recibir cotizaciones, revisar hallazgos, consultar al oferente, "
        "adjudicar, informe y cierre.",
        "",
        f"- **Swagger interactivo:** [`/api/estudio/docs`]({URL_BASE}/api/estudio/docs) · "
        f"OpenAPI: [`/api/estudio/openapi.json`]({URL_BASE}/api/estudio/openapi.json) · "
        f"toda la app (estudio, cad, salud): [`/api/docs`]({URL_BASE}/api/docs)",
        f"- **Base:** `export API={URL_BASE}` (o `http://127.0.0.1:8000` en local).",
        "- **Errores:** siempre JSON `{\"detail\": \"mensaje en español\"}` (en 422 de "
        "validación, `detail` es la lista de campos de FastAPI). 429 trae `Retry-After: 60`.",
        "- **Autor:** las acciones que escriben aceptan `autor` (en el cuerpo o en la cabecera "
        "`X-Autor`) y dejan un evento en la auditoría.",
        "- **Ejemplos:** respuestas reales de la demo en memoria, recortadas (listas a 2 "
        "elementos, textos largos cortados). Regenerar: "
        "`uv run python scripts/contratos.py --ejemplos`.",
        "- **Ruta nueva:** dale resumen y área en `contratos_rutas.py` (o `summary=` y `tags=` "
        "en el decorador); `tests/test_contratos_api.py` lo exige.",
        "",
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ejemplos", action="store_true",
                        help="recaptura los ejemplos de respuesta contra la demo en memoria")
    args = parser.parse_args()
    if args.ejemplos:
        from nextbrick_estudio.contratos import ARCHIVO_EJEMPLOS
        datos = capturar()
        ARCHIVO_EJEMPLOS.write_text(json.dumps(datos, ensure_ascii=False, indent=1,
                                               sort_keys=True) + "\n", encoding="utf-8")
        print(f"{len(datos)} ejemplos en {ARCHIVO_EJEMPLOS.relative_to(RAIZ)}")
    for nombre in VARIABLES_FUERA:
        os.environ.pop(nombre, None)
    from api.index import crear_app
    texto, total = generar(crear_app().openapi())
    DOC.write_text(texto, encoding="utf-8")
    print(f"{total} rutas documentadas en {DOC.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
