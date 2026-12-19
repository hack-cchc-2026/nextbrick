"""LEEME por licitación, escrito desde los mismos casos que generan los archivos: lo que el
documento promete es lo que el test del kit comprueba."""

from __future__ import annotations

from kit_pruebas.modelo import Licitacion, Oferta
from kit_pruebas.partidas import Partida

NOMBRE_HALLAZGO = {
    "iva_o_moneda": "IVA o moneda", "codigo_dudoso": "partida dudosa (código)",
    "cantidad_baja": "cantidad baja", "cantidad_alta": "cantidad alta", "omision": "omisión",
    "global_sin_desglose": "global sin desglose", "precio_fuera_de_rango": "precio fuera de rango",
    "exclusion": "exclusión", "validez_corta": "validez corta", "anticipo_alto": "anticipo alto",
}
FORMATO = {"xlsx-estandar": "Excel", "xlsx-invertida": "Excel (columnas en otro orden)",
           "xlsx-uf": "Excel en UF", "xlsx-codigo": "Excel con código NB",
           "xlsx-recargos": "Excel con subtotales y recargos",
           "xlsx-multihoja": "Excel de dos hojas", "csv-puntoycoma": "CSV (;)",
           "csv-coma": "CSV (,)", "pdf": "PDF"}


def _nombre(codigo: str | None, partidas: tuple[Partida, ...]) -> str:
    p = next((p for p in partidas if p.codigo == codigo), None)
    return f" en {p.item} ({p.codigo})" if p else ""


def _detalle(tipo: str, of: Oferta) -> str:
    """Por qué sale el hallazgo, cuando el tipo solo no lo dice."""
    if tipo == "iva_o_moneda":
        if of.iva == "no_declarado":
            return " (sospecha: no declara IVA y queda ~19 % sobre los demás)"
        partes = (["en UF, se pasa a pesos"] if of.moneda == "UF" else []) + (
            ["IVA incluido, se descuenta"] if of.iva == "incluido" else [])
        return f" ({'; '.join(partes)})"
    if tipo == "codigo_dudoso":
        textos = [t for t, *_ in of.extra] + list(of.textos.values())
        return f" («{textos[0]}»)" if textos else ""
    return ""


def que_sale(of: Oferta, partidas: tuple[Partida, ...]) -> str:
    """Los hallazgos esperados en palabras, más los avisos de lectura."""
    partes = [f"{NOMBRE_HALLAZGO[t]}{_nombre(c, partidas)}{_detalle(t, of)}"
              for t, c in of.espera]
    if of.avisos:
        partes.append("avisos de lectura por la suma")
    return "; ".join(partes) or "nada (oferta limpia de referencia)"


def fila_tabla(lic: Licitacion, of: Oferta) -> str:
    canal = "correo" if of.por_correo else FORMATO[of.formato]
    return f"| {lic.clave} | `{of.archivo}` | {canal} | {que_sale(of, lic.partidas)} |"


def leeme_licitacion(lic: Licitacion) -> str:
    partidas = "\n".join(f"| {p.item} | `{p.codigo}` | {p.nombre} | {p.unidad} | "
                         f"{p.cantidad:g} | {p.pu_uf:g} |" for p in lic.partidas)
    ofertas = "\n".join(
        f"| `{of.archivo}` | {of.oferente} ({of.rut}) | "
        f"{'correo (`correo-' + of.clave.lower() + '.json`)' if of.por_correo else FORMATO[of.formato]}"
        f" | {of.que_tiene} | {que_sale(of, lic.partidas)} |" for of in lic.ofertas)
    alertas = ", ".join(f"`{c}`" for c in lic.alertas_presupuesto)
    extra_ppto = (f"\n\nAdemás, en `GET …/presupuesto` todas las ofertas quedan más de 10 % sobre "
                  f"el presupuesto en {alertas}: sale en `alertas_presupuesto` (el presupuesto "
                  "está bajo, no un oferente caro).") if alertas else ""
    return f"""# {lic.clave} · {lic.nombre}

Licitación {lic.nivel} del kit de pruebas. Obra {lic.obra}, región {lic.region}, especialidad
{lic.especialidad}. Datos FICTICIOS derivados de la Documentación Tipo Hack 2026 CChC: todos
los nombres, RUT y cifras son inventados.

## Archivos

- `itemizado.csv`: para crear la licitación (código, descripción, unidad, cantidad).
- `presupuesto.csv`: P.U. de la organización en UF (`PUT …/presupuesto`, multipart).
- `invitados.json`: oferentes a invitar (`POST …/invitados`).
- `cot-*`: cotizaciones para subir desde la web o con curl.
- `correo-*.json`: el mismo tipo de cotización llegando por correo (Postmark inbound).

## Partidas (del presupuesto de la organización)

| Ítem | Código | Descripción | Unidad | Cantidad | P.U. (UF) |
|---|---|---|---|---|---|
{partidas}

## Cotizaciones y qué debería salir

| Archivo | Oferente | Formato | Qué tiene | Hallazgo esperado |
|---|---|---|---|---|
{ofertas}

«Precio fuera de rango» solo aparece si antes cargaste `../historico-precios.csv` (sin
histórico de la región no hay contra qué comparar). Las demás no dependen del modelo.{extra_ppto}
"""
