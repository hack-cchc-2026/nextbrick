# Licitaciones reales municipales del norte y centro-sur (rama `nico/datos-reales-3`)

18 licitaciones públicas **reales y adjudicadas** de municipalidades y corporaciones municipales
de Arica y Parinacota, Tarapacá, Antofagasta, Atacama, Coquimbo, O'Higgins y Maule (2024-2025), con
66 ofertas detalladas línea por línea. Complementan las de `LEEME.md` (rama `nico/datos-reales`):
mismo formato, mismos scripts, otras regiones.

**Fuente:** los archivos masivos de datos abiertos de ChileCompra (`lic_AAAA-M.csv`, uno por mes,
https://transparenciachc.blob.core.windows.net/lic-da/AAAA-M.zip, descargados el 2026-12-19). Cada fila
es una línea de una licitación con la oferta de un proveedor: P.U., cantidad, total, la descripción que
escribió el proveedor y si fue adjudicada. Cada carpeta trae sus filas en `fuente-datos-abiertos.csv`
y un `fuente.json` con la ficha, la URL y los montos.

## Qué hay

| Licitación | Nombre | Organismo | Región | Líneas | Ofertas | Adjudicada | Por qué sirve |
|---|---|---|---|---|---|---|---|
| [1260687-19-LE24](1260687-19-LE24/LEEME.md) | SERVICIO DE REPARACIONES CESFAM POZO ALMONTE PMI | CORP MUNICIPAL DE DESARROLLO SOCIAL DE POZO A | 01 | 12 | 3 (1 completas) | 2024-12-05 | Reparaciones de CESFAM con partidas reales (m2, ml) y dos ofertas que omiten una |
| [3740-22-LE24](3740-22-LE24/LEEME.md) | CONSTRUCCION 3 BOX CLINICOS MULTIPROPOSITO Y EQUIP. PSR JEREMIAS CORTE | I MUNICIPALIDAD DE HUASCO | 03 | 33 | 2 (2 completas) | 2024-12-13 | 33 partidas de obra y equipamiento (box clínicos), 2 ofertas completas |
| [1213005-1-LE25](1213005-1-LE25/LEEME.md) | Servicios de Mantención reparación obra vendida | CORP MUNICIPAL DE DESARROLLO SOCIAL DE POZO A | 01 | 9 | 2 (2 completas) | 2025-02-06 | Reparaciones de escuela (obra vendida) con dos ofertas muy parejas |
| [2381-89-LE24](2381-89-LE24/LEEME.md) | OBRAS DE MEJORAMIENTO PARA LA SEGURIDAD INTEGRAL DE LOS FUNCIONARIOS D | I MUNICIPALIDAD DE COPIAPO | 03 | 6 | 2 (2 completas) | 2024-12-13 | Eléctricas y seguridad (CCTV, alarmas) en CESFAM, 2 ofertas a ±15 % |
| [4738-33-LE24](4738-33-LE24/LEEME.md) | ADQUISICIÓN Y REPOSICIÓN DE VENTANAS PARA LAS DEPENDENCIAS DEL CESFAM | I MUNICIPALIDAD DE CODEGUA | 06 | 13 | 2 (2 completas) | 2024-12-13 | Ventanas de aluminio por recinto (13 líneas), 2 ofertas cruzadas |
| [3992-28-L125](3992-28-L125/LEEME.md) | Cambio de Cerámica Reparación Eléctrica protección | I MUNICIPALIDAD DE COLTAUCO | 06 | 4 | 2 (2 completas) | 2025-08-13 | Cerámica y eléctricas en escuela, 4 partidas con P.U. que se cruzan 2-3x |
| [1638-32-LE25](1638-32-LE25/LEEME.md) | ADQUISICION DE MATERIALES PARA PROGRAMA  MEJORAMIENTO QUINTA LOS CHAÑA | ILUSTRE MUNICIPALIDAD DE DIEGO DE ALMAGRO | 03 | 32 | 3 (2 completas) | 2025-05-09 | Materiales: precio por caja contra precio por unidad (60x) y un P.U. 65 veces más alto |
| [2385-111-LE24](2385-111-LE24/LEEME.md) | MATERIALES DE CONSTRUCCIÓN DIMAO | I MUNICIPALIDAD DE CALAMA | 02 | 45 | 5 (4 completas) | 2025-01-08 | 45 materiales de construcción, 5 ferreterías, una oferta parcial (14/45) |
| [2446-835-LE24](2446-835-LE24/LEEME.md) | ADQ DE MATERIALES DE CONSTRUCCION TONGOY | I MUNICIPALIDAD DE COQUIMBO | 04 | 37 | 4 (4 completas) | 2024-12-26 | Materiales con un P.U. 100 veces la mediana (clavos a $300 c/u) |
| [2446-900-L124](2446-900-L124/LEEME.md) | ADQUISICIÓN DE MATERIALES PARA REPARACIÓN  DE LA DEPENDENCIA DE LA CRU | I MUNICIPALIDAD DE COQUIMBO | 04 | 31 | 4 (4 completas) | 2025-02-14 | 31 materiales eléctricos y de reparación, 4 ofertas a menos de 10 % en total |
| [434-52-LE25](434-52-LE25/LEEME.md) | MATERIALES PARA REPARACION DE INMUEBLES SEGUN MEMO 54 DAF | I MUNICIPALIDAD DE CAUQUENES | 07 | 106 | 4 (3 completas) | 2025-07-08 | 106 materiales: el caso más largo, con precio por caja (113x) y una oferta de 1 línea |
| [2997-34-LE25](2997-34-LE25/LEEME.md) | Mantención Alumbrado Público Comuna Monte Patria | I MUNICIPALIDAD DE MONTEPATRIA | 04 | 6 | 4 (4 completas) | 2025-09-01 | Eléctricas (alumbrado público): 6 materiales, 4 ofertas completas |
| [557639-44-LE25](557639-44-LE25/LEEME.md) | MANTENCIÓN DE CUBIERTAS PARA EST. EDUCACIONALES | CORP MUNICIPAL DE SERVICIOS PUBLICOS TRASPASA | 06 | 6 | 5 (4 completas) | 2025-07-04 | Cubiertas por colegio (1 línea = 1 obra), P.U. de $1 para «no postulo» |
| [2710-61-LE25](2710-61-LE25/LEEME.md) | MANTENCIÓN PREVENTIVA Y REPARATIVA TECHUMBRES APS | MUNICIPALIDAD DE OVALLE | 04 | 6 | 3 (2 completas) | 2025-09-02 | Techumbres por CESFAM (1 línea = 1 obra), una oferta parcial adjudicada |
| [1213444-22-LP25](1213444-22-LP25/LEEME.md) | SERVICIOS DE REMODELACIÓN DE CENTROS DE SALUD | CORP MUNICIPAL SAN FERNANDO PARA LA ATENCION  | 06 | 4 | 4 (3 completas) | 2025-08-19 | Remodelación de baños de CESFAM (sanitarias), 1 línea por recinto |
| [2711-42-LP25](2711-42-LP25/LEEME.md) | NORMALIZACIÓN DE REDES DE GAS ESCUELAS DEM OVALLE | MUNICIPALIDAD DE OVALLE | 04 | 4 | 4 (4 completas) | 2025-10-20 | Redes de gas en escuelas (sanitarias/gas), 4 sectores, una oferta 40 % más cara |
| [2710-18-LE25](2710-18-LE25/LEEME.md) | MEJORAMIENTO DE CIERRE PERIMETRAL PARA CENTROS APS | MUNICIPALIDAD DE OVALLE | 04 | 4 | 5 (3 completas) | 2025-04-01 | Cierres perimetrales por posta (1 línea = 1 obra), 5 oferentes, 2 parciales |
| [2595-72-LE25](2595-72-LE25/LEEME.md) | MATERIALES PARA MANTENCION Y REPARACION | I MUNICIPALIDAD DE PARRAL | 07 | 5 | 8 (3 completas) | 2025-10-02 | Materiales por lote (1 línea = 1 lote), 8 oferentes, P.U. de $1 con «se adjunta PDF» |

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

## Lo que el backend hizo mal o no vio (prueba local del 2026-12-19)

Backend local en memoria, sin presupuesto ni histórico. Las 66 ofertas subieron con HTTP 200 y se
leyeron todas las líneas de cada archivo (0,02 a 1,8 s por oferta). Lo que falló:

1. **«Bruto» en una descripción se toma como «IVA incluido»** (`moneda_iva.py`, regex `\bbrutos?\b`).
   En 1638-32-LE25 la línea «PINO 2 X 10 X 3,2 MT BRUTO» (madera en bruto) hace que el backend
   descuente 19 % a las **tres** ofertas completas y levante `iva_o_moneda` en cada una. Debería
   buscar «bruto» solo en textos de condiciones o totales, no en la descripción de una partida.
2. **El catálogo rechaza nombres de más de 120 caracteres** («El nombre no puede pasar de 120
   caracteres»). Las descripciones municipales largas (1260687-19-LE24, 1213005-1-LE25, 2381-89-LE24,
   3740-22-LE24, 1638-32-LE25, 2446-835-LE24, 2446-900-L124, 557639-44-LE25) quedan como partida
   dudosa en el itemizado y `codigo_dudoso` en cada oferta, aunque el código venga explícito.
   Debería aceptar el código y recortar o guardar el nombre largo aparte.
3. **Errores de 100x pasan sin hallazgo**: clavos a $300 c/u contra $2-5 (2446-835-LE24, línea 12),
   tarugos cobrados por caja contra cantidad en unidades (434-52-LE25, línea 90, 113x), tornillos por
   caja (1638-32-LE25, línea 10, 60x). Sin histórico no hay «precio fuera de rango», y no hay
   comparación entre oferentes de la misma licitación. Debería existir esa comparación.
4. **P.U. de $1 como marcador** («No postulo en esta línea» en 557639-44-LE25, «se adjunta PDF» en
   2595-72-LE25) se lee como precio real. Debería leerse como omisión o al menos avisarse.
5. **Sospecha de IVA por diferencia de ~17 %** en 557639-44-LE25 y 2710-61-LE25: ofertas simplemente
   más caras quedan marcadas `iva_o_moneda`. Es una sospecha razonable, pero con datos reales da
   falsos positivos. En cambio, en 2711-42-LP25 sí acierta: el oferente escribió «propuesta se
   presenta con valores con IVA».
