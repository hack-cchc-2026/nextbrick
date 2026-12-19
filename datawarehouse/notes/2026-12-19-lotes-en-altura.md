# Lotes en altura: ¿dónde cabe el edificio Baumax de 5 pisos? (19-12-2026)

Rama `vicente/cad-lotes-en-altura`. Esta nota cuenta:

- qué necesita el edificio de 5 pisos para caber;
- qué fuentes se probaron;
- qué sitios y zonas se cargaron, con su procedencia;
- dónde cabe hoy;
- qué queda sin verificar.

Archivos:

- Lotes: `cad/data/lotes/lotes-en-altura.json` (5 sitios nuevos; el motor los lee junto con los 26 de antes: 31).
- Zonas: `cad/data/zonas/quilpue.geojson` (ZR1 y ZR2 de Quilpué) y sus 2 filas en `indice.json`.
- Normativa: Quilpué en `zonas-termicas.json` (D) y `zonas-sismicas.json` (3).
- VIT: una observación nueva en `baumax-edificio-5p.json` sobre la cobertura «(N) = nacional».
- Tests: `cad/tests/test_lotes_en_altura.py` y los conteos de lotes al día en otros 5 tests.

## 1. Qué necesita el edificio de 5 pisos

La VIT `baumax-edificio-5p` (ficha Minvu VIT N° 15, ORD. N° 2450 de 29-12-2023; láminas de Baumax):

- huella en cruz de 23,31 × 12,70 m = 274,41 m²;
- 5 pisos, 13,62 m del terreno a la cumbrera;
- 20 departamentos × 2,8 habitantes (OGUC art. 2.1.22) = 56 habitantes;
- 1.372 m² edificados (huella × pisos: la ficha no trae el total; el motor lo estima y lo dice).

Sus datos están completos para el motor, salvo la cobertura regional (ver 6).

Con los 26 lotes de antes no cabía en ninguno, con ningún régimen (52 evaluaciones). Fallas que sumaba (un lote puede tener varias): rasante 28, altura 24, distanciamientos 21, dentro del lote 16, densidad 12, constructibilidad 9, ocupación 3, subdivisión 2, uso de suelo 2, antejardín 2.

### Art. 6.2.9: nunca

El art. 6.2.9 (densificación predial, texto del D.S. 21 de 2025) admite hasta 12 viviendas por predio. El edificio trae 20, así que el motor lo descarta por `unidades_por_superficie` en cualquier lote, del tamaño que sea. Solo puede caber con el régimen general (plan regulador + OGUC).

### Régimen general: lo que tiene que admitir la zona

| parámetro | lo que exige el edificio | cuenta |
|---|---|---|
| altura máxima | ≥ 13,62 m, y ≥ 5 pisos si el plan fija pisos | cumbrera desde el terreno |
| densidad bruta | superficie bruta ≥ 56 hab ÷ densidad | 200 hab/ha → 2.800 m²; 250 → 2.240 m²; 340 → 1.647 m²; 450 → 1.244 m² |
| constructibilidad | lote ≥ 1.372 m² ÷ CC | CC 2,4 → 572 m²; CC 1,2 → 1.143 m² |
| ocupación de suelo | lote ≥ 274,41 m² ÷ COS | COS 0,6 → 457 m²; COS 0,3 → 915 m² |
| uso de suelo | vivienda permitida | |

La superficie bruta es el lote más la mitad de la calle del frente (hasta 30 m), así que una calle ancha baja el lote que hace falta.

### Forma mínima del lote (rasante y distanciamientos)

Se buscó con el motor sobre lotes rectangulares en la ZM2 de Nueva Imperial (antejardín 3 m; distanciamientos y rasante de la OGUC), con densidad, CC y COS sin tope para aislar la geometría. Paso de 0,5 m:

- con un ancho de calle conocido de 8 m o más: **33,5 m de frente × 21 m de fondo** (703 m²);
- sin ancho de calle (la rasante del frente se mide desde la línea oficial): 33,5 × 23 m (770 m²).

Los 33,5 m son 23,31 m del edificio más unos 5 m por lado. Esa es la rasante de 70° de la OGUC a 13,62 m de altura: 13,62 ÷ tan 70° = 4,96 m. Los 21 m son 3 m de antejardín, 12,70 m de edificio y unos 5 m al fondo. Con antejardín de 5 m (Quilpué) el fondo sube unos 2 m.

### Lo que manda en la práctica: la densidad

Con las zonas que ya teníamos, el lote mínimo con calle de 20 m sale (`buscar-zonas` del motor):

| zona | mínimo |
|---|---|
| El Quisco ZC1, ZC2, ZA1, ZA2 (200 hab/ha) | 2.000 m² |
| El Quisco ZE1 (100 hab/ha) | 4.800 m² |
| Nueva Imperial ZM2 (250 hab/ha) | 1.533 m² |
| Lo Barnechea QA2 (340 hab/ha) | 1.144 m² |

Sin ancho de calle, El Quisco pide 2.800 m².

**Zonas que admiten el edificio, de las que ya estaban cargadas:**

- 18 de Lo Barnechea: 8 de ellas del instrumento de 2018 (sector cordillera, centros de esquí), y 10 de 2025 sin densidad en geoide, que dan «faltan datos»;
- 12 de El Quisco: ZA1-3, ZC1-3, ZE1-6;
- 2 de Nueva Imperial: ZM1 y ZM2. ZM1 no tiene antejardín en geoide y sale «faltan datos».

**Por qué fallaba con los 26 lotes de antes:**

- los 12 lotes de ejemplo son chicos para un block de 23 m;
- 13 de los 14 sitios Minvu caen en zonas de 7,2 a 12 m de altura (ZH1, ZH4, ZH5, ZA4, ZR4, ZHP-4.3, ZM, ZMT);
- el único sitio grande en una zona de 14 m es `lo-barnechea-r01` (ZEP-8), y da «faltan datos» porque geoide no trae densidad ni ocupación para Lo Barnechea 2025.

## 2. Fuentes probadas

| fuente | URL | resultado |
|---|---|---|
| Capas IPT de geoide con parámetros | `geoide.minvu.cl/server/rest/services/IPT/PRC_*/MapServer/layers?f=json` | Se revisaron Valparaíso, Maule, Biobío, O'Higgins, Ñuble, Coquimbo, Los Ríos y RM Sur. La única capa con AMAXED, DEN, CC o COS es la de El Quisco (ya cargada). Talca (PRC_Maule/2) y Quilpué (PRC_Valparaíso/28) traen solo nombre de zona, usos en texto y decreto. |
| Catastro Nacional de Viviendas Sociales | `.../Catastros/Catastro_Nacional_Viviendas_Sociales/MapServer/0` | Funcionó. En las 4 comunas cargadas, solo «Poblacion Cholchol» (Nueva Imperial, ZM2) y «Bicentenario Etapa I» (Lo Barnechea, ZEP-8, ya cargado) caen en zonas de 14 m o más. |
| Subsidios DS19 | `.../Subsidios/Subsidios_DS19/MapServer/1` | Funcionó: trae TIP_VIV (casas o departamentos). Hay 1 sitio en El Quisco (ZA4), 3 en Puerto Varas, 9 en Quilpué (6 de departamentos en ZR2) y 52 en Talca (17 en U-11). |
| Catastro de condominios sociales | `.../Catastros/Catastro_de_condominios_sociales/MapServer/0` | Trae BLOQUES, N_DEPA y SUP_LOTE, pero **no entrega geometría** (la consulta devuelve atributos sin «geometry»). Con `returnExtentOnly` se ubicaron los 2 de El Quisco y 5 de Lo Barnechea: todos en zonas de 8 a 10,5 m. |
| Subsidios DS49 | `.../Subsidios/Subsidios_DS49/MapServer/0` | Solo puntos, sin polígono: no sirve como sitio. |
| Áreas de riesgo IPT | `.../IPT/IPT_AREA_RIESGO/MapServer/0` | Se consultó por el rectángulo envolvente de cada sitio nuevo: ninguno toca un área de riesgo. La consulta devuelve atributos pero no geometría, así que no se cargó como capa. |
| Overpass (OSM) | `overpass-api.de`, `overpass.kumi.systems` | Ambos fallaron (502 «at capacity» y HTML de error) tras un reintento: se abandonó. |
| API de OSM | `api.openstreetmap.org/api/0.6/map.json?bbox=…` | Funcionó (cajas chicas). Se usó para las calles de los frentes y para buscar sitios cerrados de 1.200 m² o más en zonas de 14 m o más. En Nueva Imperial salió el brownfield. En el centro de El Quisco (ZC1, ZC2, ZA1, ZA2) no salió ninguno. |
| Ordenanza de Quilpué | [D.O. 26-07-2019, CVE 1626640](https://www.diariooficial.interior.gob.cl/publicaciones/2019/07/26/42413/01/1626640.pdf) | Funcionó. Las tablas de normas del art. 5.1 son imágenes (pp. 28-29): se leyeron a ojo y quedan marcadas «LEÍDO DE IMAGEN». |
| Ordenanza de Nueva Imperial | [D.O. 26-07-2025](https://www.diariooficial.interior.gob.cl/publicaciones/2025/07/26/44208/01/2668289.pdf) | Funcionó con un User-Agent de navegador (sin él, 403). ZM2 en la p. 14 coincide con geoide. No fija pisos. |
| Ordenanza de Talca (U-11) | búsquedas web; [modulor.cl](https://modulor.cl/planes-reguladores/talca/capitulo-4-zonificacion-y-normas-urbanisticas/) | **No se encontró el texto oficial.** modulor.cl es una transcripción de terceros e incoherente consigo misma (lista U-11 como «Vivienda densidad media», pero su tabla de densidades no tiene fila U-11). Talca no se cargó (ver 6). |
| Ficha VIT N° 15 (Minvu) | [PDF](https://www.minvu.gob.cl/wp-content/uploads/2025/10/15-Ficha-Baumax-departamento-5-pisos-alta-2025.pdf) | p. 1: «Vivienda Tipo Industrializada (N)», «(N) = nacional». No trae una lista de regiones. |
| Catálogo Minvu de VIT | [construccion-industrializada](https://www.minvu.gob.cl/construccion-industrializada/) | 25 fichas. Las únicas en altura son la N° 13 «Tipo Departamento Base» (Baumax/Nova Unión, «Valle Verde», 5 pisos), la N° 14 (3 pisos, ya cargada) y la N° 15 (5 pisos, ya cargada). |
| Baumax | [viviendas-industrializadas-tipo](https://baumax.cl/viviendas-industrializadas-tipo/) | «Edificios de hasta cinco pisos», 4 departamentos por piso, unos 55,54 m² cada uno; huella y altura no vienen en la página (sí en la lámina ya usada). Sin regiones. |
| SRTM | `api.opentopodata.org/v1/srtm30m` | Altitud de los 5 sitios. |

## 3. Qué se agregó

### Sitios (5)

**Los cuatro polígonos Minvu son sitios de conjuntos completos, no lotes individuales.** Llevan:

- `origen: "minvu_geoide"`, `escala: "conjunto"`;
- `licencia.estado = "sin_declarar"`;
- la etiqueta «polígono de proyecto Minvu (geoide)».

El motor prueba UNA vivienda tipo en todo el sitio, y ya hay viviendas construidas o en obra ahí. El veredicto dice si la norma de hoy admitiría el edificio en ese terreno, no que el terreno esté libre.

**El sitio OSM** es un sitio mapeado en OpenStreetMap (ODbL), no un predio del SII. No sabemos su dueño ni si está disponible.

**En los cinco:**

- suelo y factibilidad sanitaria son inventados (marcados `ficticio`);
- el ancho de calle es una ESTIMACIÓN: 2 × la distancia del medio del frente al eje de la calle en OSM;
- no se nombra a ningún dueño.

| id | sitio | fuente | área m² | zona (% del sitio) | frente: calle OSM · ancho | cotejo vs geoide |
|---|---|---|---|---|---|---|
| `nueva-imperial-r06` | Población Cholchol (22 viv., 1969) | Catastro Viv. Sociales, OBJECTID 3993 | 6.654,7 | ZM2 78,1 (el resto: calles) | arista 0: Chol Chol · 4,1 m (estimado) | IoU 0,99986 |
| `nueva-imperial-03` | sitio eriazo (OSM landuse=brownfield, ex Liceo Industrial; nota OSM: «Se incendió en 2019») | OSM way 154201671 | 5.520,7 | ZM2 90,9 | arista 0: Bernardo O'Higgins · 14,1 m (estimado) | — |
| `quilpue-r01` | Altos de Marga Marga I (178 deptos., terminadas) | DS19 COD_PROY R22 | 13.205,2 | ZR2 100,0 | arista 9: Irma Johnson Molina · 4,2 m (estimado) | IoU 0,99990 |
| `quilpue-r02` | Altos de Marga Marga II (232 deptos., terminadas) | DS19 COD_PROY R25 | 20.192,8 | ZR2 99,5 | arista 17: Irma Johnson Molina · 7,0 m (estimado) | IoU 0,99989 |
| `quilpue-r03` | Condominio Doña Sofía (145 deptos., en ejecución) | DS19 COD_PROY 159246 | 9.963,5 | ZR2 82,5 (el resto: calles) | arista 0: calle sin nombre (living_street) · 7,3 m (estimado) | IoU 0,99991 |

**El frente** se eligió con la regla de `lotes-reales.json`:

1. la calle de la dirección pública;
2. si no, la arista más larga que da a una calle;
3. siempre con el edificio que ubica el motor dentro de la zona declarada.

En `nueva-imperial-03` la calle de la dirección (Sotomayor 646) dejaba el edificio un 12,6 % fuera de ZM2, así que se tomó O'Higgins. En los cinco, el edificio de 5 pisos y la VIT de 3 pisos quedan al 100 % dentro de la zona (revisado con el GeoJSON). La zona del centro coincide con geoide en línea en los 31 lotes (`validar_lotes.py --geoide`).

**Ojo con el borde de los sitios.** En Cholchol y en Altos de Marga Marga I el borde del polígono va a 2-3 m del eje de la calle, así que el antejardín puede salir optimista. En `quilpue-r01` la rasante queda justa: 13,62 m contra un tope de 13,62 m en la posición que elige el motor.

### Zonas: Quilpué ZR1 y ZR2

- **Polígonos:** de geoide (`IPT/PRC_Valparaíso/MapServer/28`, D.A. 2.732 de 2019). Esa capa trae solo nombre de zona, usos en texto y decreto.
- **Cifras:** solo de la Ordenanza Local, art. 5.1, columna «Residencial», leídas de imagen. Las de ZR1 están en la p. 28 y las de ZR2 en la p. 29.

| zona | altura | densidad bruta | COS | CC | lote mín. | antejardín | distanciamiento | agrupamiento |
|---|---|---|---|---|---|---|---|---|
| ZR1 | 8 pisos o 28 m | 450 hab/ha | 0,25 | 1,3 | 1.000 m² | 5 m | OGUC art. 2.6.3 | aislado, pareado |
| ZR2 | 5 pisos o 17,5 m | 340 hab/ha | 0,3 | 1,2 | 1.000 m² | 5 m | OGUC art. 2.6.3 | aislado, pareado |

- **Rasante:** null (la tabla no fija una; rige la OGUC).
- **Adosamiento «No se permite»:** el motor no lo modela.
- **Solo se cargaron estas dos zonas.** Un punto de Quilpué fuera de ellas sale «sin zona cargada».

### Normativa

- **Zona térmica de Quilpué: D.** Tabla CEV p. 1: «De Valparaíso | Marga Marga | Quilpué | D».
- **Zona sísmica: 3.** NCh433 Tabla 4.1, fila 5a.

### Edificios

**No se agregó ninguno.** El único otro edificio tipo en altura del catálogo Minvu es la VIT N° 13 «Tipo Departamento Base» («Valle Verde», 5 pisos, Baumax con Nova Unión). Su ficha muestra un solo departamento: no publica la planta del edificio ni la huella ni la altura total. Según el equipo de datos (sin verificar aquí), está aprobada solo para zona térmica D, suelo C y zona sísmica 2.

Queda como candidata. Le falta:

- la huella con cotas;
- la altura total;
- los departamentos por piso.

## 4. Resultado: el edificio de 5 pisos en los 31 lotes

Se corrió la matriz completa: 5 VIT × 31 lotes × 2 regímenes = 310 evaluaciones, sin errores.

El edificio de 5 pisos:

- **cabe en 5 lotes**, todos nuevos, con la norma general: «cabe», sin complementos;
- da «faltan datos» en 1 (`lo-barnechea-r01`);
- no cabe en los otros 25.

Con el art. 6.2.9 no cabe en ninguno.

El único chequeo sin dato en los 5 es `cobertura_regional`, que es un aviso y no cambia el veredicto.

Valores con la norma general:

| lote | altura (tope) | pisos (tope) | densidad hab/ha (tope) | CC (tope) | COS (tope) |
|---|---|---|---|---|---|
| `nueva-imperial-r06` | 13,62 (14) | 5 (5) | 81,4 (250) | 0,21 (2,4) | 0,04 (0,6) |
| `nueva-imperial-03` | 13,62 (14) | 5 (5) | 89,9 (250) | 0,25 (2,4) | 0,05 (0,6) |
| `quilpue-r01` | 13,62 (17,5) | 5 (5) | 42,2 (340) | 0,10 (1,2) | 0,02 (0,3) |
| `quilpue-r02` | 13,62 (17,5) | 5 (5) | 27,5 (340) | 0,07 (1,2) | 0,01 (0,3) |
| `quilpue-r03` | 13,62 (17,5) | 5 (5) | 54,0 (340) | 0,14 (1,2) | 0,03 (0,3) |

Tabla completa (edificio de 5 pisos; «qué falla» = chequeos «no cumple»):

| lote | zona | general | qué falla (general) | art. 6.2.9 | qué falla (6.2.9) |
|---|---|---|---|---|---|
| **`nueva-imperial-r06`** (nuevo) | ZM2 | cabe | — | no cabe | 20 viviendas > 12 (unidades_por_superficie) |
| **`nueva-imperial-03`** (nuevo) | ZM2 | cabe | — | no cabe | 20 viviendas > 12 (unidades_por_superficie) |
| **`quilpue-r01`** (nuevo) | ZR2 | cabe | — | no cabe | rasante, 20 viviendas > 12 (unidades_por_superficie) |
| **`quilpue-r02`** (nuevo) | ZR2 | cabe | — | no cabe | 20 viviendas > 12 (unidades_por_superficie) |
| **`quilpue-r03`** (nuevo) | ZR2 | cabe | — | no cabe | 20 viviendas > 12 (unidades_por_superficie) |
| `el-quisco-01` | ZR1 | no cabe | dentro_del_lote, distanciamientos, rasante, constructibilidad, altura_maxima, densidad | no cabe | dentro_del_lote, distanciamientos, rasante, 20 viviendas > 12 (unidades_por_superficie) |
| `el-quisco-02` | ZR1 | no cabe | dentro_del_lote, subdivision_predial_minima, distanciamientos, rasante, ocupacion_suelo, constructibilidad, altura_maxima, densidad | no cabe | dentro_del_lote, distanciamientos, rasante, 20 viviendas > 12 (unidades_por_superficie) |
| `el-quisco-03` | ZR1 | no cabe | dentro_del_lote, subdivision_predial_minima, distanciamientos, rasante, ocupacion_suelo, constructibilidad, altura_maxima, densidad | no cabe | dentro_del_lote, distanciamientos, rasante, 20 viviendas > 12 (unidades_por_superficie) |
| `el-quisco-04` | ZM5 | no cabe | dentro_del_lote, uso_suelo, distanciamientos, rasante, ocupacion_suelo, constructibilidad, altura_maxima, densidad | no cabe | dentro_del_lote, uso_suelo, distanciamientos, rasante, 20 viviendas > 12 (unidades_por_superficie) |
| `el-quisco-r01` | ZA4 | no cabe | altura_maxima | no cabe | 20 viviendas > 12 (unidades_por_superficie) |
| `el-quisco-r02` | ZR4 | no cabe | altura_maxima | no cabe | 20 viviendas > 12 (unidades_por_superficie) |
| `lo-barnechea-01` | PA1 | no cabe | rasante, constructibilidad, altura_maxima, densidad | no cabe | rasante, 20 viviendas > 12 (unidades_por_superficie) |
| `lo-barnechea-02` | ZHP-3.1 | no cabe | dentro_del_lote, distanciamientos, rasante, constructibilidad, altura_maxima | no cabe | dentro_del_lote, distanciamientos, rasante, 20 viviendas > 12 (unidades_por_superficie) |
| `lo-barnechea-03` | ZHP-4.1 | no cabe | dentro_del_lote, distanciamientos, rasante, constructibilidad, altura_maxima | no cabe | dentro_del_lote, distanciamientos, rasante, 20 viviendas > 12 (unidades_por_superficie) |
| `lo-barnechea-04` | ZM-6a | no cabe | distanciamientos, rasante | no cabe | 20 viviendas > 12 (unidades_por_superficie) |
| `lo-barnechea-r01` | ZEP-8 | faltan datos | — (sin dato: ocupacion_suelo, densidad) | no cabe | 20 viviendas > 12 (unidades_por_superficie) |
| `lo-barnechea-r02` | ZHP-4.3 | no cabe | distanciamientos, altura_maxima | no cabe | rasante, 20 viviendas > 12 (unidades_por_superficie) |
| `lo-barnechea-r03` | ZHP-4.3 | no cabe | altura_maxima | no cabe | 20 viviendas > 12 (unidades_por_superficie) |
| `nueva-imperial-01` | ZH3 | no cabe | constructibilidad, altura_maxima, densidad | no cabe | 20 viviendas > 12 (unidades_por_superficie) |
| `nueva-imperial-02` | ZH3 | no cabe | altura_maxima, densidad | no cabe | 20 viviendas > 12 (unidades_por_superficie) |
| `nueva-imperial-r01` | ZH1 | no cabe | dentro_del_lote, distanciamientos, rasante, constructibilidad, altura_maxima, densidad | no cabe | distanciamientos, rasante, 20 viviendas > 12 (unidades_por_superficie) |
| `nueva-imperial-r02` | ZH1 | no cabe | distanciamientos, rasante, altura_maxima, densidad | no cabe | distanciamientos, rasante, 20 viviendas > 12 (unidades_por_superficie) |
| `nueva-imperial-r03` | ZH1 | no cabe | distanciamientos, rasante, altura_maxima, densidad | no cabe | rasante, 20 viviendas > 12 (unidades_por_superficie) |
| `nueva-imperial-r04` | ZH1 | no cabe | altura_maxima | no cabe | 20 viviendas > 12 (unidades_por_superficie) |
| `nueva-imperial-r05` | ZH1 | no cabe | altura_maxima | no cabe | 20 viviendas > 12 (unidades_por_superficie) |
| `puerto-varas-01` | ZH4 | no cabe | antejardin, rasante, altura_maxima, densidad | no cabe | dentro_del_lote, antejardin, rasante, 20 viviendas > 12 (unidades_por_superficie) |
| `puerto-varas-02` | ZC | no cabe | dentro_del_lote, distanciamientos, rasante, altura_maxima, densidad | no cabe | dentro_del_lote, distanciamientos, rasante, 20 viviendas > 12 (unidades_por_superficie) |
| `puerto-varas-r01` | ZM | no cabe | altura_maxima | no cabe | 20 viviendas > 12 (unidades_por_superficie) |
| `puerto-varas-r02` | ZMT | no cabe | altura_maxima | no cabe | 20 viviendas > 12 (unidades_por_superficie) |
| `puerto-varas-r03` | ZH4 | no cabe | altura_maxima | no cabe | 20 viviendas > 12 (unidades_por_superficie) |
| `puerto-varas-r04` | ZH5 | no cabe | rasante, altura_maxima | no cabe | rasante, 20 viviendas > 12 (unidades_por_superficie) |


**Los otros VIT en los 5 sitios nuevos:**

- la VIT de 3 pisos da «cabe» en los 3 de Quilpué y «cabe con complementos» en los 2 de Nueva Imperial (paquete térmico: zona F);
- las VIT de 1 y 2 pisos (Promet, Tecnopanel, Tecnotruss) dan «faltan datos» en Quilpué y «cabe con complementos» en Nueva Imperial. En los dos casos falta lo mismo: esas VIT no informan su altura, así que rasante, distanciamientos y altura quedan sin dato. Es un vacío que ya tenían, no de estos sitios.

Los 26 lotes de antes dan exactamente lo mismo que antes para el edificio de 5 pisos (diff vacío).

## 5. Tests

- `cad/tests/test_lotes_en_altura.py` (5 tests):
  - los 5 sitios cargan y llevan su rótulo;
  - no hay datos personales;
  - el motor corre con todas las VIT y los dos regímenes;
  - el edificio de 5 pisos cabe con la norma general dentro del lote, y no cabe con el 6.2.9 por las 20 viviendas;
  - las cifras de ZR2 son las de la ordenanza.
- Conteos al día:
  - `test_lotes_reales` (31 lotes);
  - `test_match` (18 Minvu, 5 OSM);
  - `test_recorrido` (18 sitios Minvu);
  - `test_licitacion` y `test_textos_region` (la licitación de Valparaíso ahora ve 9 lotes en la región: El Quisco y Quilpué).

## 6. Qué queda sin verificar

- **Talca (Maule) no se cargó.** 17 sitios DS19 caen en U-11, entre ellos «Valles de San Miguel» (COD_PROY 158694 y 164904, recepción total, 87-91 % en U-11 y el resto en U-14). Según el equipo de datos, el SEA lo describe como 25 edificios de 5 pisos; no se leyó aquí.
  - Las cifras de U-11 que circulan (540 hab/ha, CC 3, COS 0,6, lote mínimo 260 m², altura por rasante) vienen de modulor.cl, una transcripción de terceros. No se encontró la ordenanza oficial: Res. 342 del GORE Maule, 2011 (geoide dice 26/11/2011; la enmienda del D.O. 13-10-2025 dice «29 de agosto de 2011»). D.A. 3.028 de 2011 según modulor.
  - Con la regla «solo la fuente del propio plan», no se cargan.
  - Para cargarlos: conseguir la ordenanza oficial (Municipalidad de Talca, SECPLA, o la SEREMI Minvu Maule), leer U-11 y descargar `IPT/PRC_Maule/MapServer/2`. Evitar U-15: el equipo de datos encontró dos juegos de normas que se contradicen.
- **Cifras de Quilpué leídas de imagen.** Una segunda lectura independiente las confirmaría. Hay decretos de 2023 que corrigen el art. 5.1 (zona C6); no se revisaron todos para ZR1 y ZR2.
- **Los 4 polígonos Minvu tienen conjuntos construidos o en obra.** Sirven para mostrar que la norma admite un edificio de 5 pisos en ese sitio. No son terrenos disponibles. El brownfield de Nueva Imperial es el único sitio «libre» según OSM, y no se verificó en terreno ni con imágenes.
- **Anchos de calle** estimados desde OSM, no medidos entre líneas oficiales.
- **Suelo y sanitario** inventados. **Áreas de riesgo** revisadas solo por rectángulo envolvente: el motor no las carga.
- **Cobertura regional del edificio de 5 pisos.** La ficha dice «(N) = nacional», pero no da una lista de regiones (ni el ORD 2450). `cobertura_regiones` sigue en null: «nacional» no se tradujo a 16 regiones. El chequeo queda «sin dato», que es un aviso y no cambia el veredicto.
- **Otras pistas del equipo de datos, sin revisar:** Limache, Los Andes, Viña del Mar, y San Javier ZU4 (ordenanza no en línea). También ZR1 de Quilpué (8 pisos o 28 m): está cargada, pero no se le buscaron sitios.
- **Licencia de geoide sin declarar:** confirmarla con el Minvu antes de republicar.
