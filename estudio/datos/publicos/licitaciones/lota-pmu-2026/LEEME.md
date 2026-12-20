# Lota PMU 2026: 27 licitaciones reales de materiales de construcción

**Fuente:** datos abiertos de ChileCompra, archivo `lic-da/2026-3.zip` (https://transparenciachc.blob.core.windows.net/lic-da/2026-3.zip). Descargado y revisado el 19-12-2026.
**Mandante:** I. Municipalidad de Lota (Biobío). Hay una licitación por proyecto PMU-E (801 a 826) y una para stock de bodega. Todas cerraron entre el 18-03 y el 06-04-2026 y todas están adjudicadas.
**Ficha de cada licitación:** `https://www.mercadopublico.cl/fichaLicitacion.html?idLicitacion=<código>`.
**Criterios de evaluación:** comportamiento contractual anterior, plazo de entrega, oferta económica y calidad técnica.

**Archivo:** `lota-pmu-2026_27-licitaciones_ofertas-por-linea.csv` (UTF-8, 11.088 filas). Cada fila es una oferta de un oferente para una línea. Trae la cantidad pedida y la ofertada, el precio unitario, el total, la cantidad y el monto adjudicados, y si la oferta fue seleccionada.
- Se quitaron 32 filas que el CSV de origen trae corridas por saltos de línea dentro de los campos. Quedan al menos 2 filas corridas más, que parecen cantidades imposibles: «MALLA MEDESTUK…» de 3017-15-LE26 (27 pedidas → 55.000) y «CONCRETO ASFÁLTICO CA24» de 3017-29-R126 (1 pedido → 292.522). Se reconocen por los campos desplazados (el estado «Acep27;Peso Chileno», o el nombre de la licitación pegado a la razón social y el precio repetido en la columna de cantidad): no son errores de los oferentes y no se deben usar. Las ofertas válidas de esas mismas líneas sí son reales (por ejemplo, el asfalto a $292.522 el m³ que ofertó Mosil).
- Hay 3 personas naturales; su nombre y RUT se reemplazaron por «[persona natural omitida]».
- Hay 2 empresas individuales (E.I.R.L. o con nombre de persona); su RUT se reemplazó por «XX.XXX.XXX-X» y su nombre y razón social por «Empresa individual N».

## Qué encuentra cada agente

**Uni (ordenar):** el mismo producto aparece con nombres distintos según la licitación. Por ejemplo, «CEMENTO GRADO CORRIENTE SACO DE 25KG» (11 licitaciones) y «CEMENTO POLPAICO SACO 25 KILOS» (9 licitaciones). Para comparar precios entre obras, Uni tiene que reconocer que son la misma partida.

**Compi (cantidades y condiciones):**
- En 3017-31-LE26, Comercializadora Nuevo Día ofertó **118 líneas a $1**, y las 118 quedaron como «Aceptada». No se adjudicó ninguna, pero ese precio no es real: Compi debería marcarlo como una oferta incompleta o un precio global repartido.

**Billi (precios):** la misma línea se repite en 11 a 25 licitaciones del mismo mandante en menos de 3 semanas.

| Línea | Licitaciones | Ofertas | Mín. | Mediana | Máx. | Adjudicado |
|---|---|---|---|---|---|---|
| Chuzo 1 1/4" × 1,75 m acero | 19 | 113 | $10.000 | $23.700 | $40.000 | **de $21.000 a $35.372** |
| Pala punta de huevo acero | 14 | 89 | $4.300 | $4.990 | $22.000 | de $4.300 a $5.679 |
| Pino bruto 2"×3" × 3,20 m | 16 | 101 | $2.226 | $2.400 | $3.500 | de $2.330 a $2.800 |
| Cemento corriente saco 25 kg | 11 | — | $3.500 | $3.789 | $5.490 | — |

El mismo chuzo se adjudicó en una obra un 68 % más caro que en otra, con 3 semanas de diferencia y el mismo mandante. Ese es justo el caso que tiene que detectar Billi.

**Archi (proveedores):** los oferentes se repiten en casi todas las licitaciones.
- **Transportes Logísticos Concepción Ltda.** ofertó en 25 licitaciones, ganó 13 y suma $63,1 MM adjudicados. Su razón social es de transporte y vende materiales.
- En **3 de sus adjudicaciones, Lota readjudicó a otro proveedor**. Mercado Público publica la readjudicación como una licitación aparte, con sufijo R1:

| Proyecto | Adjudicada primero | Readjudicada | Diferencia |
|---|---|---|---|
| PMU-E 815 (3017-29) | Transportes Log. Concepción, $4.889.340 | Mosil Ltda., $5.764.431 | +$875.091 (+18 %) |
| PMU-E 817 (3017-30) | Transportes Log. Concepción, $6.134.164 | Com. Nuevo Día, $7.294.712 | +$1.160.548 (+19 %) |
| PMU-E 811 (3017-18) | Transportes Log. Concepción, $5.686.710 | Com. Nuevo Día, $5.997.640 | +$310.930 (+5 %) |

- OSAN ofertó en 24 licitaciones y Multifer en 23, sin ganar ninguna.
- «Distribuidora Artículos Médicos Pérez SpA» ofertó materiales de construcción en 19 licitaciones.

Con esto Archi puede decir: «este proveedor ganó 13 veces, pero en 3 hubo que readjudicar y salió $2,3 MM más caro».

**Dell (decisión):** el criterio «comportamiento contractual anterior» es real en estas bases. Las 3 readjudicaciones muestran lo que cuesta adjudicar solo por precio.

## Antes de usarlo

- Son **compras de materiales de un municipio**, no cotizaciones de subcontratistas a una constructora. Sirven para Uni, Compi, Billi y Archi porque traen **precio por línea y por oferente**. Pero no traen los nombres que cada oferente le pone a sus partidas, ni partidas cotizadas «en global».
- Para probar a Uni con documentos de oferentes de verdad (PDF o Excel), sigue haciendo falta bajar a mano los anexos económicos de una licitación de obra, por ejemplo 3693-61-LQ24 (alcantarillado de El Quisco). La página de anexos de Mercado Público pide reCAPTCHA.
- **No se verificó el motivo de las readjudicaciones.** Puede ser que el proveedor no aceptó la orden de compra, que no entregó la garantía u otra causa. Está en el acta de cada R1 de la ficha.
