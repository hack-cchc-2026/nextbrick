# Polígonos de proyectos Minvu y casos documentados (19-12-2026)

Esta nota explica los 14 sitios reales que se sumaron al motor y qué dice el motor frente a lo que pasó de verdad en cada uno.

Archivos:

- Lotes: `cad/data/lotes/lotes-reales.json` (14 polígonos de proyectos Minvu; el motor los lee junto con los 12 de `lotes-ejemplo.json`).
- Entorno: `cad/data/contexto/<id>-rNN.json` (OpenStreetMap en su lugar real, una consulta por sitio).
- Casos: `cad/data/casos/casos-documentados.json` (17 casos con resultado real).
- Tests: `cad/tests/test_lotes_reales.py`.

## 1. De dónde salen

El equipo de datos entregó 16 candidatos (`lotes-candidatos.json` y `PREDIOS-Y-CASOS.md`, 19-12-2026). Se cargaron solo los 14 cuyo polígono viene de **geoide.minvu.cl**:

- Catastro Nacional de Viviendas Sociales.
- Subsidios DS19.

Cada uno lleva:

- su fuente (la consulta exacta);
- `licencia.estado = "sin_declarar"` (el mismo criterio que las zonas de geoide que el repo ya usa);
- la fecha de consulta.

Los 2 predios del SIT municipal de Lo Barnechea (roles 3046-009 y 3505-012) **no se suben**: el servicio no declara licencia. El rechazo del rol 3046-009 queda como caso documentado sin polígono. No hay nombres de propietarios ni otros datos personales.

**Estos 14 polígonos son sitios de conjuntos completos, no lotes individuales.** El motor prueba UNA vivienda tipo en todo el sitio. Por eso:

- la ocupación de suelo, la constructibilidad y la densidad salen de una sola casa sobre todo el sitio;
- cada veredicto lo dice, en una observación y en esas tres frases;
- la etiqueta es «polígono de proyecto Minvu (geoide)», distinta de «lote real (OpenStreetMap)» y de «lote ficticio».

## 2. Cómo se validó cada uno

Todo se volvió a hacer aquí, sin tomar los números del equipo de datos.

**Contra geoide:**

- Polígono válido, antihorario, sin repetir el primer punto.
- Se volvió a bajar la geometría original y se reproyectó: IoU de 0,9997 o más, desvío máximo de 4 a 7 mm, la misma área.
- El punto `centro` queda dentro del polígono.
- La zona en ese punto es la misma en el GeoJSON cacheado y en geoide en línea (`validar_lotes.py --geoide`: 26 de 26).
- Altitud SRTM: coincide.
- La región: coincide.
- Lo que dice `caso_real` (viviendas, años, estado DS19): coincide con los atributos de geoide.

**El frente.** Se eligió con una sola regla para los 14. Se toman las aristas de 8 m o más, a 15 m o menos de una calle de OSM, donde la casa que ubica el motor quede al menos en un 99 % dentro de la zona declarada. Entre ellas, en este orden:

1. la que da a la calle de la dirección pública del catastro;
2. si no, la que propuso el equipo de datos;
3. si no, la más larga que dé a una calle;
4. si no, la más larga que dé a un camino de servicio.

En 7 se cambió la arista propuesta porque dejaba la casa en parte fuera de la zona. Con la propuesta original pasaba esto:

- `lo-barnechea-r03` quedaba en un 47 % en área verde (AVEP).
- `nueva-imperial-r04` quedaba en un 70 % en la zona de equipamiento ZE2.
- `el-quisco-r01` quedaba sobre la franja de la avenida, sin zona.

**El ancho de calle.** Es una ESTIMACIÓN desde OSM: 2 × la distancia del medio del frente al eje, solo si esa distancia queda entre 2 y 15 m. Es el mismo método del equipo de datos, que coincide en los 2 sitios donde ellos lo habían medido. Así quedan 7 con ancho estimado y 7 sin dato:

- en 6, el borde del polígono va casi por el eje de la calle (el antejardín puede salir optimista: lo dicen sus observaciones);
- en 1 (Las Golondrinas), la calle está a 21,6 m.

**Suelo y factibilidad sanitaria:** ficticios, como en los demás lotes.

| id | conjunto | área m² | zona (% del sitio) | frente: calle OSM · ancho | IoU geoide | Baumax 3p general | Baumax 3p art. 6.2.9 |
|---|---|---|---|---|---|---|---|
| `nueva-imperial-r01` | Vista Hermosa 7 (2 viv.) | 387,5 | ZH1 100,0 | arista 5: Ernesto Riquelme · 6,4 m (estimado) | 0,9997 | no cabe (distanciamientos) | cabe s/ confirmar |
| `nueva-imperial-r02` | Vista Hermosa 6 (7 viv.) | 1.119,7 | ZH1 100,0 | arista 3: Los Eucaliptus · sin dato | 0,9997 | cabe c/ complementos | cabe s/ confirmar |
| `nueva-imperial-r03` | Los Altos de Imperial 3 (11 viv.) | 2.449,8 | ZH1 75,3 | arista 2: Gabriel González Videla · sin dato | 0,9997 | cabe c/ complementos | cabe s/ confirmar |
| `nueva-imperial-r04` | Huincul 2 (14 viv.) | 4.805,6 | ZH1 49,1, ZE2 15,3 | arista 3 (antes 1): Elicura · sin dato | 0,9999 | cabe c/ complementos | cabe s/ confirmar |
| `nueva-imperial-r05` | Los Caciques (22 viv.) | 3.923,9 | ZH1 86,0, ZE2 3,7 | arista 0 (antes 6): Lord Cochrane · 5,9 m (estimado) | 0,9999 | cabe c/ complementos | cabe s/ confirmar |
| `puerto-varas-r01` | Comité Habitacional de Allegados (16 viv.) | 2.380,2 | ZM 100,0 | arista 3: Pasaje Los Lagos · 8,7 m (estimado) | 0,9999 | cabe c/ complementos | cabe s/ confirmar |
| `puerto-varas-r02` | Comité Habitacional Pablo Neruda (67 viv.) | 4.149,1 | ZMT 98,6, BNUP 1,4 | arista 4: Ramón Freire · sin dato | 0,9999 | cabe c/ complementos | cabe s/ confirmar |
| `puerto-varas-r03` | Condominio Las Golondrinas (288 viv.) | 27.552,4 | ZH4 99,5, BNUP 0,5 | arista 20: Sergio Altamirano · sin dato | 1,0000 | no cabe (altura_maxima) | cabe s/ confirmar |
| `puerto-varas-r04` | Brisas de Puerto Varas II (68 viv.) | 18.679,8 | ZH5 84,7, BNUP 7,9 | arista 26 (antes 22): Pasaje Efvel Krul · 8,0 m (estimado) | 1,0000 | no cabe (rasante) | no cabe (rasante) |
| `lo-barnechea-r01` | Bicentenario Etapa I (150 viv.) | 7.671,5 | ZEP-8 96,2, AVN2 3,8 | arista 6 (antes 4): Avenida Raúl Labbé · 12,1 m (estimado) | 0,9999 | faltan datos | cabe s/ confirmar |
| `lo-barnechea-r02` | Las Lomas II (106 viv.) | 14.917,1 | ZHP-4.3 83,2, AVI2 9,2, AVEP 5,8 | arista 4 (antes 3): Las Lomas · 11,1 m (estimado) | 0,9999 | faltan datos | cabe s/ confirmar |
| `lo-barnechea-r03` | Esperanza de las Lomas (143 viv.) | 34.350,5 | ZHP-4.3 58,7, AVI2 31,9, AVEP 7,4 | arista 3 (antes 1): Las Lomas · sin dato | 1,0000 | faltan datos | cabe s/ confirmar |
| `el-quisco-r01` | Portal de Isla Negra (114 viv.) | 15.103,1 | ZA4 50,5, ZR1 39,6 | arista 2 (antes 3): sin nombre · sin dato | 1,0000 | no cabe (altura_maxima) | cabe s/ confirmar |
| `el-quisco-r02` | P. Tralcamahuida (172 viv.) | 30.792,4 | ZR4 71,3, ZBC2 9,1, AV 3,4 | arista 3 (antes 1): Avenida Isidoro Dubournais · 9,6 m (estimado) | 1,0000 | no cabe (altura_maxima) | cabe s/ confirmar |

«cabe c/ complementos» = cabe con complementos; «cabe s/ confirmar» = cabe sujeto a confirmación (art. 6.2.9).

**Ojo con los sitios que tocan varias zonas.** El motor aplica la zona del centro a todo el sitio y no revisa en qué zona queda la casa. Los más expuestos:

- `lo-barnechea-r03`: 31,9 % en AVI2, un área verde.
- `nueva-imperial-r04`: 15 % en ZE2.
- `el-quisco-r01`: 40 % en ZR1.

Si se mueve la casa, hay que cuidar que quede dentro de la zona declarada.

## 3. Lo que pasó de verdad frente a lo que dice el motor

`casos-documentados.json` clasifica cada caso con `comparacion`:

- **misma_regla**: el motor evalúa la regla que decidió el caso.
- **otra_regla**: el caso se decidió con otro plan o régimen.
- **no_evalua**: el motor no modela esa regla.
- **sin_edificio_comparable**: no se sabe qué se construyó.

Nunca dice que el motor «reproduce» un resultado si no evalúa la misma regla con datos comparables.

- **Lo Barnechea, «Parque Terraza Andino» (rol 3046-009), rechazado.** Era un DFL 2 de 24 edificios. La DOM lo rechazó el 12-02-2026, entre otros motivos, por superar 4 pisos y 14 m (art. 6.1.8). La SEREMI RM rechazó la reclamación (Res. Ex. 603, 07-05-2026, leída aquí). **El motor no lo reproduce**:
  - no modela el tope DFL 2 del art. 6.1.8 (oguc.json lo trae como texto «no resuelto»);
  - aplicaría la altura del plan de hoy, y la DOM evaluó con el plan anterior al 30-10-2025.
- **El Quisco C2 (zona ZAV), regularización rechazada (Res. 3274).** **Misma regla:** en ese punto, el plan cacheado da ZAV sin vivienda permitida, y un lote ahí daría «no cumple» en el uso de suelo. Pero no tenemos el predio, y el PDF no se volvió a leer aquí.
- **El Quisco C1 (riesgo de tsunami, art. 2.1.17), rechazada (Res. Ex. 157).** **El motor no lo reproduce:** la zona ZCH2 admite vivienda y el motor no carga las áreas de riesgo (son otra capa de geoide). El equipo de datos lo había marcado como «Cady llega»; hoy no llega.
- **Las Golondrinas, Puerto Varas (288 departamentos), aprobado y en obra.**
  - El SIG municipal dice APROBADO (verificado).
  - Se aprobó como proyecto en área rural (art. 55). Es coherente con el PAS 160 que pide el SEA.
  - Hoy el plan de 2025 lo pone en la ZH4, con 7,2 m. El motor aplica la ZH4: la VIT de 3 pisos (8,21 m) no cumple la altura, y un edificio de 4 pisos tampoco la cumpliría.
  - Los «4 pisos» los informó el equipo de datos; no aparecen en el documento del SEA que revisamos.
  - **Otra regla**, no una contradicción.
- **Los otros 13 sitios (recepcionados o terminados; permisos de 1979 a 2010, recepciones hasta 2017 y dos DS19 sin año en geoide).** Se aprobaron con las normas de su época (OGUC art. 1.1.3), y no sabemos la tipología construida. El veredicto de la VIT dice si el sitio admite esa vivienda hoy, no si se habría aprobado lo que se construyó:
  - En Nueva Imperial y Puerto Varas (sin Las Golondrinas), la VIT de 3 pisos cabe con complementos en 6 de 8 sitios.
  - En Lo Barnechea, el plan (según geoide) no informa ocupación ni densidad: el motor dice «faltan datos».
  - En El Quisco, la altura de la ZA4 o la ZR4 (8 m) deja fuera a la VIT de 3 pisos por 0,21 m.

## 4. Qué falta

- Un chequeo DFL 2 (4 pisos y 14 m, art. 6.1.8) que se active solo si el proyecto se acoge al DFL 2.
- Las áreas de riesgo del plan (art. 2.1.17): capa 57 de El Quisco en geoide.
- Revisar en qué zona queda la casa cuando el sitio toca varias.
- Un predio individual con un resultado de VIT documentado: hoy no hay ninguno con polígono (ver `PREDIOS-Y-CASOS.md`, sección 3.c).
- Confirmar con el Minvu la licencia de geoide antes de republicar.
