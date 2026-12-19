# Complementos de la VIT en el lote: fuentes de cada alternativa

**Fecha:** 18-12-2026.
**Para:** el archivo `cad/data/complementos/alternativas.json`, que trae tres fichas: fundación, paquete térmico y conexión sanitaria.
**VIT:** Baumax «Pequeño Condominio» (Mini Condominio 3 pisos). Su aprobación es el ORD. N° 2105 de 06-12-2023: zonas térmicas A–D, suelo tipo D y zona sísmica 3.

### Reglas que seguimos

- Cada alternativa del JSON tiene una fuente que abrimos y leímos: texto de LeyChile, PDF o imagen de la página. Aquí va la frase o cifra exacta en que se apoya.
- Una alternativa sin fuente sólida no entra; esas van en la sección 4.
- `orden_de_magnitud` lleva una cifra solo cuando la fuente la da, y con su contexto. Si no, queda en `null`.
- Las partidas usan códigos NextBrick provisorios (`NB-SISTEMA-MATERIAL-DIMENSIÓN`) y unidades `m`, `m2`, `m3`, `un`, `kg`, `gl`. **No llevan precios.**
- Revisamos que las 55 direcciones citadas en el JSON carguen (18-12-2026).

### Resumen

| Ficha | Base | Alternativas | Más verde |
|---|---|---|---|
| Fundación | Fundación tipo verificada con el estudio de suelos | A. Mejorar o reemplazar el suelo · B. Losa de fundación · C. Pilotes · D. Hormigón con menos clínker | D, en carbono incorporado |
| Térmico | Envolvente aprobada para A–D | A. Aislación exterior (EIFS) · B. Más aislación por dentro · C. Ventanas con menor U | A, en energía en uso |
| Sanitario | Red interior del proyecto tipo | A. Extender la red pública · B. Fosa séptica con infiltración · C. Planta compacta · D. Reúso de aguas grises (complementaria) | D, en agua en uso (eje nuevo) |

## 1. Fundación

### Qué la gatilla y qué trae la VIT

**La aprobación de esta VIT.** Minvu-DITEC, ORD. N° 2105 de 06-12-2023, publicado en la ficha VIT N° 14 del Minvu, pp. 2–3. Dice: «Clasificación de Suelo y Zona Sísmica Suelo Tipo D - Zona Sísmica 3». https://www.minvu.gob.cl/wp-content/uploads/2025/10/14-Ficha-Baumax-departamento-pequeno-condominio-2025.pdf

- El oficio **no** informa el tipo de fundación, aunque la Res. 59 (5.4) lo pide «como mínimo». Por eso `fundacion_tipo_aprobacion` queda en `null`.
- Que la VIT se apruebe sin terreno lo dice el Minvu, «Cuadernillo Vivienda Industrializada» (dic. 2025), p. 32: «Se diseñan sin un terreno conocido, asumiendo un tipo de suelo, zona sísmica y térmica.» https://www.minvu.gob.cl/wp-content/uploads/2026/01/Cuadernillo-Vivienda-Industrializada-2025-.pdf

**La regla de la VIT.** Res. Ex. 59/2023, 5.3.2 «Proyecto de Estructuras» (departamentos): «Será evaluado con soluciones de fundación tipo en base a criterios claramente especificados por el proyectista, los que deberán verificarse con los antecedentes geotécnicos correspondientes al momento de definirse el emplazamiento definitivo de la vivienda.» https://www.minvu.gob.cl/wp-content/uploads/2026/03/Resolucion-EX-N-59_MOD-596_MOD-190.pdf

**Qué revisa el Serviu.** Res. 59, punto 3.2 (p. 25): «4. Estudio de Suelos respectivo. 5. Que el diseño de fundaciones tipo es adecuado al terreno y emplazamiento definitivo.»

**Las «obras adicionales».** OGUC art. 5.1.6, con el texto del D. 28 (D.O. 23-01-2026), para proyectos tipo: «se deberá incluir un informe de un ingeniero civil sobre la calidad del subsuelo del predio que permita asegurar la estabilidad del proyecto tipo, incluyendo, de ser necesario, el proyecto con las obras adicionales.» https://www.bcn.cl/leychile/navegar?idNorma=8201

**Clases de suelo.** DS 61/2011 MINVU, art. 6, tabla en imagen. Velocidad de ondas de corte en los 30 m superiores (Vs30):

- A «Roca, suelo cementado»: ≥ 900 m/s
- B «Roca blanda o fracturada, suelo muy denso o muy firme»: ≥ 500
- C «Suelo denso o firme»: ≥ 350
- D «Suelo medianamente denso, o firme»: ≥ 180
- E «Suelo de compacidad, o consistencia mediana»: < 180
- F «Suelos Especiales»

Fuentes: https://www.bcn.cl/leychile/navegar?idNorma=1034101 y la imagen de la tabla https://nuevo.leychile.cl/servicios/Navegar/imagen/JPG/22903.jpg

**Qué piden los suelos E y F.**

- F: «aquellos que presentan singularidades en su comportamiento mecánico y por tanto requieren estudios geotécnicos especiales. Como ejemplo se pueden citar: suelos licuables, suelos colapsables, suelos orgánicos, suelos sensitivos, turba, entre otros» (art. 6).
- E: «Para los suelos clasificados como Tipo E se requiere un estudio especial, en el cual se establezca el espectro de desplazamiento elástico» (art. 13.2).
- Ninguno de los dos prohíbe construir: exigen estudios.

**Orden de las clases de mejor a peor.** El factor de suelo S del art. 12.3 crece de A a E: 0,90 / 1,00 / 1,05 / 1,20 / 1,30, y F lleva «*». https://nuevo.leychile.cl/servicios/Navegar/imagen/JPG/22909.jpg

**Medición en terreno.**

- Art. 7: «A partir del tercer año de vigencia de este decreto la medición de Vs in-situ será obligatoria.»
- Art. 6: «Cuando la información sobre el suelo de fundación permita clasificarlo dentro de dos o más tipos de suelo, se debe optar por Clasificación Sísmica que resulte en el caso más desfavorable.»

**La zona sísmica no elige la fundación.** No encontramos una fuente pública que asocie el tipo de fundación a la zona sísmica. La zona cambia la demanda sísmica que calcula el ingeniero, no el tipo de fundación. Por eso `aplica_si` usa solo la clase de suelo, y la zona queda como gatillo de revisión estructural.

Esta VIT está aprobada para la zona 3, la más exigente, así que en la práctica la ficha se gatilla por suelos E o F o por problemas de soporte. Que un suelo mejor (A a C) quede cubierto por el cálculo para D es esperable, pero es una inferencia nuestra que debe confirmar el ingeniero.

**Cambio de norma sísmica en camino.** El D.Ex. 28 (V. y U.), D.O. 10-08-2026, oficializa la «NCh433:2026 Diseño sísmico de edificios», con vigencia «una vez cumplido el plazo de seis meses a partir de la fecha de dicha publicación». Por nuestro cálculo eso es cerca del 10-02-2027. https://www.diariooficial.interior.gob.cl/publicaciones/2026/08/10/44521/01/2850138.pdf

- El texto se ve gratis en el visor de normas del Minvu, con marca «PROHIBIDO LA REPRODUCCIÓN»: se puede citar y enlazar, no copiar tablas completas.
- NCh433:2026, 4.2.1.3 (p. 9): pide «como mínimo, de un sondaje geotécnico de 30 m de profundidad» y exceptúa estructuras «de no más de 2 niveles». Un edificio de 3 pisos no calza claramente en la excepción: confirmar con el ingeniero. https://normastecnicas-api.minvu.cl/uploads/images/nch433-dise-o-s-smico-de-edificios/page.14.png
- Hoy, el DS 61 (art. 5) pide evaluar los 30 m superiores solo «Para conjuntos de viviendas en terrenos de más de 8.000 metros cuadrados o estructuras de 5 o más pisos […] o edificios categoría de III y IV».

**Lo que agrega el lote.** El estudio de mecánica de suelos con clasificación DS 61 y el informe del ingeniero civil (OGUC 5.1.6). Van como partidas `NB-EST-EMS-000` y `NB-EST-ICAL-000`, en `gl`.

**Base.** NCh433:2026, 7.1.2 (p. 48): «Se debe comprobar que las fundaciones tengan un comportamiento satisfactorio tanto ante la acción de cargas estáticas como ante la acción de cargas sísmicas, verificando que la presión de contacto entre el suelo y la fundación sea tal que las deformaciones inducidas sean aceptables para la estructura.» https://normastecnicas-api.minvu.cl/uploads/images/nch433-dise-o-s-smico-de-edificios/page.53.png

### Alternativa A · Mejorar o reemplazar el suelo

**Fuente principal.** Itemizado Técnico de Construcción del DS 49, Res. Ex. 6.624 de 2016, con el texto que fijó la Res. Ex. 7.713 de 2017. Esa es la resolución que el ORD. N° 2105 declara aplicable a esta VIT. https://www.bcn.cl/leychile/navegar?idNorma=1095820

- 2.1.2 «Rellenos»: «En caso de que las fundaciones no puedan apoyarse directamente sobre suelo existente, los rellenos estarán compuestos por estabilizado uniforme, por suelo natural previamente evaluado por los ensayos de Densidad Máxima Compactada Seca, Proctor Modificado (DMCS) […] o bien a través de la Densidad Relativa (DR)…»
- Mismo punto: «El material de relleno se depositará en capas de espesor suelto no superior a 20 cm, compactando cada capa a una densidad mínima del 95% de la DMCS o bien un 80% de la DR, según corresponda.»

**Financiamiento.** DS 49/2011, art. 35 h), «Subsidio de Habilitación»: «podrá destinarse al pago de obras de mejoramiento estructural del suelo, rellenos estructurales compactados, muros de contención, […] pilotajes profundos u otro tipo de fundaciones especiales…». El monto «no podrá exceder las 150 Unidades de Fomento por cada familia». https://www.bcn.cl/leychile/navegar?idNorma=1039424

**Apoyo, con matiz.** Minvu/DITEC 2025, «Recomendaciones para evaluación, habilitación y edificación en suelos licuables», 9.6 (p. 197): «El método de reemplazo consiste simplemente en sustituir el suelo licuable por uno no licuable», «principalmente utilizado en estructuras más pequeñas como viviendas unifamiliares de uno o dos pisos.» Este edificio tiene 3 pisos. https://www.minvu.gob.cl/wp-content/uploads/2025/10/Manual-Estudio-de-Suelos-Licuables.pdf

**Límite.** NCh433:2026, 4.2.1.2 (p. 8): «La clasificación del sitio post mejoramiento se debe mantener como Tipo F y debe quedar documentado…». Mejorar el suelo ayuda al soporte, pero no cambia la clase sísmica. https://normastecnicas-api.minvu.cl/uploads/images/nch433-dise-o-s-smico-de-edificios/page.13.png

### Alternativa B · Losa de fundación

**Fuente principal.** NCh433:2026, comentario C7.2 (p. 48, informativo, no obligatorio), «Losa de fundación»: «losa que soporta y transfiere al suelo fuerzas provenientes de varios elementos estructurales. La rigidez relativa de la losa con respecto al suelo soportante es tal que se utiliza para eliminar o controlar los asentamientos diferenciales en suelos no homogéneos, o cuando existen grandes variaciones en las fuerzas provenientes de distintos elementos estructurales. También es utilizada para controlar los efectos de aguas freáticas cercanas al nivel basal.» https://normastecnicas-api.minvu.cl/uploads/images/nch433-dise-o-s-smico-de-edificios/page.53.png

**Apoyos.**

- Manual de suelos licuables del Minvu, 9.7.1 c) (p. 200): la losa «es útil en los estratos de suelos que presentan alta variabilidad vertical o los que contienen estratificaciones de suelos compresibles, con poca capacidad soportante y los susceptibles a sufrir licuación» y «permite aminorar los asentamientos diferenciales en condiciones de terreno variables».
- Memoria USM (S. Burgos, 2017), sobre fundaciones de viviendas Serviu en Aysén: incluye «relleno estructural y losa de fundación», y un informe de suelos de vivienda social donde «se recomienda losa de fundación.» https://repositorio.usm.cl/handle/123456789/7246

**Lo que no encontramos.** Guías públicas de losa de fundación específicas para viviendas industrializadas o prefabricadas.

### Alternativa C · Pilotes

**Fuente principal.** NCh433:2026, comentario C7.3 (p. 50): pilote es «un elemento de fundación profunda que transfiere las cargas de una estructura a capas de suelo más competentes o roca subyacente cuando el terreno superficial no presenta suficiente capacidad portante. Los pilotes comúnmente se utilizan para evitar asentamientos excesivos y proporcionar estabilidad en suelos blandos o compresibles.» La norma, en 7.3.2, agrega: «Los pilotes deben quedar adecuadamente conectados a cabezales.» https://normastecnicas-api.minvu.cl/uploads/images/nch433-dise-o-s-smico-de-edificios/page.55.png

**Costo.** Minvu/DITEC 2025, «Caracterización y análisis geotécnico de técnicas particulares de mejoramiento de suelos, estructuras de contención y fundaciones profundas», p. 153: «Útiles en suelos muy compresibles y débiles.» «La principal desventaja en el uso de pilotes son los costos asociados, los cuales serán mayores a los conocidos en fundaciones superficiales.» https://www.minvu.gob.cl/wp-content/uploads/2025/10/Caracterizacion-analisis-geotecnico-de-tecnicas-particulares-de-mejoramiento-de-suelos.pdf

**Financiamiento.** DS 49, art. 35 h), letra b: «Pilotajes profundos u otro tipo de fundaciones especiales: Cuando el proyecto justifique la ejecución de fundaciones especiales, según estudio de mecánica de suelos y proyecto de ingeniería estructural…».

**Caso real.** Serviu Los Ríos, estudio de mecánica de suelos de un edificio de 5 pisos en Valdivia (nov. 2024). Para «Suelo tipo E»: «se recomienda el uso de fundaciones profundas (pilotes, columnas de grava, pilote CFA u otro similar)». https://serviulosrios.minvu.cl/wp-content/uploads/2026/08/ESTUDIO-MECANICA-DE-SUELOS.pdf

### Alternativa D · Hormigón de fundación con menos clínker. Más verde, en carbono incorporado

**Fuente principal.** NCh148:2021, «Cemento – Terminología, clasificación y requisitos generales», 4.1.2 a 4.1.6 (p. 4). Visor Minvu, página vista. https://normastecnicas-api.minvu.cl/uploads/images/nch148-cemento-terminolog-a-clasificaci-n-y-requisitos-generales/page.9.png

| Clase de cemento | Adición máxima |
|---|---|
| Siderúrgico | escoria «no mayor al 75%» |
| Con agregado tipo A | «no mayor a 50%» |
| Puzolánico | puzolana «no mayor a 70%» |
| Con cenizas volantes | «no mayor a 70%» |
| Compuesto | «dos o tres adiciones» |

El cemento portland (4.1.1) solo «puede aceptar hasta un 5% de componentes minoritarios».

**La NCh148 de 1968 está derogada.** El D.Ex. 1.164 (MOP), D.O. 04-12-2025, oficializa la NCh148:2021 y deroga «NCh 148:1968». Los nombres y porcentajes antiguos (por ejemplo, «Portland puzolánico» con hasta 30 %) ya no se usan. https://www.diariooficial.interior.gob.cl/publicaciones/2025/12/04/44316/01/2734878.pdf

**Por qué es más verde.** Hoja de Ruta Net Zero Cemento y Concreto Chile 2050 (GCCA, FICEM, ICH, Cbb, Melón, Polpaico). https://blog.ficem.org/wp-content/uploads/2025/11/Hoja-de-Ruta-2050-Chile_Revision-Final_1.pdf

- p. 14: «La intensidad de emisiones del clínker nacional son 930 kgCO2 por cada tonelada de clínker…»
- p. 18: «la participación del clínker en el cemento proyecta una disminución de 8 puntos porcentuales, con respecto al 71% actual»
- p. 27, compromiso: «Reducir el Factor Clínker en el cemento a un 63% al año 2050»

**Orden de magnitud, con su contexto.** FICEM/ICH, Hoja de Ruta 2019, p. 106: «una reducción de 12% en el Factor Clínker equivale aproximadamente a un 10% de reducción de las emisiones totales de CO2 en la producción de cemento». Es una cifra para toda la industria del cemento, no para una obra. La misma página dice: «el Factor Clínker de Chile es de un 67% promedio, además existen registros con un factor mínimo de 47% y un máximo de un 76%». https://blog.ficem.org/wp-content/uploads/2025/11/Hoja-Ruta-Publicada-2019_.pdf

**Qué cuesta.** FICEM, «Reducción del Factor Clínker…» (abril 2026), p. 2: «el mayor uso de adiciones puede implicar ajustes en los procesos constructivos, dado que algunas adiciones modifican el desarrollo de resistencias a edades tempranas, con efectos en los tiempos de desencofrado y los procedimientos de curado.» https://ficem.org/wp-content/uploads/2026/05/FICEM-PP-Clinker_Adiciones-2026.pdf

**Usos que recomienda un fabricante.** Melón, ficha «Cemento Melón Especial» (2016, copia en Internet Archive; el sitio original da 404). https://web.archive.org/web/20190712214319/http://www.melon.cl:80/wp-content/uploads/2016/12/Melon-Especial-19012016.pdf

- «Hormigones masivos, por su bajo calor de hidratación.»
- «Elementos expuestos a la acción de sulfatos.»
- «no hay exigencias particulares de resistencia iniciales (a edad menor a 72 horas)»

**Lo que no afirmamos.** No decimos que «la resistencia temprana no importa en fundaciones». Ninguna fuente lo dice, y sería una inferencia nuestra.

## 2. Paquete térmico

### Qué la gatilla

El lote está en una zona térmica fuera de las aprobadas para la VIT. El oficio de aprobación dice: «Zona Térmica para la cual se desarrolló: A - B - C - D». Por lo tanto, la ficha se gatilla en las zonas E, F, G, H o I.

- **Res. Ex. 59/2023, texto refundido con las Res. 596 y 190.** Punto 3.2, «Revisión de antecedentes técnicos en Serviu», n.º 2 (p. 25 del PDF): «Que el diseño higrotérmico de la Vivienda industrializada Tipo, se encuentra acorde a las condiciones de zona térmica y climáticas de la zona donde será emplazada la vivienda.» https://www.minvu.gob.cl/wp-content/uploads/2026/03/Resolucion-EX-N-59_MOD-596_MOD-190.pdf
- **Minvu-DITEC, ORD. N° 2105 de 06-12-2023**, que aprueba la «VIT DS49_BAUMAX_MINICONDOMINIO 3 PISOS» (código 00 – DITEC – BAUMAX– 01 – 56.42). Está publicado en la ficha VIT N° 14 del Minvu, pp. 2–3. Dice: «Zona Térmica para la cual se desarrolló: A - B - C - D». https://www.minvu.gob.cl/wp-content/uploads/2025/10/14-Ficha-Baumax-departamento-pequeno-condominio-2025.pdf
- **Ficha Baumax**, con el mismo dato: «ZONAS TÉRMICAS EN DONDE SE PUEDE IMPLEMENTAR: A – B – C – D». https://baumax.cl/wp-content/uploads/2025/01/Ficha-Pequeno-Condominio-1.pdf

**Duda resuelta: «zonas A–D» es la zonificación nueva.** La nota de diseño (sección 10) dejaba abierto a qué zonificación se refiere «zonas A–D». Es la zonificación nueva de letras A a I (NCh1079:2019); la antigua iba de 1 a 7. Lo respaldan tres fuentes:

- **Minvu-DITEC, «Estándar higrotérmico para viviendas industrializadas Minvu»:** «Las viviendas industrializadas aprobadas por DITEC deberán cumplir, como mínimo, con el estándar higrotérmico indicado a continuación.» Sus tablas usan las zonas A a I y tienen los mismos valores que el art. 4.1.10 vigente. https://www.minvu.gob.cl/wp-content/uploads/2023/04/Estandar-higrotermico-Ditec.pdf
- **Res. 59, punto 5.2.7:** «Todos los proyectos de Vivienda Industrializada Tipo deberán cumplir las exigencias establecidas en el documento anexo "Estándar Hogrotérmico para Viviendas Industrializadas Minvu"». La errata «Hogrotérmico» está en el original.
- **Minvu-DITEC, presentación «Actualización RT – Implicancias»:**
  - lámina 7: «9 zonas: letras de la A a la I. Definición de zonas y planos en: “NCh1079:2019…”»
  - lámina 15: «en la RM, ZT “D” (ex ZT “3”)»

  https://www.minvu.gob.cl/wp-content/uploads/2025/11/Actualizacion-RT_DITEC.pdf

### Tabla de exigencias por zona (va en `exigencias_por_zona`)

**Norma.** OGUC art. 4.1.10, numeral 1 (uso residencial), en la redacción del DS 15 (V. y U.) de 2024, D.O. 27-05-2024. LeyChile: https://www.bcn.cl/leychile/navegar?idNorma=8201. Las tablas son imágenes en LeyChile. Las leí una por una y verifiqué que Rt = 1/U en todas las filas:

- Tabla 1 (U y Rt): https://nuevo.leychile.cl/servicios/Navegar/imagen/JPG/183466.jpg
- Tabla 2 (R100 del aislante): …/183467.jpg
- Tabla 3 (porcentaje de ventanas): …/183468.jpg y …/183469.jpg
- Tabla 6 (sobrecimiento): …/183476.jpg
- Tabla 7 (infiltración por provincia): …/183477.jpg
- Tabla 9 (permeabilidad de ventanas y puertas): …/183479.jpg

La tabla de ventanas coincide celda a celda con el texto de dos documentos Minvu: el estándar VIT y la lámina 19 de la presentación DITEC.

**Vigencia.** Minvu, «Qué debes saber sobre la actualización…»: «la nueva normativa que comenzó a regir el 28 de noviembre de 2025». https://www.minvu.gob.cl/wp-content/uploads/2025/11/COMUNICADO-R-TERMICA.pdf

| Zona | Techo U máx | Muro U máx | Piso vent. U máx | Puerta U máx | R100 aislante techo / muro / piso | R100 sobrecimiento | Permeabilidad ventanas (clase mín.) |
|---|---|---|---|---|---|---|---|
| A | 0,84 | 2,10 | 3,60 | sin exigencia | 119 / 48 / 28 | sin exigencia | sin exigencia |
| B | 0,47 | 0,80 | 0,70 | 1,70 | 213 / 125 / 143 | 45 | 1 |
| C | 0,47 | 0,80 | 0,87 | 1,70 | 213 / 125 / 115 | 45 | 1 |
| D | 0,38 | 0,80 | 0,60 | 1,70 | 263 / 125 / 167 | 45 | 2 |
| E | 0,33 | 0,60 | 0,60 | 1,70 | 303 / 167 / 167 | 45 | 2 |
| F | 0,28 | 0,45 | 0,50 | 1,70 | 357 / 222 / 200 | 91 | 2 |
| G | 0,28 | 0,40 | 0,39 | 1,70 | 357 / 250 / 256 | 91 | 3 |
| H | 0,25 | 0,30 | 0,32 | 1,70 | 400 / 333 / 313 | 91 | 3 |
| I | 0,25 | 0,35 | 0,32 | 1,70 | 400 / 286 / 313 | 91 | 3 |

U está en W/m²K. R100 es la resistencia térmica del aislante (m²K/W) × 100, según NCh 2251.

**Ventanas.** No hay un U máximo único. La Tabla 3 fija el porcentaje máximo de ventanas por orientación según el U de la ventana. Ejemplo para ventanas con U ≤ 5,8 orientadas al norte:

- zona D: 25 %
- zona E: 10 %
- zonas F a I: 0 %

La tabla completa (9 zonas × 4 orientaciones × 12 columnas de U) está en el JSON. Las ventanas en techumbre deben tener U ≤ 3,6 en las zonas B a I.

**Infiltración de aire (Tabla 7).** Va por provincia, no por zona: 4, 5 u 8 renovaciones por hora a 50 Pa, o sin exigencia. Las provincias de la imagen oficial están transcritas en el JSON.

**Zona de cada comuna.** Tabla oficial enlazada desde minvu.gob.cl/nueva-reglamentacion-termica: https://www.calificacionenergetica.cl/media/TABLA-ZT_REGIONES_PROVINCIAS-Y-COMUNAS.pdf. Para las cuatro comunas del escenario:

- El Quisco: C, no gatilla la ficha.
- Lo Barnechea: D bajo los 2.000 m s. n. m. y H desde los 2.000 m.
- Nueva Imperial: F.
- Puerto Varas: G.

### Base: qué trae la VIT

Como la VIT se puede construir en la zona D, la más exigente de las cuatro aprobadas, su versión para D cumple al menos:

- muro U ≤ 0,80
- techo U ≤ 0,38
- piso ventilado U ≤ 0,60
- puerta U ≤ 1,70
- sobrecimiento R100 ≥ 45
- permeabilidad de ventanas y puertas: clase 2

El estándar VIT, pp. 6–7, exige además:

- «no existe riesgo de condensación superficial e intersticial a menos de 76% de humedad relativa del ambiente interior»
- «sistemas mecánicos de extracción del aire con control de higrostato en baños y cocina»

**U del muro Baumax: no encontrado.** No está en el oficio ORD. N° 2105, en la ficha Baumax, en su página web (que solo dice «paneles de muros dobles») ni en las fichas Minvu. Debe salir de las especificaciones técnicas aprobadas por DITEC. El oficio solo lista las terminaciones: «Hormigón a la vista, Smart Panel pintado al exterior, placas de yeso cartón y fibrocemento». Por eso, antes de elegir la aislación exterior hay que revisar en las especificaciones técnicas qué fachadas llevan ese revestimiento.

Referencia: un muro de hormigón armado sin aislante tiene U = 4,32 (100 mm), 3,82 (150 mm) o 3,46 W/m²K (200 mm). Fuente: Listado Oficial Minvu, ed. 12, ficha 1.2.G.A1 (ICH), p. 33. https://www.minvu.gob.cl/wp-content/uploads/2024/06/LISTADO-OFICIAL-VIGENTE-LOSCAT-2024.pdf

En esa ficha la columna Rt repite los valores de U, un error evidente del documento, así que solo cito U.

### Alternativa A · Aislación continua por el exterior (EIFS o SATE). Más verde, en energía en uso

**Qué cambia.** Se pega una plancha de EPS por fuera del muro de hormigón, terminada con mortero delgado sobre malla. La plancha pasa por delante de los cantos de losa.

**Fuente principal.** Listado Oficial Minvu, ed. 12 (Res. Ex. 786 de 31-05-2024), ficha genérica 1.2.G.A5, «Muro de Hormigón Armado 100 a 150 mm con poliestireno expandido exterior» (ICH, cálculo NCh 853), p. 36. https://www.minvu.gob.cl/wp-content/uploads/2024/06/LISTADO-OFICIAL-VIGENTE-LOSCAT-2024.pdf

- Texto de la ficha: «La capa de terminación exterior corresponde a un mortero delgado sobre malla de fibra de vidrio.»
- Cifras de la ficha, con EPS de 15 kg/m³:

| EPS exterior | U resultante | Zona que cumple |
|---|---|---|
| 60 mm | 0,59 | E pide 0,60 |
| 90 mm | 0,41 | F pide 0,45 |
| 100 mm | 0,38 | G pide 0,40 |
| 110 mm | 0,34 | I pide 0,35 |
| 130 mm | 0,29 | H pide 0,30 |

- El Listado permite usar estos valores con muros más gruesos: «En caso de aumentar espesores de materiales manteniendo la configuración de la solución constructiva, se podrán utilizar los valores de Transmitancia y Resistencia térmica indicados en la ficha de la solución» (p. 2).

**Por qué es la más verde.** Manual de diseño pasivo y eficiencia energética en edificios públicos (Dirección de Arquitectura MOP e Instituto de la Construcción, 2012). https://arquitectura.mop.gob.cl/uploads/sites/6/2024/11/Manual-de-diseno-pasivo-y-eficiencia-energetica-en-edif-Publicos_Parte1.pdf

- p. 46 (PDF p. 57), figuras de una escuela en Curarrehue:
  - fig. 2.51–2.52: «aislación por el interior del muro […] Aumento de flujo de calor y vectores por interrupción de aislación»
  - fig. 2.53–2.54: «aislación por el exterior del muro […] Flujo de calor y vectores menor por aislación contínua y exterior»
- p. 40: los puentes térmicos pueden tener «un efecto significativo sobre la demanda de energía al aumentar las pérdidas de calor».

Es un respaldo cualitativo. No encontré una cifra pública chilena de ahorro de energía por aislar por fuera en vez de por dentro.

**Respaldo normativo.** OGUC 4.1.10:

- «Los aislantes térmicos … deberán cubrir en forma continua el máximo de la superficie…»
- Define el puente térmico como la «Parte de la envolvente térmica … en la que su resistencia térmica … se reduce por efecto de un elemento estructural…»

### Alternativa B · Más aislación por dentro

**Fuente principal.** Listado Oficial Minvu, ed. 12, ficha 1.2.G.A7, «Muro de Hormigón Armado de 100 mm de espesor, con aislante interior de poliestireno expandido» (ICH), p. 38. Mismo enlace que la alternativa A.

- Cifras de la ficha:

| EPS interior | U resultante | Zona que cumple |
|---|---|---|
| 60 mm | 0,58 | E |
| 80 mm | 0,45 | F |
| 95 mm | 0,39 | G |
| 110 mm | 0,34 | I |

  La ficha no llega al 0,30 que pide la zona H.
- Texto de la ficha: «El revestimiento interior corresponde a plancha de yeso cartón de 10mm o plancha de fibrocemento de 8mm o enlucido de yeso de 20mm de espesor. En caso de que el diseño lo requiera, se incluye barrera de vapor.»

**Qué cuesta (riesgo de condensación).** Minvu-DITEC, presentación «Riesgo de condensación», lámina 9. Muestra un muro de hormigón con EPS y yeso cartón por dentro, con el rótulo «Condensación intersticial en el encuentro entre el EPS y el muro de HA». https://www.minvu.gob.cl/wp-content/uploads/2025/11/Condensacion_DITEC.pdf

**Qué cuesta (puente térmico).** Manual MOP, p. 40, fig. 2.29: «Puente térmico constructivo. Encuentro losa/muro exterior. Aislación interior muro superior.»

### Alternativa C · Ventanas con menor transmitancia (DVH o termopanel)

**Fuente principal.** OGUC 4.1.10, Tabla 3, citada arriba. Ejemplo con ventanas de U entre 4,4 y 5,8:

- zona E: máximo 10 % al norte, 8 % al oriente y poniente, 5 % al sur
- zonas F a I: 0 %

**Cifra.** Manual MOP, p. 50 (PDF p. 61):

- «El valor U de un vidrio simple, incoloro, de color o reflectante, de 4 a 10mm de espesor, fluctúa entre 5,4 y 5,85 W/m2K, lo que térmicamente es muy malo.»
- «El valor U del DVH con cámara de aire de entre 6 y 18mm de espesor, varía entre 1,8 y 3,4 W/m2K».

Es el U del vidrio. El U de la ventana completa incluye el marco.

**Apoyo.** Presentación Minvu-DITEC, lámina 23: «incorporar tecnologías como TVH, gas argón, vidrios de baja emisividad, RPT en marcos y otras.»

### Advertencias de la ficha térmica

- **PDA.** OGUC 4.1.10, inciso 2: en zonas con Plan de Prevención o Descontaminación «deberá estarse, en materia de exigencias de acondicionamiento térmico, a lo dispuesto en dicho Plan». El ORD. N° 2105 dice que la VIT «cumple las exigencias de comportamiento higrotérmico establecidas en los Planes de Descontaminación Atmosférica – PDA […] vigentes a la fecha, correspondientes a la Zona Térmica D». Para un PDA de otra zona hay que revisarlo.
- **Vigencia del Listado Oficial.** Res. Ex. Minvu publicada en el D.O. el 28-04-2026, punto 2°: «Se extiende hasta el 31 de diciembre de 2026 la vigencia de todas las Soluciones Constructivas presentes en la Edición N° 13…». Hay una edición nueva en preparación. Los valores de las alternativas A y B salen de la ed. 12 (2024), que es la que está publicada en PDF. https://www.diariooficial.interior.gob.cl/publicaciones/2026/04/28/44436/01/2800829.pdf
- **Modificar una VIT aprobada.** ORD. N° 2105, punto 3: si cambia una norma aplicable, «el proyecto quedará obsoleto y para ser utilizado, se deberá ajustar a los nuevos requerimientos normativos y hacer un nuevo ingreso». https://www.minvu.gob.cl/wp-content/uploads/2025/10/14-Ficha-Baumax-departamento-pequeno-condominio-2025.pdf
  - La VIT se aprobó el 06-12-2023, antes de que rigiera la nueva reglamentación térmica (permisos ingresados desde el 28-11-2025).
  - Su estándar higrotérmico ya usaba las mismas tablas, pero no encontramos cómo trata DITEC ese cambio. Queda por confirmar.
  - Ojo: el archivo Minvu «13-VI-Ficha-BAUMAX-2025.pdf» es el ORD. N° 810 de otra VIT del sistema Baumax («Valle Verde», 5 pisos, suelo C, zona sísmica 2), no la del Pequeño Condominio.

## 3. Conexión sanitaria

### Qué la gatilla y qué trae la VIT

**Qué trae la VIT.** La aprobación cubre solo la red interior de los departamentos.

- **Res. Ex. 59, numerales 5.3.3 y 5.3.4 (departamentos):** «Se evaluará la red de distribución interior. Al momento de presentar el proyecto para su calificación, este se evaluará según lo establecido en el certificado de factibilidad emitido por la Empresa Sanitaria respectiva o deberá presentar un proyecto aprobado y autorizado por la Seremi de Salud respectiva, según corresponda.» https://www.minvu.gob.cl/wp-content/uploads/2026/03/Resolucion-EX-N-59_MOD-596_MOD-190.pdf
- **Minvu, «Cuadernillo Vivienda Industrializada» (dic. 2025), p. 32:** «Se diseñan sin un terreno conocido, asumiendo un tipo de suelo, zona sísmica y térmica.» «Proyectos de especialidad sanitaria, eléctrica y de gas son informativos.» https://www.minvu.gob.cl/wp-content/uploads/2026/01/Cuadernillo-Vivienda-Industrializada-2025-.pdf

**Qué revisa el Serviu.** Res. 59, punto 3.2:

- n.º 6: «Que los Proyectos Tipo de instalaciones sanitarias y eléctricas son coherentes con lo establecido en los Certificados de Factibilidad de Servicios…»
- n.º 7: «La existencia de un proyecto aprobado por la Seremi de Salud respectiva, en el caso de Soluciones Sanitarias Particulares…»

**No hay distancia legal en metros.** Ninguna norma dice «a más de X metros de la red se puede hacer solución particular». Los criterios son de otro tipo:

- **Si hay red frente al lote.** Hay obligación de conectarse si el inmueble está «con frente a una red pública» (DFL 382, art. 39). Se admite solución particular solo si «no existan redes públicas enfrente de la respectiva propiedad» (DS 1199/2004, art. 160, y RIDAA, art. 39).
- **Si el lote está en el territorio operacional de la empresa sanitaria.** Dentro de él, la empresa solo puede negar la factibilidad si el lote está fuera de ese territorio (RIDAA, art. 13).
- **La franja de 200 m.** Es la única cifra en metros. La agregó la Ley 21.814 (D.O. 21-04-2026) al art. 48 del DFL 382: la empresa debe certificar factibilidad a viviendas de interés público ubicadas «dentro de la franja de doscientos metros que rodea al territorio operacional respectivo». Se mide desde el borde del territorio operacional, no desde la tubería. Tiene un tope de 5 % de la demanda y excepciones para empresas pequeñas.

Por eso, en el JSON el dato `distancia_red_m` del lote solo se usa para estimar metros de extensión, no para decidir.

Todas las normas citadas en esta sección las verifiqué en el texto de LeyChile (servicio JSON):

- RIDAA: https://www.bcn.cl/leychile/navegar?idNorma=207101
- DFL 382: https://www.bcn.cl/leychile/navegar?idNorma=5545
- DS 1199: https://www.bcn.cl/leychile/navegar?idNorma=243794
- DS 236: https://www.bcn.cl/leychile/navegar?idNorma=171085
- Ley 21.075: https://www.bcn.cl/leychile/navegar?idNorma=1115066

### Lo que el lote agrega cuando hay red

**Arranque y unión domiciliaria.** DFL 382, art. 39: «Todo propietario de inmueble urbano edificado, con frente a una red pública de agua potable o de alcantarillado, deberá instalar a su costa el arranque de agua potable y la unión domiciliaria de alcantarillado…»

**Sin agua potable de red, en zona rural.** Ley 20.998, art. 46, inciso 3: «Todo inmueble ubicado dentro del área de servicio de un servicio sanitario rural, que cuente con factibilidad técnica positiva de conexión al sistema centralizado, declarada así por el operador del servicio, deberá conectarse a las redes de dicho servicio sanitario rural.» https://www.bcn.cl/leychile/navegar?idNorma=1100197

### Alternativa A · Extender la red pública hasta el lote

**Fuente principal.** DFL 70/1988, art. 16: «Se entenderá por aporte de financiamiento reembolsable para extensión, aquel que podrán exigir los prestadores de servicio de agua potable y de recolección de aguas servidas y que tiene como finalidad solventar la extensión de las redes desde las instalaciones existentes, hasta el punto de conexión del interesado.» https://www.bcn.cl/leychile/navegar?idNorma=4427

**Apoyos.**

- **RIDAA, art. 13:** «Si el prestador no pudiere otorgar el servicio de manera inmediata por no disponer de la infraestructura necesaria, en la factibilidad deberá identificar las obras que requiere y el mínimo plazo técnicamente necesario para su construcción…»
- **DFL 382, art. 33, inciso 2:** no se aplican las reglas de aportes reembolsables «cuando se trate de proyectos habitacionales de viviendas sociales de hasta 750 unidades de fomento, que se financien en todo o en parte con subsidios otorgados por el Ministerio de Vivienda y Urbanismo».
- **DFL 382, art. 48, inciso 3:** la franja de 200 m (Ley 21.814).
- **Res. 59, punto 3.3 a):** la exención de permiso de la VIT «no incluye la autorización, aprobación y recepción del loteo y sus obras de urbanización».

**Qué cuesta.** La obra de red fuera del lote. No hay cifra pública de costo por metro; los precios los pone el paso 04.

**Financiamiento de las soluciones especiales.** DS 49, art. 35 h): el subsidio de habilitación puede pagar «plantas elevadoras de aguas servidas u otra solución sanitaria especial, ya sea individual o colectiva», con tope de «150 Unidades de Fomento por cada familia». Esta VIT es del programa «DS49 - FONDO SOLIDARIO» (ORD. N° 2105). https://www.bcn.cl/leychile/navegar?idNorma=1039424

### Alternativa B · Fosa séptica con drenes o pozo absorbente

**Fuente principal.** DS 236/1926, Reglamento General de Alcantarillados Particulares (LeyChile, idNorma 171085; vigente, última versión de 2004).

- **Art. 3:** «Todo edificio público o particular, urbano o rural, que se construya en lo sucesivo y cuyas aguas servidas caseras no puedan, por cualquier causa, ser descargadas a alguna red cloacal pública, deberá dotarse de un alcantarillado particular…»
- **Art. 25:** la fosa «deberá tener una capacidad útil suficiente para que las aguas servidas permanezcan bajo la acción séptica durante un promedio de 24 horas […]. Un volumen adecuado deberá consultarse para contener el sedimento séptico acumulado a lo menos durante dos años.»
- **Art. 30:** permite «una sola fosa séptica para tres o más inmuebles independientes».
- **Art. 59:** «Toda cámara absorbente tendrá a lo menos 1.50 metros de profundidad útil y una superficie absorbente no inferior a un metro cuadrado por cada 500 litros de agua servida que esté destinada a recibir cada 24 horas.»
- **Art. 60:** ninguna cámara absorbente «podrá instalarse a menos de 20 metros de cualquier pozo, noria, manantial u otra fuente destinada o destinable al suministro de agua de bebida…»
- **Art. 9:** «Sólo se permitirá el empleo de cámaras absorbentes en otros lugares y circunstancias que las prescriptas en el artículo 6, cuando el terreno natural consista de ripio y arena sueltas…» El art. 6 trata los edificios pequeños aislados en zonas rurales. En la práctica, fuera de esos casos el pozo absorbente depende del suelo, y eso lo dice el estudio de suelos del lote.

**Límite clave en zona urbana.** RIDAA, art. 39, inciso 3: «sólo se aceptarán soluciones particulares de agua potable o alcantarillado correspondientes a soluciones individuales y sólo para sitios preexistentes […]. No se aceptarán soluciones particulares de alcantarillado ni de agua potable para dar solución a subdivisiones de terrenos dentro del área urbana.» La norma no dice si 3 departamentos en un mismo lote son una «solución individual»; lo resuelve la Seremi de Salud.

**Trámite.**

- **ChileAtiende 16614**, «Aprobación de proyectos de agua potable o aguas servidas domésticas particular». Pide un «Certificado de factibilidad negativo para servicios de agua potable o aguas servidas (según corresponda), emitido por la Dirección de Obras Hidráulicas (DOH) o la empresa sanitaria». Costo: «Hasta 35 personas: $56.200.» Es el arancel del trámite, no el de la obra. https://www.chileatiende.gob.cl/fichas/16614
- **ChileAtiende 16932**, la autorización de funcionamiento. https://www.chileatiende.gob.cl/fichas/16932

**Mantención.** DS 236, art. 72: «Toda planta de disposición o tratamiento de aguas servidas deberá ser abierta e inspeccionada en presencia de la autoridad sanitaria local, a lo menos una vez al año y una vez por mes durante los primeros seis meses de funcionamiento…»

**Ojo con el art. 8.** Habla de «entre 5 y 25 metros de longitud de cañería por persona servida». Rige solo para los casos rurales aislados del art. 6, así que no lo usé como regla de cálculo para este edificio.

### Alternativa C · Planta compacta de tratamiento

**Fuente principal.** DS 236/1926:

- **Art. 13:** «Las plantas de tratamiento de aguas servidas se clasificarán, con respecto a su capacidad, en dos categorías: 1.ª) Plantas destinadas a servir individualmente a más de 50 personas; 2.ª) Plantas destinadas a servir individualmente 50 o menos de 50 personas.»
- **Art. 13, inciso 2:** «Los propietarios de los inmuebles que acceden a las plantas de tratamiento serán responsables de su operación y mantenimiento.»
- **Art. 15:** «Las plantas de la segunda categoría podrán instalarse contiguas a los inmuebles servidos, pudiendo proveerse una planta colectiva para recibir las aguas de dos o más inmuebles…»
- **Art. 5:** para descargar a un cuerpo de agua, el efluente debe quedar «libre de materia orgánica putrescible» y su contaminación bacteriana «debe ser inferior a 1.000 coliformes fecales por 100 mililitros». Se logra con fosa y cámaras «o por cualquier sistema de tratamiento de aguas servidas en que su efluente cumpla con lo establecido anteriormente».

**Aprobación.** Código Sanitario, art. 71: el proyecto lo aprueba la autoridad sanitaria, y «Antes de poner en explotación las obras mencionadas, ellas deben ser autorizadas». https://www.bcn.cl/leychile/navegar?idNorma=5595

**Caso real.** Subdere, 04-09-2021, Río Hurtado: «planta de tratamiento compacta con una capacidad aproximada de 12 m3/día» para «64 personas de 16 viviendas sociales que sufrían el problema del colapso de los sistemas de alcantarillado del sector». La inversión fue de $214.629.419, pero es un piloto con tecnología específica y no sirve como precio de referencia. https://www.subdere.gov.cl/node/81500

**Normas de descarga DS 90 y DS 46.** Solo rigen para «fuentes emisoras» con una carga sobre el equivalente a 100 habitantes por día: «Las fuentes que emitan una carga contaminante media diaria o de valor característico igual o inferior al señalado, no se consideran fuentes emisoras para los efectos de esta norma». Con 3 departamentos, el edificio queda muy por debajo de ese umbral y probablemente fuera de esas normas. Esa conclusión es una lectura nuestra: en la ficha va como «confirmar con la Seremi».

- DS 90: https://www.bcn.cl/leychile/navegar?idNorma=182637
- DS 46: https://www.bcn.cl/leychile/navegar?idNorma=206883

### Alternativa D · Reutilización de aguas grises. Más verde, en agua en uso

**Fuente principal.** Ley 21.075 (2018). https://www.bcn.cl/leychile/navegar?idNorma=1115066

- **Art. 2 a):** «"Aguas grises": aguas servidas domésticas residuales provenientes de las tinas de baño, duchas, lavaderos, lavatorios y otros, excluyendo las aguas negras.»
- **Art. 2 c):** «"Aguas negras": aguas residuales que contienen excretas.»
- **Art. 8 N° 1:** «Urbanos. En esta categoría se incluyen el riego de jardines o descarga de aparatos sanitarios.»
- **Art. 7:** «El sistema de reutilización de aguas grises debe mantener operativa una conexión a un servicio público de recolección de aguas servidas o un sistema particular de aguas servidas…» Por eso es complementaria y no reemplaza a las otras.

**Reglamento.** DS 40/2022 MINSAL, publicado en el D.O. el 09-05-2024 y vigente desde el 06-11-2024. https://www.bcn.cl/leychile/navegar?idNorma=1203416

- **Art. 14:** «deberá ser totalmente independiente del sistema de agua potable del inmueble».
- **Art. 17:** «no deberán almacenarse por períodos de tiempo superiores a las 48 horas».
- **Art. 19:** «Las tuberías de aguas grises tratadas deberán ser de color morado».

**En vivienda es optativa.** OGUC, art. 4.1.17: «exceptuando aquellas destinadas a vivienda, en las cuales su implementación será optativa».

**Por qué la marcamos como más verde.** Minvu, Manual de la Certificación de Vivienda Sustentable (CVS) 2025, Tema 3.4. https://www.minvu.gob.cl/wp-content/uploads/2025/12/Manual-de-Certificacion-de-Vivienda-Sustentable-2025.pdf

- En el nivel obligatorio pide un estudio de factibilidad de un sistema de aguas grises.
- Los niveles voluntarios premian «La reutilización de, al menos, un 30% del agua gris tratada» y «al menos, un 50%».

**Contexto.** Minvu, Estándares de Construcción Sustentable para Viviendas, Tomo III Agua (2018): del agua de la vivienda «entre un 60 y un 65% se utiliza para otras funciones como baños y servicios…». https://csustentable.minvu.gob.cl/wp-content/uploads/2018/09/ESTANDARES-DE-CONSTRUCCION-SUSTENTABLE-PARA-VIVIENDAS-DE-CHILE-TOMO-III-AGUA.pdf

**Sin cifra oficial de ahorro.** No encontré una cifra oficial chilena del porcentaje de agua potable que ahorra el reúso de aguas grises en viviendas, así que `orden_de_magnitud` queda en `null`. El «30 % de ahorro» que circula aparece en tesis y prensa, y solo lo vi en resultados de búsqueda.

**Eje.** Usé `agua_en_uso`, que no está en la lista de ESQUEMAS.md. Hay que agregarlo allí o mapearlo a otro eje.

**Ojo con el Tomo III.** Dice que «la reutilización de aguas grises solo se permite en sistemas de irrigación sub superficial». Eso quedó superado por la Ley 21.075 y el DS 40, así que no se cita.

## 4. Alternativas y cifras que descartamos por falta de fuente sólida

### Fundación

- **Micropilotes como alternativa propia.** El manual del Minvu de 2025 describe la técnica, pero también advierte que «no sería una técnica óptima en la restauración sísmica convencional en áreas donde podría ocurrir licuación». No encontramos casos chilenos de vivienda de baja altura.
- **Un porcentaje de ahorro de CO2 por metro cúbico basado en una declaración ambiental de producto (DAP/EPD).** Lo único encontrado es una cifra que publica el propio fabricante: Polpaico declara «179 kg CO₂eq/m³» para un hormigón, contra una «línea base nacional 320 kg CO₂eq/m³». Pero:
  - no vimos el número de registro ni el documento de la DAP;
  - la baja viene de aditivos, no de un cemento con adiciones;
  - no hay una segunda DAP con la cual comparar.
- **Las clases de cemento de la NCh148 de 1968** («Portland puzolánico» hasta 30 %, etc.). Están derogadas desde la NCh148:2021.
- **Una regla que asocie tipo de fundación y zona sísmica.** No existe en las fuentes revisadas.
- **La tabla de comunas por zona sísmica que rige hoy** (NCh433 modificada en 2009). Es de pago en el INN y no es pública en el visor Minvu. La de 2026 está publicada, pero con prohibición de reproducción.
- **Documentos técnicos del ICH sobre desmolde y sulfatos.** Aparecen listados, pero no se pueden descargar, y el ICH anunció que pausa sus operaciones.
- **«La resistencia temprana no importa en fundaciones».** Ninguna fuente lo dice.

### Térmico

- **El manual de la CDT «Aislación Térmica Exterior».** Los enlaces de descarga dan 404.
- **Una tesis de la U. de Chile sobre aislación.** El repositorio bloquea la descarga automática.
- **Un porcentaje de ahorro de energía de la aislación exterior frente a la interior.** No hay una cifra pública chilena; el manual del MOP solo da respaldo cualitativo.

### Sanitario

- **Un porcentaje de ahorro de agua por reúso de aguas grises.** Solo aparece en tesis y prensa, sin fuente oficial.
- **Ahorro con artefactos eficientes como alternativa.** Tiene fuente: CVS 2025, Tema 3.1, pide reducir la demanda en al menos 15 % con inodoro de 6 L y ducha de 8 L/min. Pero queda fuera del alcance de la ficha sanitaria, así que solo se menciona.
- **Una distancia legal en metros entre el lote y la red.** No existe. Los criterios son «enfrente», «con frente» y «dentro del radio».
- **Valores de cálculo de la fosa:**
  - test de percolación oficial;
  - litros por persona para la fosa;
  - distancias a los deslindes.

  No están en el DS 236 ni en las fuentes oficiales revisadas.
- **Los «5 a 25 metros de cañería por persona» del DS 236, art. 8.** Rigen solo para los casos rurales aislados del art. 6; no sirven como regla de cálculo para este edificio.
- **El costo de la planta de Río Hurtado ($214.629.419) como referencia de precio.** Es un piloto con tecnología específica.
- **El estado de la revisión del DS 90 y los reglamentos de las leyes 21.770 y 21.814.** Solo los vimos en resultados de búsqueda; no confirmamos que se hayan dictado.
- **La frase del Tomo III de Estándares Minvu (2018)** «la reutilización de aguas grises solo se permite en sistemas de irrigación sub superficial». Quedó superada por la Ley 21.075 y el DS 40.

## 5. Lo que no pudimos verificar o queda por confirmar

1. **El valor U del muro Baumax.** No es público. Debe salir de las especificaciones técnicas aprobadas por DITEC.
2. **El tipo de fundación de la VIT.** El ORD. N° 2105 no lo trae, aunque la Res. 59 lo pide.
3. **Si un suelo mejor que D (A a C) queda cubierto** por el cálculo de la VIT para suelo D. Es lo esperable, pero lo debe confirmar el ingeniero calculista.
4. **Si el sondaje de 30 m de la NCh433:2026 aplica a este edificio de 3 pisos.** La norma rige cerca del 10-02-2027 (fecha calculada por nosotros).
5. **Cómo trata DITEC una VIT aprobada en 2023** frente a la nueva reglamentación térmica, y si modificar su envolvente exige un nuevo ingreso.
6. **La edición del Listado Oficial de Soluciones Constructivas.** Los valores U salen de la ed. 12 (2024); la ed. 13 está vigente hasta el 31-12-2026.
7. **Si un edificio de 3 departamentos en un solo lote urbano** cuenta como «solución individual» para el RIDAA, art. 39. Lo decide la Seremi de Salud.
8. **Que las normas de descarga DS 90 y DS 46 no se apliquen** por estar bajo 100 habitantes equivalentes. Es lectura nuestra; hay que confirmarlo con la Seremi.

## 6. Claves que el JSON agrega sobre ESQUEMAS.md (para actualizar el esquema)

**Por ficha:**

- `se_gatilla_si_regla`, `fuente_gatillo`
- `base.fuentes`
- `lo_que_agrega_el_lote` (con `items[].partidas_nb`)
- `nota_alternativas`, `alternativas_excluyentes`
- `advertencias`
- solo en térmico: `exigencias_por_zona`

**Base de fundación:**

- `suelo_tipo_aprobacion`, `zona_sismica_aprobacion`, `fundacion_tipo_aprobacion`, `nota_aprobacion`

**Base térmica:**

- `zona_referencia`, `u_muro_base_w_m2k`, `u_muro_base_nota`

**Por alternativa:**

- `mas_verde_eje`, `mas_verde_fuente`, `fuentes_adicionales`, `aplica_si_nota`, `no_aplica_nota`
- `gana.parametros_por_zona`, `gana.nota`
- `cuesta.especialidades`, `cuesta.nota_cantidades`
- `partidas_nb[].aplica_zonas`

**Claves de `aplica_si`:**

- `zona_termica_lote`
- `suelo_tipo_lote`
- `alcantarillado_red_lote`
- `agua_potable_red_lote`
- `pct_ventanas_vit_supera_maximo_zona`

La correspondencia con los campos del lote está en `convenciones.aplica_si_campos_lote`.

**Eje nuevo:** `gana.eje = "agua_en_uso"`, para aguas grises. No está en la lista actual de ESQUEMAS.md.
