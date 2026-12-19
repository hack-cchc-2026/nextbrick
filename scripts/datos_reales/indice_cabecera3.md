# Licitaciones reales municipales del norte y centro-sur (rama `nico/datos-reales-3`)

{{N_LIC}} licitaciones públicas **reales y adjudicadas** de municipalidades y corporaciones municipales
de Arica y Parinacota, Tarapacá, Antofagasta, Atacama, Coquimbo, O'Higgins y Maule (2024-2025), con
{{N_OF}} ofertas detalladas línea por línea. Complementan las de `LEEME.md` (rama `nico/datos-reales`):
mismo formato, mismos scripts, otras regiones.

**Fuente:** los archivos masivos de datos abiertos de ChileCompra (`lic_AAAA-M.csv`, uno por mes,
https://transparenciachc.blob.core.windows.net/lic-da/AAAA-M.zip, descargados el 2026-12-19). Cada fila
es una línea de una licitación con la oferta de un proveedor: P.U., cantidad, total, la descripción que
escribió el proveedor y si fue adjudicada. Cada carpeta trae sus filas en `fuente-datos-abiertos.csv`
y un `fuente.json` con la ficha, la URL y los montos.

## Qué hay

| Licitación | Nombre | Organismo | Región | Líneas | Ofertas | Adjudicada | Por qué sirve |
|---|---|---|---|---|---|---|---|
{{TABLA}}

Hay dos tipos de licitación y conviene no mezclarlos al leer los resultados:

- **Itemizado de verdad** (las líneas del portal son partidas o materiales): 1260687-19-LE24,
  3740-22-LE24, 1213005-1-LE25, 4738-33-LE24, 1638-32-LE25, 2385-111-LE24, 2446-835-LE24,
  2446-900-L124, 434-52-LE25, 2997-34-LE25, 2381-89-LE24, 3992-28-L125.
- **Una línea por recinto o lote** (cada línea es una obra completa a suma alzada, el detalle por partida
  queda en un anexo que el portal no publica): 2710-18-LE25, 2710-61-LE25, 2711-42-LP25,
  1213444-22-LP25, 557639-44-LE25, 2595-72-LE25. Sirven para ver dispersión de totales entre oferentes,
  no para omisiones por partida.

## Cómo se armó

1. Candidatas: licitaciones adjudicadas de obras o materiales de construcción de municipalidades de
   estas siete regiones, con al menos 4 líneas y 2 o más oferentes, desde los masivos de oct-2024 a
   oct-2025 (lista compartida `candidatos-mp.csv` del explorador y filtro propio).
2. `extraer_licitaciones.py` copia sus filas; `armar_licitacion.py` genera itemizado, catálogo, ofertas
   y `fuente.json` (con código, sin tocar cifras), con la lista de RUT de empresas con nombre de persona
   fuera del repo; `probar_contra_backend.py` las sube a un backend local en memoria;
   `escribir_leemes3.py` arma estos LEEME con `notas3.json` (las observaciones a mano).

## Qué se intentó y no se pudo

- **Ofertas originales:** los Excel/PDF que subió cada oferente no están en la ficha pública. La página
  de apertura (`PreviewElectronicOpening.aspx`) solo lista oferentes y si se aceptó la oferta, y el
  cuadro comparativo (`WizardAdjudication.aspx`) redirige al login.
- **Presupuesto oficial por partida:** los anexos de la ficha (bases, formularios, actas de evaluación)
  son documentos del mandante y se ven en un navegador normal tras un reCAPTCHA invisible, pero no se
  pueden descargar con scripts sin saltarse esa verificación, cosa que no hicimos. Por eso no hay
  `presupuesto.csv`. El acta de adjudicación (`PreviewAwardAct.aspx`) sí es pública y trae los mismos
  montos por línea que los datos abiertos.

## Limitaciones (léelas antes de citar estos datos)

- **No son cotizaciones de subcontratista a constructora**: son ofertas de contratistas o proveedores a
  una municipalidad. Los precios traen gastos generales y utilidad, y el formato lo impone el portal.
- **Las ofertas están reconstruidas**: las cifras y descripciones son las del portal; el archivo `cot-*`
  es nuestro (xlsx o csv según el número del oferente).
- **Neto declarado, no verificado**: el portal pide precios sin impuestos, pero hay oferentes que igual
  cargan con IVA.
- **Personas naturales y empresas individuales**: RUT bajo 50 millones → «Oferente persona natural N»;
  EIRL y empresas cuya razón social es el nombre de una persona → «Empresa individual N». En ambos casos
  el RUT queda `XX.XXX.XXX-X`, el nombre del archivo no los identifica y su texto libre en el portal se
  borró. La columna `NombreProveedor` se reemplazó por la razón social.
- La especialidad asignada a cada licitación es nuestra, para cargarla en la app.
