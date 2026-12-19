# Licitaciones reales para probar NextBrick

{{N_LIC}} licitaciones públicas **reales y adjudicadas** de Mercado Público (2024-2025), con {{N_OF}}
ofertas detalladas línea por línea de los oferentes que se presentaron. Sirven para probar la app con
datos que no inventamos nosotros: precios, omisiones, errores de digitación y descripciones tal como
las escribieron empresas de verdad.

**Fuente única:** los archivos masivos de datos abiertos de ChileCompra (`lic_AAAA-M.csv`, uno por mes,
https://transparenciachc.blob.core.windows.net/lic-da/AAAA-M.zip, descargados el 2026-12-19). Cada fila
es una línea de una licitación con la oferta de un proveedor: P.U., cantidad, total, la descripción que
escribió el proveedor y si fue adjudicada. Cada carpeta trae sus filas originales en
`fuente-datos-abiertos.csv` y un `fuente.json` con la ficha, la URL y los montos.

## Qué hay

| Licitación | Nombre | Organismo | Región | Líneas | Ofertas | Adjudicada | Por qué sirve |
|---|---|---|---|---|---|---|---|
{{TABLA}}

Cada carpeta trae `itemizado.csv` y `catalogo.csv` (mismo formato que `estudio/ejemplos/kit/`), las
ofertas `cot-*` (xlsx y csv alternados), `fuente.json`, `fuente-datos-abiertos.csv`, `resultado.json`
(lo que devolvió el backend local al subirlas) y un `LEEME.md`.

## Cómo se armó

1. `scripts/datos_reales/buscar_candidatas.py`: recorre 13 meses de datos abiertos (oct-2024 a oct-2025)
   y deja las licitaciones adjudicadas de obras (código ONU 72…, o materiales de construcción con nombre
   de obra) con al menos 4 líneas y al menos 4 líneas con 3 o más oferentes (2 o más, con
   `--min-oferentes 2`, para las municipales).
2. Se eligieron a mano: primero 11 de distintos organismos buscando variedad (edificación menor,
   eléctricas, sanitarias/gas, pavimentos) y después las de municipalidades de las regiones
   Metropolitana y de Valparaíso y del SERVIU (las demás regiones y organismos los cubren otras ramas
   `nico/datos-reales-*`). De 4 a 48 líneas y de 3 a 24 oferentes.
3. `extraer_licitaciones.py` copia sus filas; `armar_licitacion.py` genera itemizado, catálogo, ofertas
   y `fuente.json` (con código, sin tocar cifras); `probar_contra_backend.py` las sube a un backend local
   en memoria; `escribir_leemes.py` arma estos LEEME con `notas.json` (las observaciones a mano).

## Limitaciones (léelas antes de citar estos datos)

- **No son cotizaciones de subcontratista a constructora**: son ofertas de contratistas o proveedores a un
  mandante público. Los precios traen gastos generales y utilidad, y el formato lo impone el portal.
- **Las ofertas están reconstruidas**: los archivos que subieron los oferentes (Excel o PDF del
  «formulario de oferta económica») no son públicos sin cuenta: el cuadro de ofertas pide iniciar sesión y
  los adjuntos de la ficha piden pasar un reCAPTCHA, que no intentamos saltar. Las cifras y descripciones
  son las del portal; el archivo `cot-*` es nuestro (xlsx o csv según el número del oferente).
- **No hay presupuesto oficial por partida**: los datos abiertos solo traen el monto estimado total. Por
  eso no hay `presupuesto.csv` y no se probó la comparación contra presupuesto.
- **Neto declarado, no verificado**: el portal pide precios sin impuestos, pero hay oferentes que igual
  cargan con IVA. No hay forma de saberlo con certeza desde los datos.
- **Cantidades del mandante**: en contratos de suministro a precio unitario (Lo Prado, Puchuncaví) el
  mandante publica cantidad 1 por línea; el total no es el valor del contrato.
- **Personas naturales y empresas individuales**: si el RUT del oferente es menor a 50 millones se trató
  como persona natural («Oferente persona natural N»); las EIRL y las empresas cuya razón social es el
  nombre de una persona, como «Empresa individual N». En ambos casos el RUT queda `XX.XXX.XXX-X`, el
  nombre del archivo no los identifica y su texto libre en el portal (descripción y nombre de la oferta)
  se borró, porque suele repetir el nombre. Las demás empresas quedan con su nombre y RUT, públicos en la
  ficha. La columna `NombreProveedor` de los datos abiertos (a veces es el nombre de quien envió la
  oferta) se reemplazó por la razón social.
- La especialidad asignada a cada licitación (terminaciones, eléctricas…) es nuestra, para cargarla en la app.
