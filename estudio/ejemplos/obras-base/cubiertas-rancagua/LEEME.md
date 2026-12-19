# Obra base REAL · Mantención de cubiertas de colegios · Rancagua (557639-44-LE25)

Obra base de la demo (id fijo `base-cubiertas-rancagua`, `origen: ejemplo`). «Limpiar demo» la
deja con sus 5 cotizaciones, sin decisiones ni adjudicación, y nunca la borra.

## Qué es real (con fuente)

- Licitación **557639-44-LE25**, «Mantención de cubiertas para est. educacionales», Corporación
  Municipal de Servicios Públicos Traspasados de Rancagua, Región de O'Higgins. Publicada el
  30-05-2025 y adjudicada el 04-07-2025. Monto estimado $68.433.472 (publicado).
- Ficha: <https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=557639-44-LE25>
- Datos abiertos de ChileCompra, archivo `lic_2025-5.csv` de
  <https://transparenciachc.blob.core.windows.net/lic-da/2025-5.zip>, **accedido el 19-12-2026**.
- Las 6 líneas (una por grupo de colegios) y, por oferente, la cantidad y el precio unitario de
  cada línea. Ningún número cambiado. Los nombres en las descripciones son los de los colegios.
- 5 oferentes: Comercial e Inversiones Jaña SpA (6/6), MT Servicios SpA (6/6, adjudicada en 2;
  la línea 1 a **$1** con «No postulo en esta línea»: el portal obliga a poner un precio), N&N
  Servicios Industrial SpA (6/6, adjudicada en 3), «Oferente persona natural 1» (6/6, adjudicada
  en 1) y «Empresa individual 1» (solo 1 de 6 líneas).

## Qué es nuestro

- El nombre corto de la obra y el formato de los archivos de oferta (xlsx/csv alternados). Los
  archivos están en [`../../reales/557639-44-LE25/`](../../reales/557639-44-LE25/) (con su LEEME).
- Anonimizado: la persona natural y la empresa individual van como «Oferente persona natural 1» y
  «Empresa individual 1», sin RUT ni texto libre. No hay correos ni teléfonos.

## Lo que dicen los Brickies (backend en memoria, después de restaurar el respaldo)

| Brickie | Hallazgos | Qué |
|---|---|---|
| Compi | 6 | Omisiones: «Empresa individual 1» no oferta 5 de las 6 líneas, y la línea de $1 de MT Servicios se lee como omisión (no como precio). |
| Uni | 2 | Jaña y MT Servicios: dudas de IVA o moneda en la oferta, para que las revise una persona. |
| Billi, Archi | 0 | Con 6 líneas globales no hay precios a 3 veces la mediana; no hay historial de proveedores. |
| Dell | recomienda | Primero N&N Servicios Industrial, la más barata y la que más líneas se adjudicó. |

Se regenera con `uv run python scripts/generar_obras_base.py`.
