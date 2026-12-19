# Licitaciones reales para probar NextBrick · tanda 2 (MOP, salud, FF.AA., educación y otros)

43 licitaciones públicas **reales y adjudicadas** de Mercado Público (oct-2024 a oct-2025), con
196 ofertas detalladas línea por línea, de organismos que **no** son municipalidades ni SERVIU (esas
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
| [1392-47-LE24](1392-47-LE24/LEEME.md) | Servicio de Habilitación de Baños y Remodelaciones | DIRECCION GENERAL DE AERONAUTICA CIVIL | 13 | terminaciones | 22 | 2 | 12 | brecha de totales 1.1x |
| [1392-56-LE24](1392-56-LE24/LEEME.md) | Servicio reparaciones y remodelaciones en baño de varones de | DIRECCION GENERAL DE AERONAUTICA CIVIL | 13 | sanitarias | 20 | 2 | 27 | brecha de totales 1.2x |
| [2272-18-LE24](2272-18-LE24/LEEME.md) | TRABAJOS DE MEJORAMIENTO DE DEPENDENCIAS SECCIÓN PLANIFICACI | DIRECCION GENERAL DE AERONAUTICA CIVIL | 13 | terminaciones | 12 | 3 | 37 | brecha de totales 1.2x |
| [4221-2-LE25](4221-2-LE25/LEEME.md) | MANTENIMIENTO DE VIVIENDAS FISCALES | DIRECCION GENERAL DE AERONAUTICA CIVIL | 02 | terminaciones | 11 | 3 | 12 | brecha de totales 1.1x |
| [1116003-5-LE25](1116003-5-LE25/LEEME.md) | MANTENIMIENTO DE INFRAESTRUCTURA Y NORMALIZACION ELECTRICA | DIRECCION GENERAL DE AERONAUTICA CIVIL | 02 | electricas | 15 | 2 | 6 | brecha de totales 1.4x |
| [2271-17-LE25](2271-17-LE25/LEEME.md) | Mantenimiento general de cámaras eléctricas en Aeropuerto Ar | DIRECCION GENERAL DE AERONAUTICA CIVIL | 13 | electricas | 11 | 4 | 0 | brecha de totales 1.2x |
| [1116007-49-LE24](1116007-49-LE24/LEEME.md) | Servicio mantenimiento y reparación casas fiscales | DIRECCION GENERAL DE AERONAUTICA CIVIL | 12 | terminaciones | 9 | 5 | 0 | brecha de totales 1.4x |
| [4215-5-LE25](4215-5-LE25/LEEME.md) | Mejoramiento VV.FF. Pichi Pelluco en Puerto Montt | DIRECCION GENERAL DE AERONAUTICA CIVIL | 10 | terminaciones | 7 | 5 | 0 | brecha de totales 1.8x |
| [2271-43-LE25](2271-43-LE25/LEEME.md) | Trabajos de regularización de la oficina de Transporte y otr | DIRECCION GENERAL DE AERONAUTICA CIVIL | 13 | terminaciones | 8 | 5 | 0 | brecha de totales 1.3x |
| [892-8-LE25](892-8-LE25/LEEME.md) | CONSERVACION DE ESTACIONES METEOROLOGICAS. | MINISTERIO DE OBRAS PUBLICAS DIREC CION  | 07 | obras_civiles | 58 | 4 | — | brecha de totales 1.3x |
| [892-5-LE25](892-5-LE25/LEEME.md) | CONSERVACIÓN DE ESTACIONES PIEZOMÉTRICAS | MINISTERIO DE OBRAS PUBLICAS DIREC CION  | 07 | obras_civiles | 42 | 11 | 168 | brecha de totales 1.8x |
| [892-6-LE25](892-6-LE25/LEEME.md) | CONSERVACIÓN DE ESTACIONES HIDROMÉTRICAS. | MINISTERIO DE OBRAS PUBLICAS DIREC CION  | 07 | obras_civiles | 26 | 3 | — | brecha de totales 1.3x |
| [892-10-CO25](892-10-CO25/LEEME.md) | CONSERVACION ESTACIONES FLUVIOMETRICAS | MINISTERIO DE OBRAS PUBLICAS DIREC CION  | 07 | obras_civiles | 62 | 3 | — | brecha de totales 1.1x |
| [822-15-L124](822-15-L124/LEEME.md) | OBRAS DE HABILITACIÓN DIRECCIÓN ARQUITECTURA VALPARAISO | MINISTERIO DE OBRAS PUBLICAS DIREC CION  | 13 | terminaciones | 8 | 4 | 2 | brecha de totales 1.4x |
| [1024-29-LE25](1024-29-LE25/LEEME.md) | SERV. SISTEMA LUMINARIAS PESAJE HUARA DRV-TARAPACA | MINISTERIO DE OBRAS PUBLICAS DIREC CION  | 01 | electricas | 7 | 2 | 0 | brecha de totales 1.1x |
| [926853-3-LP25](926853-3-LP25/LEEME.md) | Obras menores temporales y casas comandos ZB Vald | DIVISION LOGISTICA DEL EJERCITO | 14 | terminaciones | 13 | 5 | 39 | 4 ofertas parciales |
| [3351-3-LE25](3351-3-LE25/LEEME.md) | SERVICIO DE MANTENIMIENTO Y REPARACIÓN LABORATORIO | DIVISION LOGISTICA DEL EJERCITO | 13 | terminaciones | 40 | 2 | 12 | brecha de totales 1.3x |
| [1013609-3-LE25](1013609-3-LE25/LEEME.md) | Servicio instalación y cambio de ventanas cas OF | DIVISION LOGISTICA DEL EJERCITO | 02 | terminaciones | 6 | 2 | 18 | brecha de totales 1.1x |
| [697055-2-LE25](697055-2-LE25/LEEME.md) | Obras de Habilitación y Mantención de Fiscalías | MINISTERIO PUBLICO | 04 | terminaciones | 7 | 5 | 9 | brecha de totales 1.3x, 2 ofertas parciales |
| [1426099-7-LE25](1426099-7-LE25/LEEME.md) | MANTENIMIENTO Y REPARACION DE INFRAESTRUCTURA | SERVICIO NACIONAL DE REINSERCION SOCIAL  | 09 | terminaciones | 10 | 3 | 21 | 2 ofertas parciales |
| [1867-30-LE25](1867-30-LE25/LEEME.md) | Mant y rep de Cantones de Reclutamiento y VVFF | DIRECCION GENERAL DE MOVILIZACIONN NACIO | 13 | terminaciones | 12 | 6 | 49 | 5 ofertas parciales |
| [1210674-33-LQ24](1210674-33-LQ24/LEEME.md) | MEJORAMIENTO DE ESPACIOS CENTROS AADD | SERVICIO NACIONAL DE PROTECCIÓN ESPECIAL | 13 | terminaciones | 8 | 3 | 6 | 2 ofertas parciales |
| [3256-10-LE25](3256-10-LE25/LEEME.md) | MANTENCION MATRIZ AGUA POTABLE POBLACION NAVAL | DIRECCION DE ABASTECIMIENTO DE LA ARMADA | 08 | sanitarias | 26 | 2 | 15 | 1 ofertas parciales |
| [1057547-159-LE25](1057547-159-LE25/LEEME.md) | CONVENIO DE CONFECCIÓN E INSTALACION DE VENTANAS | SERVICIO DE SALUD VALDIVIA HOSPITAL BASE | 14 | terminaciones | 11 | 4 | — | brecha de totales 2.2x |
| [2179-32-LE24](2179-32-LE24/LEEME.md) | SUMINISTRO E INSTALACION EQUIPOS AIRE ACONDICIONAD | CORP ADMINISTRATIVA DEL PODER JUDICIAL | 09 | climatizacion | 9 | 7 | — | brecha de totales 2.3x |
| [2179-8-LE25](2179-8-LE25/LEEME.md) | SUMINISTRO E INSTALACION EQUIPOS AIRE ACONDICIONAD | CORP ADMINISTRATIVA DEL PODER JUDICIAL | 09 | climatizacion | 7 | 6 | — | brecha de totales 1.6x |
| [542429-5-LE25](542429-5-LE25/LEEME.md) | Servicios mantenimiento equipos de climatización | UNIDAD ADMINISTRADORA DE LOS TRIBUNALES  | 13 | climatizacion | 16 | 7 | — | brecha de totales 1697366.5x, 4 ofertas parciales |
| [837-42-LP25](837-42-LP25/LEEME.md) | SC212 SERV. MANTENCIÓN ClIMATIZACIÓN SEDES Z. SUR | SERVICIO MEDICO LEGAL | 13 | climatizacion | 19 | 5 | — | brecha de totales 12526068.1x, 1 ofertas parciales |
| [5053-169-LP24](5053-169-LP24/LEEME.md) | Reparación de Chiller N°1 N°2 N°3 Nº4 y Nº5 de diferentes Ce | SERVICIO DE SALUD DEL MAULE HOSPITAL DE  | 07 | climatizacion | 7 | 2 | — | brecha de totales 11020040.6x |
| [1070620-50-LQ25](1070620-50-LQ25/LEEME.md) | rfm Servicio de Mantenimiento de Infraestructura | HOSPITAL DOCTOR ERNESTO TORRES GALDAMES | 01 | terminaciones | 9 | 4 | — | brecha de totales 3.1x |
| [1233619-25-LR24](1233619-25-LR24/LEEME.md) | CONVENIO DE SUMINISTRO MANTENCIÓN Y REPARACIÓN | SERVICIO LOCAL DE EDUCACIÓN PÚBLICA MAUL | 07 | terminaciones | 9 | 4 | — | brecha de totales 1.8x, 2 ofertas parciales |
| [2018-52-LE25](2018-52-LE25/LEEME.md) | PROVISIÓN E INSTALACIÓN DE CONTENEDORES MODULARES | DIRECCION GENERAL DE AERONAUTICA CIVIL | 13 | terminaciones | 10 | 2 | — | brecha de totales 1.0x |
| [1057389-55-LE24](1057389-55-LE24/LEEME.md) | Arriendo e instalación de conteiner | SERVICIO SALUD ARAUCANIA NORTE HOSPITAL  | 09 | terminaciones | 7 | 3 | — | brecha de totales 4.4x, 1 ofertas parciales |
| [1079563-15-LE25](1079563-15-LE25/LEEME.md) | ADQ. MAT. CONSTRUCCIÓN GASFITERÍA Y ELÉCTRICOS. | DIRECCION DE LOGISTICA DE CARABINEROS | 06 | sanitarias | 31 | 5 | — | 5 ofertas parciales |
| [1079563-22-LE25](1079563-22-LE25/LEEME.md) | ADQ. MAT. CONSTRUCCIÓN GASFITERÍA Y ELÉCTRICOS. | DIRECCION DE LOGISTICA DE CARABINEROS | 06 | sanitarias | 20 | 7 | — | brecha de totales 1588044.0x, 5 ofertas parciales |
| [1057547-631-LE24](1057547-631-LE24/LEEME.md) | CON. MATERIALES PARA UNIDAD REDES ELECTRICAS II | SERVICIO DE SALUD VALDIVIA HOSPITAL BASE | 14 | electricas | 29 | 4 | — | brecha de totales 1.2x, 1 ofertas parciales |
| [2080-150-LE25](2080-150-LE25/LEEME.md) | COMPRA INSUMOS TABLEROS DE FUERZA Y DIST.ELECTRICA | SERVICIO DE SALUD DEL LIBERTADOR B O'HIG | 06 | electricas | 23 | 5 | — | brecha de totales 2.0x |
| [1969-59-LE24](1969-59-LE24/LEEME.md) | MATERIALES PARA REPARACION DE MURO PERIMETRAL POR DAÑOS DE T | DIRECCION GENERAL DE GENDARMERIA DE CHIL | 08 | obras_civiles | 32 | 11 | — | brecha de totales 190.3x, 5 ofertas parciales |
| [951405-10-LE25](951405-10-LE25/LEEME.md) | ADQ. MATERIALES CONSTRUCCION CASINO SUBOF CMC. - Readjudicad | DIVISION LOGISTICA DEL EJERCITO | 11 | terminaciones | 258 | 2 | — | 1 ofertas parciales |
| [1943-23-LP25](1943-23-LP25/LEEME.md) | CONV SUMIN MANTENCIONES Y REPARACIONES INMUEBLES | CORP NACIONAL FORESTAL | 05 | terminaciones | 132 | 3 | — | brecha de totales 5.0x |
| [2555-34-LE24](2555-34-LE24/LEEME.md) | MATERIALES PARA CONSTRUCCION DE TECHOS COLECTORES | CORP NACIONAL FORESTAL | 04 | terminaciones | 23 | 16 | — | brecha de totales 1.4x, 1 ofertas parciales |
| [1173453-11-L124](1173453-11-L124/LEEME.md) | ADQUISICION DE MATERIALES DE CONSTRUCCION PARA EL C.E.T. DEL | DIRECCION GENERAL DE GENDARMERIA DE CHIL | 03 | terminaciones | 38 | 5 | — | brecha de totales 1.5x, 1 ofertas parciales |
| [2704-179-L124](2704-179-L124/LEEME.md) | (SC 5369) Adquisición Materiales Eléctricos de Iluminación | UNIVERSIDAD DEL BIO BIO | 13 | electricas | 11 | 8 | — | brecha de totales 1.6x |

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

## Lo que salió al probarlas (backend local en memoria, 2026-12-19)

Se probaron 23 de las 43 (las que no tienen `resultado.json` quedaron sin probar por tiempo; el límite de
3 cotizaciones por minuto da ~21 s por oferta). Problemas del backend encontrados, por prioridad:

1. **Precios simbólicos de $1 ocultan omisiones y ganan el ranking.** En Mercado Público quien no quiere
   ofertar una línea pone $1. En `926853-3-LP25`, «Oferente persona natural 1» pone $1 en 11 de 13 líneas
   y queda **1.º del ranking con 100 puntos**; no sale ningún hallazgo. Debería tratarse como omisión
   (o al menos marcarse como precio anómalo). Igual en `5053-169-LP24` y `837-42-LP25` (sin probar).
2. **Itemizado CSV con descripciones largas y comas no se puede leer** (HTTP 422, «No se pudo leer
   itemizado.csv»): `892-6-LE25`, `892-8-LE25`, `892-10-CO25`. Causa: `csv.Sniffer` en
   `estudio/src/nextbrick_estudio/lectura.py` (`leer_grillas`) no determina el separador en los primeros
   2048 caracteres. El archivo es un CSV `;` válido y uniforme (4 columnas en todas las filas).
3. **El catálogo rechaza nombres de más de 120 caracteres** («El nombre no puede pasar de 120
   caracteres»): en 18 licitaciones parte o todo el catálogo queda dudoso, esas partidas faltan en la
   licitación creada y todas las ofertas las marcan como «código dudoso» (335 de los 433 hallazgos de la
   prueba). Las descripciones reales de un itemizado público suelen ser más largas.
4. **Sin comparación de precios entre oferentes**: sin histórico no sale «precio fuera de rango» aunque una
   oferta cobre 3 a 10 veces la mediana de las demás en varias líneas (ver «Qué tiene» en cada LEEME). Solo
   salen `omision`, `codigo_dudoso` e `iva_o_moneda`.
5. Todas las ofertas se leyeron completas (partidas leídas = líneas del archivo) y respondieron en ≤1 s.
