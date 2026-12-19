# Licitaciones reales para probar NextBrick · tanda 2 (MOP, salud, FF.AA., educación y otros)

{{N_LIC}} licitaciones públicas **reales y adjudicadas** de Mercado Público (oct-2024 a oct-2025), con
{{N_OF}} ofertas detalladas línea por línea, de organismos que **no** son municipalidades ni SERVIU (esas
están en `LEEME.md`, tanda 1): MOP (Dirección General de Aguas, Arquitectura, Vialidad), DGAC, Ejército,
Armada, FACh, Carabineros, Gendarmería, servicios de salud y hospitales, SLEP, universidades, CONAF,
Poder Judicial, Ministerio Público y otros. Más `solo-montos-2.csv`: 46 obras de suma alzada (una sola
línea) con el total de cada oferente (489 ofertas), sin carpeta.

**Fuente única:** los archivos masivos de datos abiertos de ChileCompra (`lic_AAAA-M.csv`, uno por mes,
https://transparenciachc.blob.core.windows.net/lic-da/AAAA-M.zip, portal https://datos-abiertos.chilecompra.cl/,
accedidos el 2026-12-19). Cada fila es una línea de una licitación con la oferta de un proveedor: P.U.,
cantidad, total, la descripción que escribió el proveedor y si se adjudicó.

## Qué hay

| Licitación | Nombre | Organismo | Región | Especialidad (nuestra) | Líneas | Ofertas | Hallazgos | Por qué sirve |
|---|---|---|---|---|---|---|---|---|
{{TABLA}}

Cada carpeta trae `itemizado.csv` y `catalogo.csv` (formato de `estudio/ejemplos/kit/`), las ofertas `cot-*`
(xlsx y csv alternados), `fuente.json`, `fuente-datos-abiertos.csv`, `resultado.json` (lo que devolvió el
backend local) y un `LEEME.md`. Los códigos de catálogo van de `NB-RL-L101-*` en adelante para no chocar
con la tanda 1.

## Cómo se armó

1. `scripts/datos_reales/buscar_candidatas_otros.py`: recorre 13 meses de datos abiertos y deja las
   licitaciones adjudicadas de obras (ONU 72…, o materiales de construcción con nombre de obra) de
   organismos que no son municipales ni SERVIU, con al menos 3 líneas con 2 o más oferentes (434 candidatas).
2. Se eligieron a mano 43 buscando variedad: edificación menor (baños, viviendas fiscales, cantones),
   eléctricas, climatización, sanitarias/agua potable, obras civiles (estaciones hidrométricas MOP-DGA),
   materiales para obra; y casos extremos (258 líneas, 132 líneas, 16 oferentes).
3. `extraer_licitaciones.py` copia sus filas; `armar_licitacion_seguro.py` genera itemizado, catálogo,
   ofertas y `fuente.json` sin tocar cifras; `probar_contra_backend.py` las sube a un backend local en
   memoria; `escribir_leemes_2.py` arma los LEEME. `solo_montos.py` + `escribir_solo_montos.py` arman el CSV
   de suma alzada.

## Limitaciones (léelas antes de citar estos datos)

- **No son cotizaciones de subcontratista a constructora**: son ofertas de contratistas o proveedores a un
  mandante público, con gastos generales y utilidad incluidos y el formato que impone el portal.
- **Las ofertas están reconstruidas**: los archivos que subieron los oferentes están en el «cuadro de
  ofertas» de la ficha, que pide iniciar sesión (Clave Única / cuenta de Mercado Público). Los adjuntos de
  la ficha (bases) sí se bajan sin cuenta, pero no traen las ofertas. Las cifras y descripciones son las del
  portal; el archivo `cot-*` es nuestro.
- **No hay presupuesto oficial por partida**: solo el monto estimado total. No se probó la comparación
  contra presupuesto.
- **Neto declarado, no verificado**: el portal pide precios sin impuestos; no hay forma de comprobarlo.
- **Montos en notación de R**: algunos montos del archivo masivo vienen como `2e+05` o `1,4e+07`; son exactos
  (R los escribe así cuando es más corto) y se leen sin pérdida.
- **Datos personales**: RUT menor a 50 millones = persona natural («Oferente persona natural N»). Las
  E.I.R.L. y las sociedades cuya razón social es el nombre de una persona (nombre + apellido o dos apellidos)
  van como «Empresa individual N». A ambas se les pone RUT `XX.XXX.XXX-X` y se borra su texto libre. Se
  borraron correos y teléfonos de todos los campos.
- La especialidad asignada a cada licitación es nuestra, para cargarla en la app.
