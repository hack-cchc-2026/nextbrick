# Obra base REAL · Mejoramientos Aeropuerto El Tepual · Puerto Montt (1409-12-LE25)

Obra base de la demo (id fijo `base-aeropuerto-el-tepual`, `origen: ejemplo`). «Limpiar demo» la
deja con sus 5 cotizaciones, sin decisiones ni adjudicación, y nunca la borra.

## Qué es real (con fuente)

- Licitación **1409-12-LE25**, «Servicio mejoramientos varios Aeropuerto El Tepual», Dirección
  General de Aeronáutica Civil (Unidad de Compra Puerto Montt), Región de Los Lagos. Publicada el
  26-09-2025 y adjudicada el 29-10-2025. Monto estimado $50.180.000 (no visible en la ficha).
- Ficha: <https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=1409-12-LE25>
- Datos abiertos de ChileCompra, archivo `lic_2025-9.csv` de
  <https://transparenciachc.blob.core.windows.net/lic-da/2025-9.zip>, **accedido el 19-12-2026**.
- Las 30 líneas (descripción, unidad, cantidad) y, por oferente, la cantidad y el precio
  unitario de cada línea. Ningún número cambiado.
- 5 oferentes, todos con las 30 líneas: Construcciones Benmarti SpA ($416.015.000), Constructora
  C.Vigal SpA ($41.244.724), Constructora e Inmobiliaria EGC SpA ($40.890.000), Soluciones Origen
  Austral SpA ($40.200.750) y «Empresa individual 1» ($40.032.500, la adjudicada en las 30).

## Qué es nuestro

- El nombre corto de la obra y el formato de los archivos de oferta (xlsx/csv alternados): las
  ofertas originales piden iniciar sesión. Los archivos están en
  [`../../reales/1409-12-LE25/`](../../reales/1409-12-LE25/) (con su LEEME).
- Anonimizado: la empresa individual va como «Empresa individual 1», sin RUT ni texto libre. No
  hay correos ni teléfonos.

## Lo que dicen los Brickies (backend en memoria, después de restaurar el respaldo)

| Brickie | Hallazgos | Qué |
|---|---|---|
| Billi | 12 | Precios a 3 veces o más (o un tercio o menos) de la mediana de los demás. Benmarti, 5 líneas (su total es 10 veces el del resto: error grueso de la oferta); C.Vigal, EGC y Origen Austral compensan entre partidas (líneas 13, 22 y 24 muy bajas o muy altas). |
| Uni, Compi, Archi | 0 | Todos ofertan las 30 líneas y no hay historial de proveedores. |
| Dell | recomienda | Primero «Empresa individual 1», la misma que adjudicó la DGAC. |

Se regenera con `uv run python scripts/generar_obras_base.py`.
