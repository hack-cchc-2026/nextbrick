# Nota de diseño · VIT en el lote: cumplimiento y complementación en CAD

**Estado:** propuesta, 18-dic-2026. **Autor:** Vicente Alvear con su agente. **Depende de:** pasos 01–06 del flujo NextBrick (los construye Nico).

## 1. Qué es y por qué

NextBrick lee las cotizaciones antes de adjudicar (pasos 01–06 del plan «Cada cotización contra dos verdades»). Al llegar al paso 06, el agente ya conoce el proyecto, sus partidas con código NextBrick, los precios reales en UF por región y los criterios del mandante. Esta extensión usa ese contexto para responder tres preguntas sobre un **proyecto tipo** y un **lote**:

1. **¿Cabe?** ¿El proyecto cumple las normas urbanísticas del lote y las condiciones de su aprobación?
2. **¿Qué le falta aquí?** ¿Qué hay que agregarle en este lote? Fundación según el suelo, paquete térmico según la zona y conexión sanitaria según la factibilidad.
3. **¿A dónde más lo llevo?** ¿En qué otro lote o licitación cabe, y cuánto cuesta complementarlo allí?

Es una extensión del producto, no una alternativa a las cotizaciones. Junta dos propuestas que ya estaban sobre la mesa como módulos de un mismo copiloto técnico:

- el asistente de normativa;
- la idea 3, «Un detalle, tres salidas más verdes». Esa propuesta deja como «capa siguiente» el ajuste por zona térmica y el cruce con la normativa, y esta extensión se los da.

La cubicación desde el plano sigue siendo fase 2 y moonshot. Esta extensión no la promete.

**Ejemplo principal: Viviendas Industrializadas Tipo (VIT).** Una VIT es un proyecto que el Minvu aprueba una vez (Res. Ex. 59/2023, modificada por las Res. 596 y 190/2026) para construirlo en muchos lotes. Al emplazarla en un lote concreto, el Serviu revisa:

- que el diseño higrotérmico calce con la zona térmica,
- el levantamiento topográfico y el estudio de suelos,
- que la fundación tipo sea adecuada al terreno,
- los proyectos tipo de instalaciones sanitarias,
- y el plan regulador.

O sea, la pregunta «¿cabe en este lote?» es la pregunta de la VIT. Usamos la de Baumax: **Pequeño Condominio, 3 pisos**, unos 56 m² por piso, sistema de muros y losas de hormigón prefabricado.

## 2. Dónde entra en el flujo

| Paso | Qué hace | Quién |
|---|---|---|
| 01–06 | Llega la cotización → lee → código NextBrick → compara contra las dos verdades → ficha del proveedor → pondera con los criterios del mandante | Agente (Nico) |
| **07 · Emplaza** | Pone la VIT en el lote, en CAD. Verifica las normas del plan regulador y las condiciones de aprobación de la VIT. | Agente |
| **08 · Complementa** | Arma tres fichas para ese lote: fundación, paquete térmico y conexión sanitaria. Cada ficha trae alternativas, al estilo de la idea 3. | Agente |
| **09 · Compara** | Pone la misma VIT en varios lotes o licitaciones y les da un semáforo: cabe tal cual, cabe con X UF de complementos, o no cabe. Ordena con los pesos del paso 06. | Agente |
| **10 · Decide** | Una persona elige lote y alternativa. El agente lista lo que cambia aguas abajo: especialidades, presupuesto y obra. | Persona |

Igual que en el resto de NextBrick, el agente no decide: pone las opciones lado a lado y deja la firma donde estaba.

## 3. Qué necesita de los pasos 01–06 (por acordar con Nico)

Los pasos 01–06 no producen geometría ni lote; eso lo pone esta extensión. De ellos necesita tres cosas:

1. **Identidad:** la licitación (región y comuna), qué proyecto tipo es y cuántas unidades.
2. **Precio real por partida:** el precio unitario en UF del día para un código NextBrick en una región, con su fuente. Con eso se costean los complementos y las alternativas: cada alternativa dice qué partidas cambian y cuánto valen.
3. **Pesos del mandante:** los del paso 06, sobre los pilares CChC, para ordenar los lotes en el paso 09.

Propuesta de contrato (JSON), a ajustar con Nico:

```json
{
  "licitacion": { "id": "…", "nombre": "…", "region": "05", "comuna": "El Quisco" },
  "proyecto_tipo": { "codigo_vit": "…", "nombre": "Pequeño Condominio 3 pisos", "unidades": 3 },
  "precio_uf": { "codigo_nb": "NB-FUN-…", "region": "05", "fecha": "2026-12-18",
                 "uf_por_unidad": 0.0, "unidad": "m3", "fuente": "cotización / contrato …" },
  "pesos_mandante": { "productividad": 40, "cadena_de_valor": 30, "seguridad": 10,
                      "trabajadores": 10, "medio_ambiente": 10 }
}
```

Mientras no esté listo, trabajo con un archivo de ejemplo que respeta el mismo contrato, para construir en paralelo.

## 4. Dos puertas, un mismo motor

La herramienta tiene que servirle tanto a quien sabe CAD como a quien no lo ha usado nunca. Las dos puertas usan el mismo cálculo y los mismos números. La vista simple no es un cálculo simplificado: solo presenta el mismo resultado de otra forma.

**Para quien no sabe CAD** (mandante, jurado, gerencia):

- Elige la VIT en tarjetas con foto y el lote en un mapa, o lo pregunta en palabras: «¿Cabe esta vivienda en este lote?».
- La respuesta es un dibujo hecho por el agente: el lote, la franja donde no se construye, la vivienda puesta y en rojo lo que falla.
- Cada chequeo es una frase con su número y su fuente: «La vivienda mide 7,5 m; aquí se permiten 7 m».
- Los términos técnicos se explican al pasar el mouse.
- No necesita AutoCAD ni abrir ningún archivo.

**Para quien sabe CAD** (arquitectura, oficina técnica):

- El mismo resultado sale como DXF real, con capas y cotas, y se abre en AutoCAD.
- Puede mover la vivienda en su CAD y devolverla para volver a verificar.
- Puede traer su propio dibujo si respeta la convención de capas.
- Las herramientas están expuestas por MCP.

**Convención de capas (DXF)**

| Capa | Qué contiene |
|---|---|
| `NB-LOTE` | Polígono del lote |
| `NB-ANTEJARDIN` | Franja de antejardín |
| `NB-DISTANCIAMIENTO` | Distanciamientos a los deslindes |
| `NB-RASANTE` | Rasantes, en corte |
| `NB-HUELLA` | Huella de la VIT emplazada |
| `NB-FALLA` | Lo que no cumple, en rojo |
| `NB-COTA` | Cotas |
| `NB-NOTA` | Textos y citas |

## 5. El servidor CAD (MCP)

Usa Python con `ezdxf` para leer y escribir DXF y dibujar SVG, y `shapely` para la geometría. No necesita AutoCAD instalado; el fact-check explica por qué no partimos de un MCP de AutoCAD existente. Herramientas:

| Herramienta | Qué hace |
|---|---|
| `listar_vit` / `cargar_vit` | Proyectos tipo disponibles, con su geometría y sus condiciones de aprobación |
| `buscar_lote` | Desde un punto o un lote de ejemplo: zona del plan regulador, sus parámetros, zona térmica y zona sísmica |
| `emplazar` | Pone la huella de la VIT en el lote: posición, orientación y retiros |
| `verificar` | Devuelve la lista de chequeos: regla, valor del proyecto, límite, si cumple y la fuente citada |
| `complementar` | Devuelve las fichas de fundación, paquete térmico y conexión sanitaria, con alternativas |
| `comparar_lotes` | La misma VIT en N lotes: semáforo, costo de complementos y orden según los pesos del mandante |
| `exportar_dxf` / `dibujar_svg` | Salida para expertos (DXF por capas) y para la vista simple (SVG) |

## 6. Chequeos de la primera versión

**Plan regulador**, con los parámetros de geoide.minvu.cl, que vienen como datos en 4 comunas: Lo Barnechea, El Quisco, Puerto Varas y Nueva Imperial.

- **Antejardín (`ANTJ`):** la huella no entra en la franja.
- **Distanciamientos (`DIST`) y rasantes (`RAS`):** OGUC 2.6.3.
- **Ocupación de suelo (`COS`):** huella / superficie del lote ≤ máximo.
- **Constructibilidad (`CC`):** superficie edificada / superficie del lote ≤ máximo.
- **Altura máxima (`AMAXED`).**
- **Densidad (`DEN`) y subdivisión predial mínima (`SDPM`).**

**Aprobación de la VIT** (Res. Ex. 59/2023): zona térmica para la que fue aprobada, cobertura regional, número de pisos, y tipo de fundación frente al suelo del lote.

Cada chequeo cita su fuente: el artículo de la OGUC en LeyChile, la capa de geoide o la resolución. Geoide se rotula como «interpretación de los planos oficiales», que es como la publica el Minvu. Hay valores que se ven raros (Lo Barnechea, zona ZEP-8: «8 pisos» con altura de 14 m y ocupación de suelo 0), así que se revisa cada zona que se muestre en el escenario.

## 7. Fichas de complementación, al estilo de la idea 3

Para cada lote, tres fichas. Cada ficha trae:

- el detalle base de la VIT,
- lo que este lote le agrega,
- y 2 o 3 alternativas, marcando la más verde.

Cada alternativa dice qué gana (energía en uso o carbono incorporado), qué cuesta (partidas NextBrick que cambian × precio en UF del paso 04) y de dónde sale. **Sin fuente, no se muestra.**

| Ficha | Qué la gatilla en el lote | Ejemplos de alternativas |
|---|---|---|
| **Fundación** | Tipo de suelo y zona sísmica (NCh433) distintos de los aprobados | Fundación tipo verificada; mejoramiento de suelo; losa de fundación |
| **Paquete térmico** | La zona térmica del lote es más exigente que la aprobada | Aislación continua exterior (tipo EIFS); más espesor por dentro; ventanas con mejor transmitancia |
| **Conexión sanitaria** | Factibilidad del lote: distancia a la red, sin alcantarillado | Empalme a red; planta de tratamiento compacta; solución particular |

## 8. Qué es real y qué es ficticio

- **Real:**
  - parámetros del plan regulador (geoide, 4 comunas);
  - zona térmica y zona sísmica de cada comuna (tablas públicas, falta verificar la fuente exacta);
  - geometría de la VIT, tomada de la ficha Baumax: huella de aprox. 8,2 × 8,1 m, 3 pisos de 2,50 m, cubierta a +7,50 m (falta confirmar las medidas contra la ficha).
- **Ficticio y rotulado como tal:**
  - estudio de suelos y factibilidad sanitaria de cada lote;
  - certificado de informaciones previas.

  Igual que la idea 3: «las alternativas son ilustrativas, no un cálculo del proyecto».

## 9. Prioridades (entrega del repo: domingo 20-dic, 9:00)

1. Emplazar y verificar el plan regulador, con la vista simple (SVG) y el DXF por capas. Es el corazón visible.
2. Ficha de paquete térmico, que es la idea 3 hecha.
3. Fichas de fundación y conexión sanitaria.
4. Comparar lotes con los pesos del mandante.

**Fuera de alcance:** abrir DWG arbitrarios, cálculo estructural, leer cotizaciones en PDF y cubicar desde el plano.

## 10. Riesgos y temas abiertos

- **Alineación:** el plan del equipo deja la lectura de planos como moonshot. Esta extensión va como pieza aparte y no saca a nadie del núcleo de cotizaciones.
- **Handoff con Nico:** el contrato de la sección 3 está por acordar.
- **Zona térmica:** la ficha de Baumax dice «zonas A–D». Falta confirmar a qué zonificación corresponde antes de compararla con la del lote.
- **Datos de geoide:** son una interpretación y pueden quedar desactualizados cuando se modifican los planes reguladores (Minvu lo advierte).
- **Medidas de la VIT:** se dibujan desde la ficha en PDF (exportada de ArchiCAD), no desde un DWG. Hay que verificarlas.

## Fuentes

- Baumax, VIT: https://baumax.cl/viviendas-industrializadas-tipo/
- Ficha Pequeño Condominio: https://baumax.cl/wp-content/uploads/2025/01/Ficha-Pequeno-Condominio-1.pdf
- Ficha Minvu VIT (sistema Baumax): https://www.minvu.gob.cl/wp-content/uploads/2025/10/13-VI-Ficha-BAUMAX-2025.pdf
- Res. Ex. 59/2023, modificada por 596 y 190: https://www.minvu.gob.cl/wp-content/uploads/2026/03/Resolucion-EX-N-59_MOD-596_MOD-190.pdf
- Fact-check de fuentes (geoide, OGUC, ezdxf): `datawarehouse/notes/2026-12-18-fact-check-compliance-hack-sources.md`
- Plan del equipo: «Cada cotización contra dos verdades» (Gabriela, Slack, 18-dic)
- Idea 3: «Un detalle, tres salidas más verdes» (Unholster, 14-dic)
