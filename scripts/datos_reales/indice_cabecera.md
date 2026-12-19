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
3. `extraer_licitaciones.py` copia sus filas; `armar_licitacion_1.py` genera itemizado, catálogo, ofertas
   y `fuente.json` (con código, sin tocar cifras); `probar_contra_backend_1.py` las sube a un backend local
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

## Prueba contra el backend local (2026-12-19)

Backend en memoria en un puerto local, sin `DATABASE_URL` ni clave de modelo, sin presupuesto ni histórico
cargados. Por tiempo (límite de 3 cotizaciones por minuto) se subieron las **primeras 5 ofertas de cada
licitación**: 191 cotizaciones en 42 licitaciones (una no se pudo crear). 189 se leyeron con todas sus
líneas y 2 fueron rechazadas. Hallazgos vigentes al final: 361 `codigo_dudoso`, 358 `omision` y 12
`iva_o_moneda`. Cada carpeta trae su `resultado.json`.

### Bugs encontrados (para el equipo; no se tocó el backend)

1. **«bruto» marca toda la cotización como IVA incluido** (`moneda_iva.py:40`, patrón `\bbrutos?\b`).
   Una partida como «Palos de pino bruto 2x2» o «Palo 2x2 en bruto» basta para dividir la cotización
   completa por 1,19. Pasa en `218-26-LE25` (las 5 ofertas) y en `3827-77-L124` (2 de 3). Debería
   activarse solo con frases de precio («valores brutos», «precio bruto»), no con la descripción de un
   material.
2. **Una oferta 10 veces más cara no levanta nada** (`1409-12-LE25`, `cot-1-construcciones-benmarti-spa.xlsx`):
   total de $416 millones contra ~$40 millones de las otras 4, con la línea 21 a 186x la mediana. Sin
   histórico ni presupuesto no sale ningún hallazgo: falta comparar cada P.U. contra la mediana de los
   demás oferentes (o un aviso de «posible error de digitación» cuando una partida se sale por órdenes de
   magnitud).
3. **El CSV con `;` se lee mal si las descripciones traen comas** (`lectura.py:46`: `csv.Sniffer` sobre
   los primeros 2.048 caracteres). Dos ofertas en CSV de `892-2-LE25` salen con 422 («No se pudo leer…»)
   y el catálogo de `1237849-9-LR25` con 422 («No se encontró la tabla del catálogo»), aunque el
   encabezado `Código;Descripción;…` está bien. Debería preferir el separador que deja la fila de
   encabezado con columnas reconocibles.
4. **Una partida que empieza con «VALOR NETO» se descarta** (`2490-109-LR24`): el itemizado de Providencia
   («VALOR NETO REPARACIÓN VEREDAS LÍNEA 1: …») queda sin partidas y crear la licitación da 422 «no trae
   partidas reconocibles». La fila se toma por un subtotal neto. Solo debería descartarse si la fila no
   trae cantidad ni unidad, o si es la última de la tabla.
5. **El catálogo rechaza nombres de más de 120 caracteres** y esa partida queda dudosa en el itemizado y
   en todas las ofertas (11 licitaciones; por ejemplo, 47 de 47 en `2920-32-LE25` y 21 de 21 en
   `892-2-LE25`). Las descripciones reales de partidas son largas; el itemizado sí las acepta. Debería
   aceptarlas o recortarlas guardando el texto completo como sinónimo.
6. **Ofertas parciales: una omisión por cada línea faltante** (por ejemplo, 37 omisiones para un oferente
   que cotizó 1 de 38 líneas en `1398-168-LE24`). Es correcto, pero tapa el resto: convendría agruparlas
   en un solo hallazgo «oferta parcial: cotiza N de M».
7. Bien detectado, para la demo: en `4412-16-LR25` un oferente escribió «PRECIO UNITARIO IVA INCLUIDO» en
   un portal que pide neto, y el backend lo marcó y lo pasó a neto. La sospecha de IVA por estar ~19 %
   sobre los demás salió en 4 ofertas (17-23 %) que no declaran IVA.
