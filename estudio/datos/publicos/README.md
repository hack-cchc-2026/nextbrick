# Precios públicos reales para la base histórica

Base de referencia con precios unitarios **reales y públicos** para las partidas de instalaciones sanitarias y eléctricas que compara Brickies. Todas las filas de `precios_publicos.csv` salen de un documento oficial descargable, con su URL y la página donde está el número. No hay filas sintéticas.

## Qué hay

- `precios_publicos.csv`: 107 filas, 12 códigos NB (9 sanitarios y 3 eléctricos). 103 vienen de tablas MINVU DS27 (8 regiones, 2024 y 2026) y 4 de un presupuesto tipo SUBDERE de 2019. Las eléctricas (26 filas) salen de las mismas tablas DS27.
- `fuentes/`: copia de los PDF de menos de 2 MB (los más grandes quedan solo como URL en el CSV).
- `licitaciones/lota-pmu-2026/`: 27 licitaciones reales de materiales de construcción de la Municipalidad de Lota (marzo–abril de 2026, datos abiertos de ChileCompra), con oferta por línea y por oferente. Sirven para probar a Uni, Compi, Billi y Archi con datos reales. Detalle y hallazgos en su `LEEME.md`.

Columnas: `codigo_nb, descripcion_fuente, unidad, precio_clp, precio_uf, fecha, region, fuente_texto, fuente_url, pagina_o_hoja, nota`.

- `precio_uf` es el valor que publica la fuente (las tablas MINVU vienen en UF), con 4 decimales.
- En las filas MINVU, `precio_clp` = `precio_uf` × la "UF de referencia" que trae la tabla. En las filas SUBDERE es al revés: el peso viene de la fuente y la UF es la calculada. Si la tabla no la trae, se usó la UF del día de la resolución según mindicador.cl (queda dicho en `nota`).
- Siempre se toma la **Zona 1** (0 % de incremento, columna P.UNITARIO). Las otras zonas son la misma cifra con un recargo por lejanía (por ejemplo, en Valparaíso las zonas 2 y 5 suben 12 % y la zona 6 sube 14 %).
- `pagina_o_hoja` es la página del PDF (contando desde 1), no el folio impreso.

## Fuente: Tablas de Precios Referenciales DS27 (MINVU/SERVIU)

Cada SERVIU regional publica cada año una "Tabla de Precios (o Valores) Referenciales" para el Programa de Mejoramiento de Viviendas y Barrios (DS 27 de 2016) y el Programa de Asentamientos Precarios. Sirve para evaluar los presupuestos que postulan a esos programas. Para 2026 todas responden al Ord. N°440 del 04-03-2026 de DITEC MINVU, así que comparten códigos de partida (por ejemplo `E 05 01 01 90003 Tubería PVC Sanitario 110 mm`). Eso hace que las regiones se puedan comparar fila por fila.

| Región | Año | Documento | Fecha | UF de referencia | URL |
|---|---|---|---|---|---|
| 05 Valparaíso | 2026 | Tabla anexa a Res. Ex. N°6620 | 02-07-2026 | $40.798,57 (en la tabla) | [tabla](https://www.minvu.gob.cl/wp-content/uploads/2026/07/TABLA-DE-PRECIOS-REFERENCIALES-DS27-REGION-DE-VALPARAISO-2026.pdf) · [resolución](https://www.minvu.gob.cl/wp-content/uploads/2026/07/Resolucion-05R-2026.pdf) |
| 07 Maule | 2026 | Res. Ex. N°3155 | 03-06-2026 | $39.841,72 (en la tabla) | [PDF](https://www.minvu.gob.cl/wp-content/uploads/2026/06/Resolucion-07R-2026.pdf) |
| 08 Biobío | 2026 | Res. Ex. N°1054 | 27-03-2026 | $39.700,94 (en la tabla) | [PDF](https://www.minvu.gob.cl/wp-content/uploads/2026/06/Resolucion-08R-2026.pdf) |
| 09 La Araucanía | 2026 | Res. Ex. N°6007, Anexo N°1 | 06-08-2026 | no indica, se usó $40.844,79 | [PDF](https://www.minvu.gob.cl/wp-content/uploads/2026/08/Resolucion-09R-2026.pdf) |
| 06 O'Higgins | 2026 | Res. Ex. N°3583 | 13-08-2026 | no indica, se usó $40.850,06 | [PDF](https://www.minvu.gob.cl/wp-content/uploads/2026/08/Resolucion-06R-2026.pdf) |
| 10 Los Lagos | 2026 | Res. Ex. N°3701 | 2026-07 (*) | $39.841,72 (en la tabla) | [PDF](https://www.minvu.gob.cl/wp-content/uploads/2026/07/Resolucion-10R-2026.pdf) |
| 03 Atacama | 2026 | Res. Ex. N°2953 | 04-09-2026 | no indica, se usó $40.879,04 | [PDF](https://www.minvu.gob.cl/wp-content/uploads/2026/09/Resolucion-03R-2026.pdf) |
| 04 Coquimbo | 2026 | Tabla (sin la resolución) | 2026-07 (**) | $39.841,72 (en la tabla) | [PDF](https://www.minvu.gob.cl/wp-content/uploads/2026/07/TABLA-DE-PRECIOS-REFERENCIALES-DS27-REGION-DE-COQUIMBO-2026.pdf) |
| 07 Maule | 2024 | Res. Ex. N°3990 | 15-07-2024 | no indica, se usó $37.598,36 | [PDF](https://www.minvu.gob.cl/wp-content/uploads/2024/07/Sanciona-Tabla-de-Precios-Referenciales-DS27-Maule-2024.pdf) |

(*) El texto del PDF no trae la fecha de firma; el archivo se creó el 10-07-2026. (**) Solo se publicó la tabla; la fecha es el mes en que se subió a minvu.gob.cl.

Revisadas y descartadas: Valparaíso 2024 (en [Res. Ex. N°5451](https://www.minvu.gob.cl/wp-content/uploads/2024/07/Sanciona-Tabla-de-Precios-Referenciales-DS27-Valparaiso-2024.pdf) la tabla no viene incluida y no se encontró publicada aparte) y O'Higgins 2025 ([PDF escaneado](https://www.minvu.gob.cl/wp-content/uploads/2025/08/Resolucion-Region-OHiggins-2025.pdf), sin texto extraíble). Existen tablas 2026 de Aysén y Arica que no se procesaron.

### Cómo citarla

> SERVIU Región de Valparaíso (2026). *Tabla de Precios Referenciales DS 27 Región de Valparaíso 2026*, aprobada por Res. Ex. N°6620 del 02-07-2026. MINVU. https://www.minvu.gob.cl/wp-content/uploads/2026/07/TABLA-DE-PRECIOS-REFERENCIALES-DS27-REGION-DE-VALPARAISO-2026.pdf, p. 7, partida E 05 01 01 90003.

### ¿Incluyen gastos generales y utilidades?

**No. Son costo directo.** La Res. Ex. N°6620 de Valparaíso dice, citando el Ord. N°440: "los valores referenciales de la tabla adjunta no contemplan gastos generales ni utilidades", y fija un tope de 25 % del costo directo para GG + utilidades juntos. Araucanía y Atacama lo dicen igual ("costos independientes al análisis de precio unitario", tope 25 %). Maule, Biobío y Los Lagos fijan el mismo tope del 25 %. Maule y Los Lagos citan también el art. 4 del DS 27 ("valores referenciales de costos de obras, incluidos gastos generales y utilidades"), pero eso habla del instrumento en general. Al comparar con una cotización de subcontrato que trae GG y utilidad incluidos, hay que subir estos valores entre 0 % y 25 %.

## Mapeo a códigos NB

| Código NB | Partida MINVU usada | Filas | Valparaíso 2026 (UF) | Rango 2026 en 8 regiones (UF, mín · mediana · máx) |
|---|---|---|---|---|
| NB-ALC-PVC-110 | E 05 01 01 90003 Tubería PVC Sanitario 110 mm (m) | 9 + 1 SUBDERE | 0,2929 ($11.950) | 0,2761 · 0,3412 · 0,4821 |
| NB-ALC-PVC-075 | E 05 01 02 90000 Tubería PVC Sanitario 75 mm (m) | 9 + 1 SUBDERE | 0,2001 ($8.164) | 0,1797 · 0,2042 · 0,2925 |
| NB-ALC-CAM-000 | E 05 04 00 90000 Cámara de inspección (u) | 9 + 1 SUBDERE | 3,6577 ($149.229) | 3,5769 · 4,6523 · 5,8447 |
| NB-APF-PPR-032 | E 01 01 04 90003 Tubería PPR PN16 32 mm (m) | 8 | 0,2557 ($10.432) | 0,2002 · 0,2575 · 0,4017 |
| NB-APF-PPR-020 | E 01 01 04 90001 Tubería PPR PN16 20 mm (m) | 8 | 0,2251 ($9.184) | 0,1767 · 0,2251 · 0,3587 |
| NB-ART-INS-000 | Reinstalación de artefactos sanitarios (u). **Es un proxy** | 7 | 0,4956 ($20.220) | 0,4533 · 0,5284 · 0,9252 |
| NB-EXC-ZAN-000 | B 05 02 05 90000 Excavación en zanja con máquina (m3) | 9 | 0,1431 ($5.838) | 0,0556 · 0,0882 · 0,1431 |
| NB-REL-ZAN-000 | B 05 04 00 90000 Relleno con material de obra (m3) | 9 + 1 SUBDERE (proxy) | 0,4986 ($20.342) | 0,4451 · 0,5523 · 0,7699 |
| NB-RES-RET-000 | B 05 03 02 90000 Retiro de escombros (m3) | 9 | 0,4842 ($19.755) | 0,3681 · 0,4395 · 1,0524 |
| NB-TAB-DIS-000 | E 16 05 01 90001 Tablero unidad de vivienda (u) | 8 | 3,1571 ($128.805) | 3,0930 · 3,5449 · 4,9816 (7 regiones) |
| NB-ILU-CEN-000 | E 16 04 01 90002 Centro de alumbrado (u) | 9 | 2,2700 ($92.613) | 0,9023 · 2,0530 · 2,7981 |
| NB-ENC-CEN-000 | E 16 04 01 90000 Centro de energía eléctrica, enchufe hembra embutido (u) | 9 | 2,3275 ($94.959) | 0,9598 · 2,1895 · 2,8570 |

O'Higgins 2026 no trae PPR, Araucanía y Coquimbo no traen la reinstalación de artefactos y Biobío no trae el tablero. Por eso esos códigos tienen menos filas. Las partidas eléctricas son costo directo igual que las sanitarias y no entran al cálculo del motor: son referencia.

### Códigos sin equivalente

- **NB-APC-PPR-020** (PPR agua caliente): las tablas tienen un solo ítem PPR PN16, en "Red interior agua fría". En agua caliente solo aparece cobre (1/2", 3/4", 1"). Si se quiere, la fila de PPR 20 sirve como proxy, pero no se duplicó.
- **NB-MED-CU-032** (cobre 32 mm): el cobre llega hasta 1" (unos 28 mm de diámetro exterior). No hay 1 1/4" ni 32 mm.
- **NB-RSE-ACE-100** (red seca acero 100 mm): no está. El DS 27 es para mejorar viviendas y no incluye redes de incendio.
- **Eléctricas sin fuente**: malla de puesta a tierra (la tabla solo trae barra Coperweld), luminaria LED 18 W (solo O'Higgins trae "Luminarias LED interiores en pasillos", sin potencia), conductores, conduit, alimentador y tablero general.
- Partidas que no se usaron a propósito: "Retiro de escombros o material sanitario de pozo negro" (E 17) es otra cosa, y "Relleno estabilizado" es un material distinto del relleno con material de obra.

## Limitaciones (decirlas en la demo)

1. **Son precios referenciales de vivienda social, no contratos privados.** Se usan para evaluar postulaciones DS 27, que son obras chicas de mejoramiento en viviendas existentes. Un subcontrato sanitario de edificación privada en altura tiene otra escala, otras especificaciones y otro margen.
2. **Costo directo sin GG ni utilidades** (ver arriba). Las cotizaciones de subcontratistas suelen traerlos incluidos.
3. **Un valor por región y año, no una serie de compras.** Para el agente sirven como "precio de referencia público". No reemplazan el historial propio de la empresa.
4. **Zona 1.** Para una comuna en particular (por ejemplo El Quisco) hay que aplicar el recargo de su zona. La tabla de Valparaíso trae los % por zona pero no la lista de comunas de cada zona.
5. **Extracción automática de PDF** con pdfplumber, revisada a mano contra el texto de cada partida. En el PDF de Maule 2026 la descripción viene partida en varias líneas. En Maule 2026 y Biobío el código de partida sale abreviado (por ejemplo "E 05 90003").
6. Para una misma partida hay diferencias grandes entre regiones (por ejemplo, retiro de escombros en Los Lagos: 1,05 UF/m3, contra 0,37 a 0,69 UF/m3 en el resto). Al comparar, usar la mediana nacional o la región del proyecto.

## Fuente secundaria: presupuesto tipo SUBDERE 2019

[Anexo 3.1 "Presupuesto Tipo Sede Social con sistema constructivo de albañilería armada"](https://subinterior-2018.interior.gob.cl/media/2019/02/ANEXO-3.1-PRESUPUESTO-SEDE-SOCIAL.pdf), Subsecretaría del Interior, 2019. Es un presupuesto oficial de referencia, no una oferta. Los precios están en pesos y son costo directo: el documento suma aparte GG 15 %, utilidades 10 % e IVA 19 %. Se usaron 4 partidas (página 2: PVC 110, PVC 75 y cámara de inspección 60x60; página 1: relleno estabilizado y compactación, como proxy). La conversión a UF usa la UF del 30-01-2019 ($27.547,11, mindicador.cl), que es la fecha de creación del PDF; el documento no trae fecha. Sirve como punto viejo de la serie: en 2019 el PVC 110 costaba 0,18 UF/m, contra 0,29 UF/m en Valparaíso 2026.

## Mercado Público (ChileCompra)

**Conclusión: las ofertas se pueden ver sin login, pero cada archivo pide un CAPTCHA. Sirven para bajarlas a mano, no para automatizar.**

- En la ficha pública de una licitación (`DetailsAcquisition.aspx?idlicitacion=...`), el "Cuadro de ofertas" (`StepsProcessAward/OpeningFrame.aspx` → "Resumen de Ofertas") se ve sin login. Muestra, por oferente, el monto total y botones para sus anexos administrativos, técnicos y económicos.
- El visor del anexo económico (`/BID/Modules/POPUPS/ViewBidAttachment.aspx`) lista los archivos. Para descargarlos pide "Ingrese el texto de la imagen" (`/BID/Captcha/Captcha.aspx`). Los adjuntos de las bases (`ViewAttachment.aspx`) piden lo mismo. No se intentó saltar el CAPTCHA.
- La API pública (`api.mercadopublico.cl/servicios/v1/publico/licitaciones.json`) exige ticket. El ticket es gratis, con registro por Clave Única. Entrega metadatos y montos, no adjuntos.
- Ejemplo concreto: **1116007-21-LE26**, "Servicio de mejoramiento sistema de alcantarillado" (DGAC, Punta Arenas), adjudicada. Publicada el 26-08-2026 y cerrada el 07-09-2026. Tuvo 2 ofertas: $14.200.000 (con anexo económico `FORMATO_PRESENTACIÓN_DE_OFERTA_ECONÓMICA_LICITACIÓN_ID_1116007.pdf`, 47 KB) y $12.605.000. Ficha: https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=1116007-21-LE26
- Otras licitaciones adjudicadas para revisar a mano: 1391-4-LP24 (Gendarmería Talca, mantención de alcantarillado y plantas de agua), 1057547-217-LE26 y 1057547-230-LE26 (Hospital Base Valdivia) y 1242140-6-LE26 (Hospital de Ovalle). El buscador público (https://www.mercadopublico.cl/BuscarLicitacion) devuelve 233 licitaciones adjudicadas para "alcantarillado".
- No se confirmó ninguna licitación con 3 a 5 itemizados valorizados. Para tener un cuadro comparativo real, alguien tiene que bajar a mano (resolviendo el CAPTCHA) los anexos económicos de una licitación LP de obra sanitaria con varios oferentes.
- Tampoco se revisaron, por falta de tiempo, los precios MOP/DOH de agua potable rural ni los informes de la CChC.
