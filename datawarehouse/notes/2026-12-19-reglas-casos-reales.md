# Reglas que decidieron los casos reales: textos de fuente primaria (19-12-2026)

Esta nota cita, con el texto literal de la fuente oficial, las reglas que decidieron los casos de `cad/data/casos/casos-documentados.json` que el motor no reproduce. Complementa `2026-12-19-predios-minvu-y-casos-documentados.md`.

Reglas de la nota:

- Ningún número ni afirmación legal viene de memoria: todo lo que va entre comillas «…» se copió del PDF oficial nombrado.
- Fecha de acceso de todas las fuentes: **19-12-2026**.
- «verificado» = se leyó el texto en la fuente primaria y se copió aquí. «no verificado» = no se pudo leer la fuente.
- No se nombra a ningún particular. El predio de Lo Barnechea (rol 3046-009) va sin polígono.

## Cómo se leyeron las fuentes

Los PDF se bajaron de minvu.gob.cl y se pasaron a texto con `pypdf` (los textos de abajo vienen de esa extracción; se corrigieron solo saltos de línea).

| Fuente | URL | Páginas del PDF | Tamaño · SHA-256 |
|---|---|---|---|
| OGUC (D.S. N° 47 de 1992), texto de MINVU «actualizada por D.S. N°68 – D.O. 02-10-2026» | https://www.minvu.gob.cl/wp-content/uploads/2019/05/OGUC-Octubre-2026-D.S.-N°68-D.O.-02-10-2026_JCB_RLP-22-10-26.pdf (enlazado desde https://www.minvu.gob.cl/elementos-tecnicos/decretos/d-s-n47-1992-ordenanza-general-de-urbanismo-y-construccione/) | 581 páginas | 3.568.143 bytes · `cfccd50dd36adb1adb53026a5343ab332c100834fa6f70ddd150233e6a589262` |
| LGUC (D.F.L. N° 458 de 1975), texto de MINVU «actualizada por Ley N°21.826 – D.O. 24-06-2026» | https://www.minvu.gob.cl/wp-content/uploads/2020/05/Ley-General-Junio-2026-Ley-21.826-D.O.-24-06-2026_jcb-avc-21.10.2026vf.pdf (enlazado desde https://www.minvu.gob.cl/elementos-tecnicos/leyes/d-f-l-n458-de-1976-ley-general-de-urbanismo-y-construcciones-4/) | 168 páginas | 1.137.359 bytes · `8943a40fd7eb68e59975aa88db900705f14abf9556213aae5fba4583bc73fb4d` |
| SEREMI Minvu RM, Res. Ex. 603 del 07-05-2026 (reclamación, Lo Barnechea) | https://www.minvu.gob.cl/wp-content/uploads/2025/05/Resolucion_Reclamacion_Lo-Barnechea_Mayo_2026_603.pdf | 9 páginas | 934.977 bytes · `f9641666c9956d5caaadef39a7beb427b537d09d7ef7a408d672cfa406383f15` |

El texto consolidado de MINVU no es el Diario Oficial: es la versión de trabajo que publica el Ministerio. No se usó bcn.cl/leychile porque su visor necesita JavaScript; queda como fuente de contraste (OGUC: https://www.bcn.cl/leychile/navegar?idNorma=8201).

---

## (a) OGUC art. 6.1.8: conjuntos de viviendas económicas de hasta 4 pisos

**Fuente:** OGUC de MINVU (tabla de arriba), páginas 493 y 494 del PDF (Título 6, «Reglamento especial de viviendas económicas», capítulo 1; la página 494 lleva en su encabezado «JULIO 2019»). Acceso 19-12-2026.

**Texto citado (literal):**

> «Artículo 6.1.8. A los conjuntos de viviendas económicas de hasta 4 pisos de altura sólo les serán aplicables las siguientes normas de los respectivos Instrumentos de Planificación Territorial:
>
> - Rasantes y distanciamiento, respecto de los predios vecinos al proyecto.
> - Antejardines, rasantes y sistemas de agrupamiento con respecto a la o las vías públicas, existentes o previstas en el Instrumento de Planificación Territorial.
> - Zonas de riesgo.
> - Uso de suelo.
> - Dotación de estacionamientos.
> - Densidades, las que podrán ser incrementadas en un 25%.
> - Vialidad.
>
> Para acceder al beneficio señalado en el inciso anterior, estos conjuntos deberán cumplir las siguientes condiciones:
>
> - No sobrepasar los cuatro pisos, con una altura máxima de edificación de 14 m.
> - No superar los 3 pisos y 10,5 m de altura en zonas en que el Instrumento de Planificación Territorial admite sólo viviendas con esta altura máxima o menos, salvo que se contemple un distanciamiento hacia los deslindes de los predios vecinos de al menos 10 m, en cuyo caso no les será aplicable esta restricción.
> - Cumplir con una superficie mínima de patio de 24 m2 por cada unidad de vivienda, salvo que se contemple una superficie equivalente de área verde para uso común.»

Qué es una «vivienda económica», del mismo Título (art. 6.1.2, página 491 del PDF):

> «Vivienda económica: la que se construye en conformidad a las disposiciones del D.F.L. Nº 2, de 1959; las construidas por las ex Corporaciones de la Vivienda, de Servicios Habitacionales y de Mejoramiento Urbano y por los Servicios de Vivienda y Urbanización y los edificios ya construidos que al ser rehabilitados o remodelados se transformen en viviendas, en todos los casos siempre que la superficie edificada no supere los 140 m2 y reúna los requisitos, características y condiciones que se fijan en el presente Título.»

**Qué limita y a quién (una línea):** no es un tope general de altura: es un **beneficio optativo** para conjuntos de viviendas económicas (DFL 2, hasta 140 m² edificados) que les permite ignorar las demás normas del plan regulador (por ejemplo, altura y constructibilidad del plan) a cambio de cumplir tres condiciones: máximo 4 pisos y 14 m; máximo 3 pisos y 10,5 m donde el plan solo admite esa altura o menos (salvo 10 m de distancia a los deslindes); y 24 m² de patio por vivienda o área verde común equivalente.

**Cómo se aplicó en el caso Lo Barnechea** (Res. Ex. 603, páginas 3 y 4 del PDF; se copian solo pasajes sin datos personales):

> «Con fecha 03.10.2025 ingresó a la DOM la solicitud de anteproyecto, correspondiente a un loteo DFL N°2 con construcción simultánea, acogido al art. 6.1.8 de la OGUC […]»

> «Observación N°2 Subterráneos: De acuerdo con lo graficado en los cortes presentados (laminas 3, 4 y 5), el anteproyecto excedería la altura máxima permitida de 4 pisos admitidos en el art. 6.1.8 de la OGUC, dado que sus niveles inferiores no corresponderían a subterráneos, contando con 5 pisos en la parte posterior de los edificios.»

> «Por otra parte, se superan los 14,00 m de altura desde el nivel natural de terreno (NNT), admitidos por el art. 6.1.8 de la OGUC […] En caso de trazarse en su cota correcta, se exceden los 14,00 m.»

> «No obstante, la verificación del cumplimiento de esta observación no pudo efectuarse cabalmente, al no contarse con las elevaciones de los edificios, requeridas de acuerdo con el art. 5.1.5 de la OGUC.»

La misma resolución recoge otros incumplimientos además del 6.1.8: estacionamientos de bicicletas, el art. 70 de la LGUC (en un loteo DFL 2 con construcción simultánea se cumple «exclusivamente mediante cesiones») y omisiones en la información del predio. O sea: el 6.1.8 fue **uno** de los motivos, no el único.

Lo que esto corrige de lo que teníamos: `casos-documentados.json` decía «límite de las viviendas DFL 2». Más preciso: es la **condición para acceder al beneficio** del 6.1.8, que el proyecto pidió («acogido al art. 6.1.8»). Un proyecto que no se acoge al 6.1.8 se rige por la altura del plan regulador, no por los 4 pisos y 14 m.

**Estado: verificado** (texto del artículo leído en el PDF de MINVU; aplicación al caso leída en la Res. Ex. 603).

---

## (b) OGUC art. 2.1.17: zonas no edificables y áreas de riesgo

**Fuente:** OGUC de MINVU (tabla de arriba), páginas 120 y 121 del PDF (Título 2, capítulo 1; encabezado de la página 121: «OCTUBRE 2026»). Acceso 19-12-2026.

**Texto citado (literal, incisos pertinentes):**

> «Artículo 2.1.17. En los planes reguladores podrán definirse áreas restringidas al desarrollo urbano, por constituir un peligro potencial para los asentamientos humanos.
>
> Dichas áreas, se denominarán "zonas no edificables" o bien, "áreas de riesgo", según sea el caso, como se indica a continuación: […]
>
> Por "áreas de riesgo", se entenderán aquellos territorios en los cuales, previo estudio fundado, se limite determinado tipo de construcciones por razones de seguridad contra desastres naturales u otros semejantes, que requieran para su utilización la incorporación de obras de ingeniería o de otra índole suficientes para subsanar o mitigar tales efectos.
>
> Para autorizar proyectos a emplazarse en áreas de riesgo, se requerirá que se acompañe a la respectiva solicitud de permiso de edificación un estudio fundado, elaborado por profesional especialista y aprobado por el organismo competente, que determine las acciones que deberán ejecutarse para su utilización, incluida la Evaluación de Impacto Ambiental correspondiente conforme a la Ley 19.300 sobre Bases Generales del Medio Ambiente, cuando corresponda. […]
>
> Las "áreas de riesgo" se determinarán en base a las siguientes características:
>
> 1. Zonas inundables o potencialmente inundables, debido entre otras causas a maremotos o tsunamis, a la proximidad de lagos, ríos, esteros, quebradas, cursos de agua no canalizados, napas freáticas o pantanos.»

**Qué limita y a quién (una línea):** cualquier proyecto (no solo vivienda) dentro de un área de riesgo que el plan regulador haya dibujado necesita, para obtener permiso, un estudio fundado de un especialista **aprobado por el organismo competente**; el tsunami está nombrado expresamente. No prohíbe construir: exige el estudio y lo que este ordene.

Además, el 6.1.8 de arriba nombra «Zonas de riesgo» entre las normas del plan que siguen aplicando a los conjuntos de viviendas económicas: el beneficio no las libera.

**Estado: verificado** para el texto del artículo. Para el caso El Quisco (tsunami), **no verificado: no se pudo leer la fuente**. La Res. Ex. 157 del 20-02-2026 está publicada en https://www.minvu.gob.cl/wp-content/uploads/2026/04/Res.-Ex.-2026.02.20.-157.pdf (enlazada desde https://www.minvu.gob.cl/elementos-tecnicos/publicaciones-seremi-minvu/publicaciones/), pero es un PDF escaneado sin capa de texto y no se le pasó OCR. Que la DOM rechazó por el 2.1.17 sigue siendo dato del equipo de datos.

---

## (c) LGUC art. 55: construcción fuera del límite urbano

**Fuente:** LGUC de MINVU (tabla de arriba), páginas 52 y 53 del PDF (Título II, capítulo III). Acceso 19-12-2026.

**Texto citado (literal):**

> «Artículo 55º.- Fuera de los límites urbanos establecidos en los Planes Reguladores no será permitido abrir calles, subdividir para formar poblaciones, ni levantar construcciones, salvo aquellas que fueren necesarias para la explotación agrícola del inmueble, o para las viviendas del propietario del mismo y sus trabajadores, o para la construcción de conjuntos habitacionales de viviendas sociales o de viviendas de hasta un valor de 1.000 unidades de fomento, que cuenten con los requisitos para obtener el subsidio del Estado.
>
> Corresponderá a la Secretaría Regional de la Vivienda y Urbanismo respectiva cautelar que las subdivisiones y construcciones en terrenos rurales, con fines ajenos a la agricultura, no originen nuevos núcleos urbanos al margen de la planificación urbana intercomunal.
>
> Con dicho objeto, cuando sea necesario subdividir y urbanizar terrenos rurales para complementar alguna actividad industrial con viviendas, dotar de equipamiento a algún sector rural, o habilitar un balneario o campamento turístico, o para la construcción de conjuntos habitacionales de viviendas sociales o de viviendas de hasta un valor de 1.000 unidades de fomento, que cuenten con los requisitos para obtener el subsidio del Estado, la autorización que otorgue la Secretaría Regional del Ministerio de Agricultura requerirá del informe previo favorable de la Secretaría Regional del Ministerio de la Vivienda y Urbanismo. Este informe señalará el grado de urbanización que deberá tener esa división predial, conforme a lo que establezca la Ordenanza General de Urbanismo y Construcciones.
>
> Igualmente, las construcciones industriales, de infraestructura, de equipamiento, turismo y poblaciones, fuera de los límites urbanos, requerirán, previamente a la aprobación correspondiente de la Dirección de Obras Municipales, del informe favorable de la Secretaría Regional del Ministerio de la Vivienda y Urbanismo y del Servicio Agrícola que correspondan. […]»

**Qué limita y a quién (una línea):** fuera del límite urbano no se puede subdividir ni construir, salvo excepciones; una de ellas son los conjuntos de viviendas sociales o de hasta 1.000 UF con requisitos de subsidio, que necesitan informe favorable de la SEREMI Minvu (y del SAG) antes de que la DOM apruebe. Es una regla de **procedimiento y excepción en área rural**, no una norma de altura.

**Regla que conecta el caso con el tiempo** (OGUC art. 1.1.3, página 41 del mismo PDF de la OGUC; texto literal):

> «Artículo 1.1.3. Las solicitudes de aprobaciones o permisos presentadas ante las Direcciones de Obras Municipales serán evaluadas y resueltas conforme a las normas vigentes en la fecha de su ingreso.»

**Caso Las Golondrinas (Puerto Varas):** que el proyecto ingresó por el art. 55 lo dice el equipo de datos citando el SEA; **no se leyó aquí** el informe favorable de la SEREMI ni el permiso. Si ingresó cuando el sitio era rural, se evaluó con el art. 55 y las normas de esa fecha (art. 1.1.3), no con la ZH4 del plan de 2025 que usa el motor.

**Estado: verificado** para el texto de los artículos 55 LGUC y 1.1.3 OGUC. **No verificado** que Las Golondrinas se haya aprobado por el art. 55 (fuente no leída aquí).

---

## Otro caso con resolución leída: El Quisco, zona ZAV

No era una de las tres reglas pedidas, pero su resolución estaba en el repo y se leyó para el campo `coincide`.

**Fuente:** SEREMI Minvu Valparaíso, Res. Ex. 3274 del 23-10-2025, https://www.minvu.gob.cl/wp-content/uploads/2025/05/Res.-Ex.-3274-de-23.10.2025.pdf (2 páginas). Acceso 19-12-2026. Considerando 1, literal, sin los datos personales:

> «[…] se deduce reclamación en contra del Rechazo emitido por la Dirección de Obras Municipales de El Quisco, respecto de la solicitud de permiso N° 2025/382 de fecha 19.06.2025, en atención a que la propiedad que se pretende regularizar, acogida a las disposiciones de la Ley de Catástrofe, se emplaza en un Área Verde (ZAV) establecida por el Plan Regulador Comuna de El Quisco, instrumento vigente a partir del mes de mayo del año 2025 […]»

La SEREMI declaró **inadmisible** la reclamación: no se pronunció sobre el fondo (el reclamante sostenía que debía regir el plan anterior porque la vivienda ya existía).

**Estado: verificado** que la DOM rechazó por estar en la ZAV del plan de 2025.

---

## Tabla: lo que pasó, lo que dice el motor y si coinciden

Viene de `cad/data/casos/casos-documentados.json` (campos `coincide` y `por_que`). «VIT 3p» = Pequeño Condominio 3 pisos de Baumax; «1 piso» = casa de 1 piso de Promet; norma general.

| Caso | Decisión real | Motor (lo que el archivo ya registraba) | Coincide |
|---|---|---|---|
| Lo Barnechea · Parque Terraza Andino | Rechazado 2026 (art. 6.1.8 y otros) | No se corrió; no tiene el chequeo 6.1.8 | no_comparable |
| El Quisco · ZAV | Rechazado 2025 (uso de suelo ZAV) | Zona ZAV, vivienda no permitida | **sí** |
| El Quisco · tsunami | Rechazado 2026 (art. 2.1.17, según equipo de datos) | Zona ZCH2, vivienda permitida; no carga áreas de riesgo | **no** |
| El Quisco r01 | Recepcionado | VIT 3p no cabe (altura); 1 piso faltan datos | no_comparable |
| El Quisco r02 | Recepcionado 1997 | VIT 3p no cabe (altura) | no_comparable |
| Lo Barnechea r01, r02, r03 | Recepcionados 2010, 2017, 2014 | VIT 3p faltan datos | no_comparable |
| Nueva Imperial r01 | Recepcionado 2001 | VIT 3p no cabe (distanciamientos); 1 piso cabe con complementos | no_comparable |
| Nueva Imperial r02 a r05 | Recepcionados 2001, 2006, 1980, 1979 | VIT 3p cabe con complementos | no_comparable |
| Puerto Varas r01, r02 | Recepcionados 2010, 2012 | VIT 3p cabe con complementos | no_comparable |
| Puerto Varas r03 · Las Golondrinas | Aprobado, en obra (art. 55, según equipo de datos) | VIT 3p no cabe (altura ZH4 de hoy) | no_comparable |
| Puerto Varas r04 | Terminado | VIT 3p no cabe (rasante) | no_comparable |

Resumen honesto: de 17 casos, **1 coincide** (ZAV), **1 no coincide** por una regla que el motor no carga (área de riesgo de tsunami) y **15 no son comparables** (no sabemos qué se construyó, o se decidió con otra regla o con un plan anterior).

---

## Propuesta (no código): chequeo «art. 6.1.8»

Base: el texto citado en (a), leído en la OGUC de MINVU. `cad/data/normativa/oguc.json` ya trae el mismo artículo desde LeyChile (misma versión, D.S. N°68, D.O. 02-10-2026); una sola diferencia de redacción: LeyChile, según ese archivo, dice «altura máxima o menor» y el PDF de MINVU dice «altura máxima o menos». No cambia el sentido.

**Cuándo se activa.** Solo si el proyecto declara que se acoge al art. 6.1.8, como un régimen más (igual que hoy `art_6_2_9`). Si no se acoge, rige la altura del plan regulador y este chequeo no corre: el 6.1.8 es un beneficio optativo, no un tope para toda vivienda.

**Datos que necesita.**

| Dato | De dónde | Para qué |
|---|---|---|
| Superficie edificada por vivienda | VIT (`sup_unidad_m2`) | Vivienda económica: «no supere los 140 m2» (art. 6.1.2) |
| Pisos y altura total | VIT (`pisos`, `altura_total_m`) | «No sobrepasar los cuatro pisos, con una altura máxima de edificación de 14 m» |
| Altura máxima de la zona (m y pisos) | Plan regulador de la zona | Saber si la zona «admite sólo viviendas con esta altura máxima o menos» (3 pisos y 10,5 m) |
| Distancia mínima del edificio a los deslindes vecinos | Emplazamiento en el lote | Excepción de los 10 m |
| Patio por vivienda, o área verde común | Emplazamiento (área libre del lote ÷ unidades) | «superficie mínima de patio de 24 m2 por cada unidad de vivienda» |
| Pendiente del terreno | Lote (hoy el motor lo trata plano) | La altura se mide desde el nivel natural del terreno; en Lo Barnechea se discutió si niveles bajo el terreno eran pisos |

**Estados y frases.**

- `cumple`: «Se puede acoger al art. 6.1.8: {p} pisos y {h} m (máximo 4 pisos y 14 m), {s} m² por vivienda (máximo 140 m²) y {patio} m² de patio por vivienda (mínimo 24 m²).»
- `no_cumple`: «No se puede acoger al art. 6.1.8: tiene {p} pisos y {h} m, y el artículo pide no sobrepasar 4 pisos ni 14 m.» (Variantes: «{s} m² por vivienda: pasa de 140 m², no es vivienda económica»; «la zona admite solo 3 pisos y 10,5 m y el edificio queda a {d} m del vecino, menos de 10 m».)
- `sin_dato`: «No podemos decir si se acoge al art. 6.1.8: falta {dato}.»
- `por_confirmar`: «Los números caben en el art. 6.1.8, pero {motivo}: lo confirma la DOM con los cortes del proyecto.» Motivos: el lote tiene pendiente (la altura se mide desde el nivel natural del terreno); el patio se cumple con área verde común y no con patios privados.

**Qué casos cambiarían.** Solo uno, y a medias:

- Lo Barnechea · Parque Terraza Andino: si alguien carga los pisos que leyó la DOM (5 en la parte posterior), el chequeo daría `no_cumple` en pisos, igual que la DOM. La altura de 14 m quedaría `por_confirmar`, porque depende del nivel natural del terreno y la propia DOM dijo que no pudo verificarla «cabalmente». Coincidiría en ese motivo, no en los otros (estacionamientos de bicicletas, art. 70 LGUC, datos del predio).
- El Quisco tsunami: no cambia. Necesita la capa de áreas de riesgo (art. 2.1.17), no este chequeo.
- Las Golondrinas: no cambia. Necesita evaluar con la norma vigente al ingreso (art. 1.1.3) y el art. 55, no el 6.1.8.
- Los 13 recepcionados o terminados: no cambian. Falta saber qué se construyó.

## Guion de 5 líneas para el presentador

1. «Pusimos el motor frente a 17 decisiones reales de direcciones de obras y SEREMI, con sus resoluciones públicas.»
2. «En un caso coincide con la misma regla: El Quisco rechazó una vivienda en zona de área verde, y el motor ve esa zona sin vivienda permitida.»
3. «En otro no coincide, y sabemos por qué: el rechazo fue por riesgo de tsunami y el motor todavía no carga las áreas de riesgo del plan.»
4. «Los otros 15 no se pueden comparar con honestidad: se aprobaron con las normas de su época o con otra regla, y no sabemos qué se construyó.»
5. «La regla que sigue es la del artículo 6.1.8, que pesó en un rechazo en Lo Barnechea: ya está citada de la fuente oficial y el chequeo está diseñado, no programado.»
