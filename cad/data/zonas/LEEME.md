# Zonas del plan regulador (caché de geoide)

## De dónde vienen

Servidor ArcGIS público de MINVU, `https://geoide.minvu.cl/server/rest/services/`. Son las únicas cuatro capas IPT que traen parámetros urbanísticos:

| Archivo | Capa | Instrumento (según geoide) |
|---|---|---|
| `lo-barnechea.geojson` | `IPT/PRC_RM_Norte/MapServer/13` | Decreto 0970, 09/10/2025. Sector cordillera: Resolución 537, 30/07/2018 |
| `el-quisco.geojson` | `IPT/PRC_Valparaíso/MapServer/56` | Decreto 1688, D.O. 22/05/2025 |
| `puerto-varas.geojson` | `IPT/PRC_Los_Lagos/MapServer/13` | Resolución 44, D.O. 24/07/2025 |
| `nueva-imperial.geojson` | `IPT/PRC_Araucania/MapServer/16` | Resolución 111, D.O. 26/07/2025 |

Descargado el 18/12/2026 con `cad/scripts/descargar_zonas.py`. Para volver a bajarlo: `python3 cad/scripts/descargar_zonas.py`. Para revisar los lotes de ejemplo contra estas zonas y contra geoide: `python3 cad/scripts/validar_lotes.py --geoide`.

**Advertencia de MINVU.** Estas capas son una «interpretación de los planos oficiales», no el plan legal. MINVU además avisó que dejará de mantener un repositorio propio («eso se irá extinguiendo en la medida que se actualicen los IPT»), así que pueden quedar desactualizadas. Manda la Ordenanza Local vigente. Para cotejar, se leyeron las cuatro ordenanzas:

- [Lo Barnechea](https://lobarnechea.cl/wp-content/uploads/2025/10/ORDENANZA-LOCAL-PRC-2025.pdf)
- [El Quisco](https://elquisco.cl/wp-content/uploads/2025/05/ElQuisco_Ordenanza.pdf)
- [Puerto Varas](https://www.diariooficial.interior.gob.cl/publicaciones/2025/07/24/44206/01/2668970.pdf)
- [Nueva Imperial](https://www.diariooficial.interior.gob.cl/publicaciones/2025/07/26/44208/01/2668289.pdf)

## Forma de los archivos

- Un Feature por **variante de zona**: los polígonos con atributos idénticos van juntos en un MultiPolygon. No se pierde ningún atributo. Si una zona tiene polígonos con valores distintos, sale más de un Feature con el mismo `zona` y una observación que dice en qué difiere.
- `crudo` guarda los atributos de geoide tal cual, salvo dos cambios:
  - `OBJECTID` es la lista de ids agrupados.
  - Se omiten `Shape.STArea()`/`Shape.STLength()`, que son métricas en la proyección de origen.
- `indice.json` trae una entrada por zona: la variante de mayor superficie, con las demás anotadas en `observaciones`.
- Coordenadas EPSG:4326 redondeadas a 6 decimales (~0,1 m).
  - **Lo Barnechea** quedaba sobre 3 MB, así que se simplificó con Douglas-Peucker y tolerancia 0,5 m: de 346.685 a 81.226 vértices, 2,1 MB. Sirve para ubicar la zona, no para deslindes.
  - **Nueva Imperial:** se descartaron 8 astillas de digitalización que colapsan a menos de 0,1 m.

## Reglas de normalización

- **0 y vacío son «sin dato»** → `null` más una observación. La única excepción es El Quisco ZPY, cuyo OBS dice «Zona No Edificable»: ahí COS y CC = 0.
- **COS y CC** son coeficientes. Un COS mayor que 1 no se interpreta: queda `null`.
- **Densidad** en hab/ha brutos. Las cuatro ordenanzas dicen «Densidad bruta máxima (hab/ha)».
- **Altura** en metros en las cuatro comunas. `altura_max_pisos` queda siempre `null`, porque ningún campo de geoide trae pisos (ver Lo Barnechea).
- **DIST y RAS:**
  - «OGUC», «Aplica OGUC» o «2.1.30 OGUC» → `{"tipo":"oguc"}`.
  - Un número → `{"tipo":"valor","metros":…}`.
  - «55°» → `{"tipo":"valor","grados":55}`.
  - 0 o vacío → `null`.
- **`vivienda_permitida`:**
  - `true` si los usos permitidos nombran «Residencial» sin restricción, o «vivienda/viv.».
  - `false` si los prohibidos la nombran, si el residencial permitido es solo hospedaje u hogares, o si hay una lista de usos permitidos sin vivienda.
  - `null` si los textos están rotos o vacíos.
- **Las cifras vienen solo de geoide.** La ordenanza se usó para verificar. Cuando contradice a geoide en algo que cambia un chequeo, el valor queda `null` y la observación cita la ordenanza.

### Por comuna

- **Lo Barnechea.**
  - **AMAXED** es un campo entero: geoide guarda 10,5 m como 10 y 3,5 m como 4. En las zonas del Decreto 970/2025 se corrigió a 10,5 y 3,5, cotejado zona por zona. En las zonas de 2018 el valor puede diferir ±0,5 m.
  - **Pisos:** el «N pisos» del nombre no es la altura base. Por ejemplo, ZEP-8 «8 pisos» tiene base «14 m y 4 pisos», y ZHE-4a «4 pisos» tiene base «10,5 m y 2 pisos». En varias zonas el número del nombre es el máximo con incentivos; no se usa.
  - **Fecha:** P_DO 09/10/2025 es la fecha del decreto; el aviso salió en el D.O. del 30/10/2025.
- **El Quisco.** El DIST de geoide es el «distanciamiento mínimo de adosamiento a L.O.», no la distancia a deslindes; la ordenanza dice «OGUC» para medianeros. `distanciamiento` queda `null` en toda la comuna.
- **Puerto Varas.** geoide no trae DIST ni RAS. Los valores cotejados (ZH3, ZH4, ZH5, ZC) coinciden con la ordenanza.
- **Nueva Imperial.** Los parámetros son los del **uso residencial**; la ordenanza fija otros para equipamiento. DIST viene vacío y se toma OBS_DIST «Aplica OGUC». No trae RAS.

## Rarezas encontradas (de más a menos grave)

1. **Lo Barnechea 2025: COS y densidad en 0 en todas las zonas.** La ordenanza sí los fija, por ejemplo ZHE-2.1: COS 0,35 y 40 hab/ha; ZHE-3: 30 hab/ha; ZHE-2-DC3: 8 hab/ha. Quedan `null`, así que la densidad sale «sin dato» en todo el Lo Barnechea urbano. Con esas densidades, una VIT de 3 viviendas no cabe en la mayoría de las zonas ZHE y ZHP. Los valores de la ordenanza están en `observaciones`.
2. **Lo Barnechea: pisos.** La ordenanza fija «10,5 m y 2 pisos» en ZHE-2.x, ZHE-4a y ZM-2, y geoide no tiene campo de pisos. Por eso la regla de pisos no aparece en los chequeos.
3. **El Quisco: DIST es otra norma** (ver arriba). Usarlo como distanciamiento inventaría retiros laterales de 2 a 10 m.
4. **Sin rasante en El Quisco, Puerto Varas y Nueva Imperial; sin distanciamiento en El Quisco y Puerto Varas.** Con la regla «null = sin_dato», ningún lote de esas comunas puede salir «cabe». Las ordenanzas dicen «OGUC», y la OGUC rige igual cuando el plan calla.
5. **Nueva Imperial ZE1:** geoide permite vivienda y la ordenanza la prohíbe; el texto parece copiado de ZE2. `vivienda_permitida = null`.
6. **Lo Barnechea ZM-6b:** DIST 10 m en geoide y 8 m en la ordenanza. Queda `null`.
7. **El Quisco, usos rotos:**
   - ZR3 trae el mismo texto en UPERM y UPROH.
   - ZR6 tiene los usos permitidos en el campo de prohibidos.
   - ZCH3 no trae UPERM; ICH no trae nada.
   - Las cuatro quedan con vivienda `null`. Según la ordenanza, ZR3 y ZR6 sí permiten vivienda.
8. **Columnas corridas.** Se recuperaron con observación:
   - El Quisco ZR2 tiene «Aislado» en OBS_COS (y COS vacío).
   - El Quisco ZT2 tiene el COS «0,3» en OBS_COS.
   - Puerto Varas ZC tiene «Aislado, Continuo» en OBS_AMAXED.
9. **Polígonos sueltos con otros valores dentro de una misma zona:**
   - El Quisco ZA5: un polígono de 6 ha con COS 5 (el resto 0,2).
   - Puerto Varas ZAV y ZP: un polígono con COS 0 cada una.
   - Puerto Varas ZH3: un polígono con CC 1,8 y 9 m (el resto 1,6 y 10,5 m).
   - Puerto Varas ZT3: dos polígonos con valores distintos.
   - Lo Barnechea QA1: un polígono con los valores de QA2.
10. **Lo Barnechea, sin cotejar con la ordenanza:**
    - ZHE-3: geoide dice solo «Aislado» y la ordenanza admite aislado, pareado y continuo.
    - ZHP-4.1 y ZHP-6.1: CC 0,42 y DIST 0. La ordenanza da valores por uso y no se cotejaron; 0,42 es bajo para «6 pisos».
    - Subzonas ZEE-3: COS 1,0.
    - Zonas de 2018 (Farellones, La Parva, El Colorado, Valle Nevado): sin cotejar.
11. **Antejardín 0 o vacío donde quizá es real:**
    - Nueva Imperial ZM1 trae 0 (agrupamiento continuo). Queda `null`.
    - Puerto Varas ZC viene vacío; la ordenanza dice «No permitido».
12. **Formatos inconsistentes entre capas:**
    - Nombre del documento: N_DOC en Lo Barnechea, N_DO en las demás.
    - DIST y ANTJ son texto en Lo Barnechea y número en las demás.
    - Errata «Aisado» en Lo Barnechea.
    - Fechas: P_DO usa guiones en 2018.
    - El Quisco tiene cinco inmuebles distintos con el código ICH.
13. **Astillas de digitalización:**
    - Nueva Imperial: 35 polígonos de menos de 1 m².
    - Lo Barnechea: 16 polígonos de menos de 1 m².

## Quilpué (agregado el 19-12-2026)

`quilpue.geojson` es distinto de los otros cuatro: la capa de geoide (`IPT/PRC_Valparaíso/MapServer/28`, D.A. 2.732 de 2019) **no trae parámetros**, solo nombre de zona, usos en texto y decreto. Por eso:

- se cargaron solo **ZR1** y **ZR2** (las zonas donde se buscaron sitios para el edificio de 5 pisos). Un punto de Quilpué fuera de ellas sale «sin zona cargada»;
- las cifras vienen de la Ordenanza Local (D.O. 26-07-2019, CVE 1626640, art. 5.1, pp. 28-29, columna «Residencial»). En el Diario Oficial esas tablas son imágenes: se leyeron a ojo y cada zona lo dice en `observaciones` («LEÍDO DE IMAGEN»);
- ZR2: 5 pisos o 17,5 m; 340 hab/ha; COS 0,3; CC 1,2; lote mínimo 1.000 m²; antejardín 5 m; distanciamiento OGUC art. 2.6.3. ZR1: 8 pisos o 28 m; 450 hab/ha; COS 0,25; CC 1,3;
- rasante null (la tabla no fija una; rige la OGUC).

Detalle y fuentes probadas en `datawarehouse/notes/2026-12-19-lotes-en-altura.md`.
