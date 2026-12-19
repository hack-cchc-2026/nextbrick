# Licitaciones reales para probar NextBrick

43 licitaciones públicas **reales y adjudicadas** de Mercado Público (2024-2025), con 326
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
| [1237849-43-LE24](1237849-43-LE24/LEEME.md) | ADQUISICIÓN E INSTALACIÓN DE VENTANAS TERMOPANEL | CORPORACION MUNICIPAL DE FOMENTO AL DESARROLL | 13 | 4 | 8 (8 completas) | 2024-11-07 | Ventanas termopanel (La Florida), 8 oferentes |
| [1237849-9-LR25](1237849-9-LR25/LEEME.md) | CONSTRUCCIÓN Y HABILITACIÓN DE CENTROS COMUNITARIO | CORPORACION MUNICIPAL DE FOMENTO AL DESARROLL | 13 | 6 | 4 (4 completas) | 2025-09-10 | Construcción y habilitación de centros comunitarios (La Florida) |
| [1398-168-LE24](1398-168-LE24/LEEME.md) | MEJORAMIENTO BASE SAMU O HIGGINS | SERVICIO DE SALUD LIBERTADOR BDO OHIGGINS | 06 | 38 | 4 (3 completas) | 2024-11-21 | Materiales de terminaciones (38 líneas), adjudicación repartida |
| [1409-12-LE25](1409-12-LE25/LEEME.md) | Servicio mejoramientos varios Aeropuerto El Tepual | DIRECCION GENERAL DE AERONAUTICA CIVIL | 10 | 30 | 5 (5 completas) | 2025-10-29 | Caso extremo: una oferta 10 veces más cara (línea 21 a 186x) |
| [1696-19-LE25](1696-19-LE25/LEEME.md) | Mejoramientos y reparaciones menores en diferentes unidades Judiares d | CORP ADMINISTRATIVA DEL PODER JUDICIAL | 15 | 12 | 3 (2 completas) | 2025-08-11 | Obras menores con una oferta que omite 2 partidas |
| [218-26-LE25](218-26-LE25/LEEME.md) | Contrato de Suministro Materiales de Construcción | I MUNICIPALIDAD SAN JOAQUIN | 13 | 4 | 12 (12 completas) | 2025-09-09 | Materiales de construcción (San Joaquín), 12 oferentes |
| [2275-45-LR25](2275-45-LR25/LEEME.md) | REPAVIMENTACIÓN EN DISTINTAS CALLES DE LA COMUNA DE LA PINTANA | I MUNICIPALIDAD DE LA PINTANA | 13 | 4 | 6 (2 completas) | 2025-11-21 | Repavimentación ~$1.400 millones (La Pintana), 6 oferentes |
| [2287-26-LR25](2287-26-LR25/LEEME.md) | EJ.DE OBRAS DE PROYECTOS FRIL-GORE COMUNA MACUL | ILUSTRE MUNICIPALIDAD DE MACUL | 13 | 4 | 6 (2 completas) | 2026-02-20 | Obras FRIL-GORE (Macul), 6 oferentes |
| [2355-1-LP25](2355-1-LP25/LEEME.md) | Conservación Pintura Muros y Otros Cementerio Municipal Punta Arenas | I MUNICIPALIDAD DE PUNTA ARENAS | 12 | 47 | 6 (0 completas) | 2025-04-08 | 47 líneas y ninguna oferta completa (todas omiten partidas) |
| [2413-29-LP25](2413-29-LP25/LEEME.md) | PAVIMENTACIÓN CALLES Y PASAJES COMUNA DE LO PRADO | I MUNICIPALIDAD DE LO PRADO | 13 | 4 | 7 (7 completas) | 2025-08-07 | Bacheo y sumideros a precio unitario (Lo Prado), 7 oferentes |
| [2413-30-LP25](2413-30-LP25/LEEME.md) | REPOSICIÓN Y REPARACIÓN DE VEREDAS DISTINTOS PUNTOS DE LA COMUNA - Rea | I MUNICIPALIDAD DE LO PRADO | 13 | 12 | 6 (6 completas) | 2025-08-07 | Pavimentos a precio unitario; la adjudicada cobra el doble de la mediana |
| [2413-6-LP25](2413-6-LP25/LEEME.md) | CONSTRUCCIÓN DE RESALTOS REDUCTORES DE VELOCIDAD | I MUNICIPALIDAD DE LO PRADO | 13 | 4 | 4 (4 completas) | 2025-03-19 | Resaltos reductores de velocidad (Lo Prado) |
| [2413-7-LR25](2413-7-LR25/LEEME.md) | PROVISIÓN Y MANTENCIÓN DE LA SEÑALIZACIÓN VIAL DEMARCACIONES Y OTROS S | I MUNICIPALIDAD DE LO PRADO | 13 | 23 | 10 (10 completas) | 2025-05-07 | Señalización vial y demarcación, 23 líneas y 10 oferentes |
| [2423-13-LQ25](2423-13-LQ25/LEEME.md) | SUMINISTRO PROV. E INST. DE JUEGOS INFANTILES MOB | I MUNICIPALIDAD DE PUENTE ALTO | 13 | 4 | 7 (2 completas) | 2025-09-10 | Juegos infantiles y mobiliario (Puente Alto) |
| [2427-49-LE25](2427-49-LE25/LEEME.md) | ADQUISICIÓN MATERIALES DE CONSTRUCCIÓN | I MUNICIPALIDAD DE VALPARAISO | 05 | 48 | 7 (6 completas) | 2025-08-13 | Materiales de construcción, 48 líneas (Valparaíso) |
| [2428-51-LQ25](2428-51-LQ25/LEEME.md) | ADQUISICIÓN DE MATERIALES KIT REPARACIONES Y FALLAS EN VIVIENDAS DE EM | I. MUNICIPALIDAD DE QUILPUE | 05 | 12 | 6 (2 completas) | 2025-06-11 | Kit de reparación de viviendas de emergencia (Quilpué) |
| [2452-168-L124](2452-168-L124/LEEME.md) | MANTENCIÓN  E INSTALACIÓN Y PUESTA EN MARCHA DE GABINETES DE RED HÚMED | I MUNICIPALIDAD DE SANTIAGO | 13 | 4 | 6 (6 completas) | 2024-12-06 | Red húmeda: gabinetes contra incendio (Santiago) |
| [2483-64-LR25](2483-64-LR25/LEEME.md) | SUMINISTRO DE RETIRO E INSTALACIÓN DE EQUIPAMIENTO URBANO MUNICIPALIDA | I MUNICIPALIDAD DE QUILICURA | 13 | 6 | 14 (4 completas) | 2025-07-11 | Equipamiento urbano (Quilicura), 14 oferentes |
| [2490-109-LR24](2490-109-LR24/LEEME.md) | REPARACIÓN DE VEREDAS EN DISTINTAS UNIDADES VECINALES 2024 COMUNA DE  | I MUNICIPALIDAD DE PROVIDENCIA | 13 | 4 | 8 (7 completas) | 2025-01-08 | Reparación de veredas (Providencia), 8 oferentes |
| [2582-115-LR24](2582-115-LR24/LEEME.md) | MEJORAMIENTO ZONAS JUEGOS INFANTILES COMUNA SANTIA | I MUNICIPALIDAD DE SANTIAGO | 13 | 6 | 3 (2 completas) | 2025-07-25 | Zonas de juegos infantiles (Santiago) |
| [2674-87-LE25](2674-87-LE25/LEEME.md) | ADQUIRIR MATERIALES DE CONSTRUCCIÓN Y REPARACIÓN | ILUSTRE MUNICIPALIDAD DE MELIPILLA | 13 | 5 | 9 (2 completas) | 2025-10-20 | Materiales de construcción y reparación (Melipilla) |
| [2684-1-LQ25](2684-1-LQ25/LEEME.md) | P PUB 01-2025 SUMINISTRO DEMARCACIÓN VIAL | I MUNICIPALIDAD DE VILLA ALEMANA | 05 | 6 | 8 (8 completas) | 2025-03-19 | Demarcación vial 2025 (Villa Alemana) |
| [2684-64-LP24](2684-64-LP24/LEEME.md) | P. PUB. N°78-2024 DEMARCACIÓN VIAL 2025 | I MUNICIPALIDAD DE VILLA ALEMANA | 05 | 4 | 3 (3 completas) | 2025-02-03 | Demarcación vial (Villa Alemana) |
| [2721-64-L124](2721-64-L124/LEEME.md) | Materiales Cierre Perimetral Sede Social 14 Febr. | I MUNICIPALIDAD DE BUIN | 13 | 20 | 9 (9 completas) | 2025-01-09 | Cierre perimetral de sede social (Buin), 9 oferentes |
| [2766-201-L124](2766-201-L124/LEEME.md) | TRABAJOS VARIOS CESFAM COMUNA DE LA CISTERNA | I MUNICIPALIDAD DE LA CISTERNA | 13 | 4 | 3 (3 completas) | 2024-12-19 | Trabajos varios en dos CESFAM (La Cisterna) |
| [2793-262-LE24](2793-262-LE24/LEEME.md) | MATERIALES DE CONSTRUCCIÓN PARA OMIL Y PLANETARIO | Municipalidad de Huechuraba | 13 | 29 | 11 (11 completas) | 2024-11-12 | Materiales para OMIL y planetario (Huechuraba), 11 oferentes |
| [2803-2-LE25](2803-2-LE25/LEEME.md) | MANTENCION AIRES ACONDICIONADOS Y REFRIG. CLINICOS | MUNICIPALIDAD DE LOS ANDES | 05 | 16 | 6 (5 completas) | 2025-06-05 | Mantención de aires acondicionados y refrigeración clínica (Los Andes) |
| [2920-32-LE25](2920-32-LE25/LEEME.md) | INSTALACIÓN DE ESTACIÓN MÉDICA RURAL INSULAR | I MUNICIPALIDAD DE JUAN FERNANDEZ | 05 | 47 | 24 (0 completas) | 2025-08-05 | Estación médica rural insular (Juan Fernández): 47 líneas y 24 oferentes |
| [324-248-LE24](324-248-LE24/LEEME.md) | ADQUISICION DE MATERIALES DE MANTENCION | I MUNICIPALIDAD DE CERRILLOS | 13 | 20 | 5 (3 completas) | 2024-12-13 | Materiales de mantención, 20 líneas (Cerrillos) |
| [3385-14-L125](3385-14-L125/LEEME.md) | ADQUISICIÓN DE MATERIALES PARA MANT. Y REPARACIÓN DEL SISTEMA DE GAS D | DIVISION LOGISTICA DEL EJERCITO | 07 | 31 | 5 (5 completas) | 2025-08-18 | Sanitarias (baños y gas), 5 ofertas completas |
| [3740-6-LE25](3740-6-LE25/LEEME.md) | Mejoramiento Y Reparaciones de la Posta Rural Carrizal Bajo | I MUNICIPALIDAD DE HUASCO | 03 | 19 | 3 (3 completas) | 2025-05-27 | Edificación menor (posta rural), 3 ofertas completas y parejas |
| [3776-17-L124](3776-17-L124/LEEME.md) | Adquisición de materiales construcción para juegos madera infantiles | I MUNICIPALIDAD DE HIJUELAS | 05 | 18 | 3 (3 completas) | 2024-10-29 | Materiales para juegos infantiles de madera (Hijuelas) |
| [3827-77-L124](3827-77-L124/LEEME.md) | Artículos eléctricos y de mantención | I MUNICIPALIDAD DE PADRE HURTADO | 13 | 42 | 3 (1 completas) | 2024-11-21 | Artículos eléctricos, 42 líneas (Padre Hurtado) |
| [4013-7-LE25](4013-7-LE25/LEEME.md) | Compra de Servicio de mantención y reparaciones eléctricas | I MUNICIPALIDAD DE PUCHUNCAVI | 05 | 24 | 6 (6 completas) | 2025-09-09 | Eléctricas: precios unitarios con dispersión enorme (0,1x a 10x) |
| [4282-1-LE25](4282-1-LE25/LEEME.md) | MEJORAMIENTOS ESTABLECIMIENTOS EDUCACIONALES | I MUNICIPALIDAD DE CATEMU | 05 | 4 | 10 (10 completas) | 2025-01-28 | Mejoramiento de escuelas (Catemu), 10 oferentes |
| [4412-16-LR25](4412-16-LR25/LEEME.md) | SUMINISTRO DEL SERVICIO DE DEMARCACIÓN VIAL 2025 | I. MUNICIPALIDAD DE QUILPUE | 05 | 4 | 10 (10 completas) | 2025-08-21 | Demarcación vial (Quilpué), 10 oferentes |
| [4451-10-LE25](4451-10-LE25/LEEME.md) | MATERIALES CONSTRUCCION GASFITERIA Y ELECTRICOS | I MUNICIPALIDAD DE SAN CLEMENTE | 07 | 42 | 17 (14 completas) | 2025-01-24 | Gasfitería y eléctricos: 42 líneas y 17 oferentes |
| [48-50-LE25](48-50-LE25/LEEME.md) | Adquisición de materiales para la Sección de Mantención de SERVIU Metr | SERVICIO DE VIVIENDA Y URBANIZACION AREA METR | 13 | 5 | 8 (3 completas) | 2025-11-25 | SERVIU Metropolitano: materiales de mantención |
| [48-91-LE24](48-91-LE24/LEEME.md) | Materiales para la Sección de Mantención | SERVICIO DE VIVIENDA Y URBANIZACION AREA METR | 13 | 5 | 18 (12 completas) | 2024-12-30 | SERVIU Metropolitano: materiales de mantención, 18 oferentes |
| [552975-35-LE25](552975-35-LE25/LEEME.md) | EJECUCIÓN OBRAS DE INVIERNO 2025 - Readjudicada en Id 552975-35-R125 | CORP DE DESARROLLO SOCIAL DE PROVIDENCIA | 13 | 5 | 17 (9 completas) | 2025-06-18 | 17 ofertas, adjudicación por línea a 4 empresas, ofertas parciales |
| [552975-83-LP25](552975-83-LP25/LEEME.md) | EJECUCIÓN DE OBRAS VERANO 2026 | CORP DE DESARROLLO SOCIAL DE PROVIDENCIA | 13 | 10 | 8 (5 completas) | 2025-12-01 | Obras de verano 2026 en colegios (Providencia), 10 líneas |
| [619568-6-LE25](619568-6-LE25/LEEME.md) | SERVICIO MANTENCION DE AIRES ACONDICIONADO NP708 | I MUNICIPALIDAD DE SAN FELIPE | 05 | 4 | 3 (3 completas) | 2025-10-17 | Mantención de aires acondicionados (San Felipe) |
| [892-2-LE25](892-2-LE25/LEEME.md) | CONSERVACION DE ESTACIONES HIDROMETRICAS. | MINISTERIO DE OBRAS PUBLICAS DIREC CION GRAL  | 07 | 21 | 5 (3 completas) | 2025-05-29 | MOP (DGA): obras civiles chicas, 2 ofertas incompletas y P.U. de $1 |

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
