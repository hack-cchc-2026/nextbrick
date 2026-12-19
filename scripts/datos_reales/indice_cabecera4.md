# Licitaciones reales del sur (rama datos-reales-4)

{{N_LIC}} licitaciones **reales y adjudicadas** de municipalidades del sur (Ñuble a Magallanes) en Mercado Público (2024-2025), con {{N_OF}}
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

1. `scripts/datos_reales/buscar_candidatas_sur4.py`: recorre 13 meses de datos abiertos (oct-2024 a oct-2025)
   y deja las licitaciones adjudicadas de municipalidades y corporaciones municipales de Ñuble, Biobío,
   La Araucanía, Los Ríos, Los Lagos, Aysén y Magallanes con nombre u ONU de obra.
2. Se eligieron a mano 21 con al menos 3 líneas y 2 oferentes: obras menores y edificación (CESFAM, postas,
   escuelas), climatización y calefacción, eléctricas, agua potable rural y materiales de construcción.
3. `extraer_licitaciones.py` copia sus filas; `armar_licitacion4.py` genera itemizado, catálogo, ofertas
   y `fuente.json` (con código, sin tocar cifras); `probar_contra_backend4.py` las sube a un backend local
   en memoria; `notas_auto4.py` calcula las observaciones por oferta y `escribir_leemes4.py` arma estos LEEME
   con `notas4.json`.
4. Las licitaciones de una sola línea (el portal solo trae el total por oferente) van en
   `solo-montos-4.csv`: una fila por oferente, sin carpeta.

## Limitaciones (léelas antes de citar estos datos)

- **No son cotizaciones de subcontratista a constructora**: son ofertas de contratistas o proveedores a un
  mandante público. Los precios traen gastos generales y utilidad, y el formato lo impone el portal.
- **Las ofertas están reconstruidas**: los archivos que subieron los oferentes (Excel o PDF del
  «formulario de oferta económica») y el presupuesto oficial no son públicos sin cuenta: el cuadro de ofertas
  pide iniciar sesión y los adjuntos de la ficha piden pasar un reCAPTCHA, que no intentamos saltar. Las cifras
  y descripciones son las del portal; el archivo `cot-*` es nuestro (xlsx o csv según el número del oferente).
- **P.U. de $1**: varios oferentes ponen $1 por línea en el portal porque su precio real va en el formulario
  adjunto. Se dejó tal cual: es justo el tipo de cosa que NextBrick debería marcar.
- **No hay presupuesto oficial por partida**: los datos abiertos solo traen el monto estimado total. Por
  eso no hay `presupuesto.csv` y no se probó la comparación contra presupuesto.
- **Neto declarado, no verificado**: el portal pide precios sin impuestos, pero hay oferentes que igual
  cargan con IVA.
- **Cantidades del mandante**: en contratos de suministro a precio unitario (Dalcahue, Lago Ranco) el
  mandante publica cantidad 1 por línea; el total no es el valor del contrato.
- **Datos personales**: personas naturales (RUT bajo 50 millones) → «Oferente persona natural N»; E.I.R.L. y
  empresas cuya razón social es el nombre o los apellidos de una persona → «Empresa individual N». En ambos
  casos RUT `XX.XXX.XXX-X`, archivo con nombre neutro (`cot-3-eirl-1.xlsx`, `cot-2-persona-1.csv`) y sin su
  texto libre. Siempre se usa la razón social (el campo `NombreProveedor` a veces trae a una persona de
  contacto). En el texto libre de las demás se reemplazan correos y teléfonos.
- La especialidad asignada a cada licitación (obra-civil, climatizacion…) es nuestra, para cargarla en la app.
