# Casos reales para «VIT en el lote» (18-12-2026)

Esta nota explica el banco de pruebas nuevo: qué viviendas (VIT) y qué lotes usamos, cuáles son reales y cuáles inventados, cómo se calcularon a mano los resultados esperados y en qué casos el motor no está de acuerdo.

Archivos:

- VIT: `cad/data/vit/` (4 nuevas y 1 corregida)
- Lotes: `cad/data/lotes/lotes-ejemplo.json` (12 lotes)
- Casos: `cad/data/casos/casos-reales.json` (34 casos calculados a mano)
- Validador de lotes: `cad/scripts/validar_lotes.py`

Para correrlo: `cd cad && uv run nextbrick-cad casos` (tabla con OK / DIFIERE) y `python3 scripts/validar_lotes.py --geoide` (revisa cada lote contra el plan regulador en línea).

## 1. Las viviendas (VIT)

Todas son viviendas tipo aprobadas por el Minvu (Res. Ex. 59/2023, catálogo de construcción industrializada). Cada dato dice de dónde salió: LEÍDO DIRECTO (de la ficha), INFERIDO (deducido, con el método) o SIN DATO.

| id | qué es | huella (planta) | altura | viviendas | aprobada para | fuente |
|---|---|---|---|---|---|---|
| `baumax-pequeno-condominio-3p` | 3 departamentos en 3 pisos | 7,58 × 9,17 m | 8,21 m | 3 | zonas térmicas A–D, sísmica 3, suelo D, 3 pisos | [ficha Minvu 14](https://www.minvu.gob.cl/wp-content/uploads/2025/10/14-Ficha-Baumax-departamento-pequeno-condominio-2025.pdf) |
| `baumax-edificio-5p` (nueva) | edificio de 20 departamentos | 23,31 × 12,70 m en cruz, 274,41 m² | 13,62 m | 20 | A–F, sísmica 3, suelo D, 5 pisos | [ficha Minvu 15](https://www.minvu.gob.cl/wp-content/uploads/2025/10/15-Ficha-Baumax-departamento-5-pisos-alta-2025.pdf), [ficha Baumax](http://baumax.cl/wp-content/uploads/2025/01/Ficha-Edificio-Tipo.pdf) |
| `tecnopanel-vit-urbana-2p` (nueva) | casa aislada de 2 pisos | 3,484 × 8,176 m | sin dato | 1 | A–E, sísmica 3, suelo E, 2 pisos | [ficha Minvu 10](https://www.minvu.gob.cl/wp-content/uploads/2025/10/10-Ficha-Vivienda-TECNOPANEL-URBANA-2025.pdf), [ficha técnica Tecnopanel](https://tecnopanel.cl/wp-content/uploads/2024/03/VIVIENDA-URBANA-FICHAT.pdf) |
| `tecnotruss-vit-urbana-pareada-2p` (nueva) | casa pareada de 2 pisos | 3,484 × 8,176 m (INFERIDA) | sin dato | 1 | A–E, sísmica 3, suelo D, 2 pisos | [ficha Minvu 19](https://www.minvu.gob.cl/wp-content/uploads/2025/10/19-Ficha-Vivienda-VIT-URABA-PAREADA-2025.pdf) |
| `promet-1-piso` (nueva) | casa de 1 piso en dos módulos | 11,28 × 6,46 m en L, 51,25 m² (INFERIDA) | sin dato | 1 | C–D, sísmica 3, suelo E, 1 piso | [ficha Minvu 23](https://www.minvu.gob.cl/wp-content/uploads/2025/10/23-Ficha-Vivienda-PROMET-1-PISO-2025.pdf) |

Cómo se sacaron las medidas que no venían escritas:

- **Edificio Baumax:** las cotas están en la ficha de Baumax. La superficie edificada total no se publica; el motor la estima como huella × 5 pisos = 1.372,03 m² y lo avisa.
- **Casa Tecnopanel:** las cotas (817,6 × 348,4 cm) vienen en la ficha técnica del fabricante.
- **Pareada Tecnotruss (Urabá):** no trae cotas. Es del mismo fabricante, tiene los mismos 52,57 m² y la misma distribución que la Tecnopanel, y la proporción del dibujo coincide (0,43 contra 0,426). Por eso se usaron las mismas medidas. La escala gráfica del afiche no sirve: da superficies muy distintas de las declaradas.
- **Promet:** no trae cotas y la escala gráfica da 26,4 m² cuando la ficha declara 51,28 m². Se midió la forma con la escala gráfica y después se agrandó todo por un mismo factor (×1,393) hasta igualar la superficie declarada. Es la inferencia más débil del grupo; el archivo lo marca con `dimensiones_inferidas: true`. Si se prefiere no usarla, se pueden borrar el archivo y sus 5 casos sin afectar al resto.
- **Altura de las tres casas:** ninguna ficha la publica, así que queda vacía. Con eso el motor no puede revisar la altura máxima, la rasante ni la distancia de la OGUC (que depende de la altura), y lo dice como «sin dato».

**Fachadas con vano.** Toda fachada con una puerta o ventana se marcó «con vano». Solo se marcó «sin vano» un muro que la ficha muestra ciego. Si hay dudas, queda vacía, y el motor la trata como con vano.

**Corrección en la Baumax de 3 pisos.** La fachada derecha (arista 1) tiene la puerta del hall de acceso del primer piso y estaba marcada sin vano. Una puerta es un vano (OGUC art. 1.1.2), así que ahora está con vano. Consecuencias: esa fachada ya no se puede adosar, y pide 2,5 m bajo el art. 6.2.9 o 4,0 m con la norma general (8,21 m de alto).

**VIT que no se pudieron usar** porque la ficha no trae medidas ni un plano medible: E2E Pareada 86, Santa Magdalena, Limarí, Eterna, Huechuraba, Valle Verde (N° 13), Tecnofast y Canada House.

## 2. Los lotes

Son 12. Cuatro son sitios reales dibujados en OpenStreetMap; los otros ocho son inventados, pero puestos dentro de una zona real del plan regulador y comprobados contra geoide. Todos los lotes reales tienen el suelo y el agua o alcantarillado inventados (no hay fuente pública por sitio). El ancho de calle se estimó como el doble de la distancia del deslinde al eje de la calle en OSM.

| id | real o inventado | zona | superficie | qué historia cuenta |
|---|---|---|---|---|
| `el-quisco-01` | inventado | ZR1 | 20 × 32 = 640 m² | el caso «sí cabe» de referencia |
| `el-quisco-02` | inventado | ZR1 | 11 × 17 = 187 m² | con la norma general no cabe; con el 6.2.9 sí |
| `el-quisco-03` | inventado | ZR1 | 9 × 15 = 135 m² | bajo 150 m² el 6.2.9 solo deja 2 viviendas |
| `el-quisco-04` | inventado | ZM5 | 20 × 30 = 600 m² | zona donde la vivienda no está permitida (a propósito) |
| `lo-barnechea-01` | inventado, altitud real | PA1 (Farellones) | 32 × 30 = 960 m² | falla por 21 cm de altura; a 2.468 msnm la zona térmica es H |
| `lo-barnechea-02` | inventado, altitud real | ZHP-3.1 | 14 × 50 = 700 m² | lote angosto: falla por distanciamiento |
| `lo-barnechea-03` | inventado, altitud real | ZHP-4.1 | 16 × 22,5 = 360 m² | falla por constructibilidad |
| `lo-barnechea-04` | **real**, [OSM way 1002132157](https://www.openstreetmap.org/way/1002132157) | ZM-6a | 1.653,71 m², 5 lados | el plan es más exigente que la OGUC (8 m y 60°) |
| `puerto-varas-01` | **real**, [OSM way 962714264](https://www.openstreetmap.org/way/962714264) | ZH4 | 1.262,94 m², 7 lados, esquina | falla por altura (7,2 m); zona térmica G |
| `puerto-varas-02` | **real**, [OSM way 566722835](https://www.openstreetmap.org/way/566722835) | ZC | 766,29 m², esquina | el plan no fija antejardín; suelo E pide ficha de fundación |
| `nueva-imperial-01` | inventado | ZH3 | 25 × 40 = 1.000 m² | sin alcantarillado; la densidad bloquea 3 viviendas |
| `nueva-imperial-02` | **real**, [OSM way 1265679448](https://www.openstreetmap.org/way/1265679448) | ZH3 | 5.747,11 m², esquina, frente al norte | el edificio de 5 pisos falla por altura y densidad |

Notas:

- **Altitud:** las de Lo Barnechea son del modelo de terreno SRTM (OpenTopoData). Farellones queda sobre 2.000 m, así que la zona térmica es H, fuera de lo aprobado para la Baumax (A–D).
- **Lotes de esquina:** usan el campo nuevo `frentes_aristas`, una lista con cada lado que da a calle y su ancho. Para la densidad, la superficie bruta suma la franja hasta el eje de **cada** calle.
- **Vértices en el borde de la zona:** en `puerto-varas-02` y `nueva-imperial-02` hay tres vértices que caen justo en el borde de la zona (el 91 % y el 93 % del sitio está dentro). El validador lo muestra como aviso, no como error, porque son sitios reales.
- **Textos `historia`:** todos usan los datos vigentes (8,21 m; huella 7,58 × 9,17; 2,8 habitantes por vivienda sobre superficie bruta; suelos A–D aprobados).

## 3. Los casos

Son 34 casos. Cubren las 5 VIT y los 12 lotes. Cada caso trae el veredicto esperado, los chequeos con su valor y límite, la aritmética en `calculo` y una frase en `por_que_importa`. Cuando la casa debe ir en un lugar preciso del lote, el caso fija la posición (`emplazamiento`).

| veredicto esperado | norma general | art. 6.2.9 |
|---|---|---|
| cabe | 1 | 0 |
| cabe con complementos | 7 | 0 |
| cabe sujeto a confirmación | 0 | 10 |
| faltan datos | 4 | 0 |
| no cabe | 12 | 3 |

(Los 3 casos «ambos» se cuentan una vez por régimen.)

Qué cubren: altura, distanciamiento, densidad, constructibilidad, tamaño mínimo de lote, uso de suelo prohibido, lotes de menos de 150 m² y de 150 a 200 m², lotes irregulares y de esquina, frente al norte, suelo E, falta de alcantarillado, zonas térmicas F, G y H, Lo Barnechea sobre y bajo 2.000 m, un edificio que no califica para el 6.2.9 (20 viviendas) y VIT sin altura publicada.

## 4. Resultado contra el motor

**26 casos OK y 8 que difieren.** Los 8 son diferencias de lectura de la norma. Se dejaron a propósito, con la expectativa propia marcada como «LECTURA PROPIA» en el caso.

**A. Predios de más de 200 m² con el art. 6.2.9 (7 casos).** Los casos son `eq01-baumax3p-629`, `lb01-baumax3p-629`, `lb02-baumax3p-629`, `lb03-baumax3p-629`, `pv01-baumax3p-ambos`, `pv02-urbana-629` y `ni01-baumax3p-ambos`.

- El caso espera `unidades_por_superficie: cumple`, con límite 4. El motor da «por confirmar», sin límite.
- La tabla del artículo llega hasta 200 m². Pero el artículo habla de proyectos de «hasta cuatro» viviendas, así que con 3 viviendas (o 1) no se puede pasar de ningún tope.
- **Quién tiene razón:** creo que el caso. La auditoría (D7) también dice que lo probable es un tope de 4. El veredicto no cambia (sigue «sujeto a confirmación» por beneficiarios y financiamiento); cambia la lista de cosas por confirmar.

**B. Distanciamiento del plan cuando falta la altura (`lb02-pareada-general`).**

- El caso espera `distanciamientos: sin_dato`. El motor da «cumple» con los 3 m del plan (la casa queda a 3,0 m).
- La OGUC pide 3,0 m con vano si la casa mide hasta 7 m, y 4,0 m si mide más; manda la cifra mayor entre plan y OGUC. Sin altura no se sabe si bastan 3 m.
- **Quién tiene razón:** en rigor, el caso. Una casa de 2 pisos casi seguro mide menos de 7 m, pero el dato no está publicado. El veredicto no cambia (queda «faltan datos» por la altura y la rasante).

### Errores propios que el motor ayudó a encontrar (ya corregidos en los casos)

En la primera corrida hubo 17 diferencias. Nueve eran errores míos, no del motor:

- **Patio del art. 6.2.9:** yo restaba el antejardín. La letra B del artículo dice que el patio suma el antejardín y las áreas comunes; el motor tenía razón. Afectó 7 casos (por ejemplo, El Quisco 01: 640 − 69,51 = 570,49 m², no 530,49).
- **Densidad en lotes de esquina:** yo contaba solo la calle principal. La superficie bruta suma la franja hasta el eje de cada calle.
  - Puerto Varas 01: 1.262,94 + 27,865 × 5,5 + 31,758 × 5,6 + 23,935 × 10,5 = 1.845,35 m², y 8,4 / 0,184535 = 45,52 hab/ha (no 59,31).
  - Nueva Imperial 02 con el edificio: 56 / 0,8052 = 69,55 hab/ha (no 85,85). Sigue fallando contra 40, pero caben 11 departamentos y no 9.
  - Afectó 6 casos.
- **El Quisco 03 con la Baumax pegada al deslinde:** el muro ciego mide 9,17 m y el deslinde 15 m, o sea el 61,1 %. Eso pasa el 60 % que permite el 6.2.9, así que no vale como adosamiento. Entonces ese lado pide 1,4 m contra 0 m, y la rasante también rige ahí. El motor lo vio; yo no. El veredicto («no cabe») era el mismo.

## 5. Pruebas

- Todos los JSON se leen bien.
- `uv run pytest -q` en `cad/`: 335 pasan y 8 fallan. Las 8 fallas son exactamente las diferencias A y B de arriba, en `tests/test_casos_reales.py`. Para que pasen, alguien tiene que decidir: o el motor adopta estas lecturas, o los casos se agregan a la lista `XFAIL` del test con su motivo.
- `validar_lotes.py --geoide`: la zona de los 12 lotes coincide con la que geoide da para su centro.

## 6. Lo que no se encontró

- Cotas de E2E Pareada 86, Santa Magdalena, Limarí, Eterna, Huechuraba y Valle Verde.
- Altura de las tres casas (Tecnopanel, Tecnotruss y Promet).
- Superficie edificada total del edificio Baumax.
- Roles del SII o planos de loteo: se usaron sitios dibujados en OSM.
- Ancho real de las calles: estimado desde OSM.
- Datos de OSM para Farellones (el servidor no respondió); por eso `lo-barnechea-01` es inventado, aunque con altitud real.
- Suelo y alcantarillado por sitio: inventados en todos los lotes.
