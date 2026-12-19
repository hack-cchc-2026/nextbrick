# Casos borde (FICTICIOS)

Casos extremos para encontrar cómo se rompe NextBrick antes de la demo. Todo es inventado: oferentes, RUT y correos (`.example`). Las partidas base son las 19 de terminaciones del kit (`../kit`), y la memoria (catálogo e histórico) es la del kit.

- Generar: `uv run python scripts/generar_bordes.py` (semilla fija).
- Correr todos contra el backend en memoria (sin modelo, sin límite de subidas): `uv run python scripts/probar_bordes.py` → escribe `informe.md`.
- Contra un backend levantado: `uv run python scripts/probar_bordes.py --api http://127.0.0.1:PUERTO --secreto <INGESTA_SECRETO>` (espera entre subidas por el límite de 3 por minuto).
- Test: `estudio/tests/test_casos_borde.py` corre los casos marcados «sí»; los que hoy fallan quedan como `xfail` con su razón.

Lo mínimo para TODO caso, además de lo de la tabla: nunca un 5xx; si se rechaza, `detail` es un texto (en español); ningún hallazgo con un código que no esté en el itemizado ni de un oferente que no cotizó; tiempo bajo `max_s` (10 s por defecto).

`casos.json` trae los pasos y lo esperado de cada caso (claves en `scripts/bordes/caso.py`). Los archivos de más de 512 KB se arman en la corrida.

## Contenido raro

| Caso | Qué trae | Qué debería pasar | Test |
|---|---|---|---|
| `oferta-limpia` | Oferta limpia de referencia | Se lee entera y no da hallazgos de partida (control de que la base está bien). | sí |
| `tres-versiones` | El mismo oferente sube 3 versiones | Cada subida es una versión nueva (1, 2, 3) y queda una sola cotización vigente. | sí |
| `rut-invalido` | RUT con dígito verificador malo (76.512.340-0) | O se rechaza con un mensaje en español, o se acepta marcando rut_valido=false. | sí |
| `oferente-sin-nombre` | Sin nombre de oferente | 400 con «Falta el nombre del oferente». | sí |
| `oferente-solo-emojis` | Oferente «🏗️🏗️» y RUT vacío | Se acepta o se rechaza con mensaje claro; nunca 500. | sí |
| `precio-negativo` | Un P.U. negativo | Se lee sin 500 y la partida con precio negativo sale marcada (hallazgo de precio fuera de rango): un precio negativo nunca es válido. | sí |
| `precio-cero` | Dos partidas con P.U. y total en cero | Una partida en $0 es una partida no cotizada: debería salir hallazgo (omisión o precio) en las dos, nunca pasar como si estuviera incluida gratis. | sí |
| `pu-por-cantidad-no-cuadra` | Tres líneas donde cantidad × P.U. ≠ total | Se lee y avisa que cantidad × P.U. no da el total escrito. | sí |
| `precio-10x` | Un P.U. 10× arriba y otro 10× abajo | Las dos partidas salen con hallazgo de precio fuera de rango. | sí |
| `partida-duplicada` | La misma partida escrita dos veces | Se lee sin 500 y la partida duplicada queda marcada (cantidad del doble o aviso); no se suma en silencio. | sí |
| `unidades-mezcladas` | Unidades escritas de varias formas (m², mt2, mt, metro lineal, u, c/u) | Son las mismas unidades del itemizado: ni código dudoso ni hallazgo de cantidad. | sí |
| `cantidades-decimales-absurdos` | Cantidades con 7 decimales y una casi cero | Los decimales de más no generan hallazgos; la cantidad 0,000001 sí da cantidad baja en su partida. | sí |
| `mayusculas-sin-tildes` | Descripciones EN MAYÚSCULAS SIN TILDES | Se reconocen igual: ningún código dudoso. | sí |
| `partidas-extra` | Tres partidas que no están en el itemizado | Las extras quedan como código dudoso (no se pegan a una partida del itemizado). | sí |
| `cotiza-1-de-19` | Cotiza solo 1 de las 19 partidas | Se lee y salen 18 omisiones. | sí |
| `oferta-usd` | Oferta en dólares (USD) | NextBrick no convierte dólares: debería avisar la moneda (hallazgo de moneda) o rechazar con un mensaje claro; nunca leer los dólares como pesos. | sí |
| `oferta-uf-otra-fecha` | Oferta en UF con la UF de otra fecha (mar-2025) | Se detecta UF y se pasa a pesos (hallazgo iva_o_moneda). El neto debería usar la UF del día de la oferta o avisar la diferencia; se registra cuál usó. | sí |
| `montos-con-texto` | Montos escritos «$ 1.234.567.-» y «1,2 MM» | Se leen los 19 montos; «1,2 MM» son 1.200.000 pesos. | sí |
| `validez-vencida` | Validez de la oferta con fecha pasada (30-06-2025) | Sale el hallazgo de validez corta (la oferta ya venció). | sí |
| `anticipo-100-contradictorio` | Anticipo 100 % y, más abajo, «sin anticipo» | Sale el hallazgo de anticipo alto; la contradicción no rompe la lectura. | sí |

## Archivos difíciles

| Caso | Qué trae | Qué debería pasar | Test |
|---|---|---|---|
| `pdf-escaneado` | PDF escaneado (solo imagen, sin texto) | Sin modelo no hay cómo leerlo: 422 que pide el Excel o un PDF con texto. | sí |
| `pdf-tabla-en-tres-paginas` | PDF de 3 páginas con la tabla partida | Se leen las 19 partidas aunque la tabla siga en otras páginas (la 3 sin encabezado). | sí |
| `excel-con-contrasena` | Excel protegido con contraseña | 400 que diga que el Excel tiene contraseña y hay que quitarla. | sí |
| `excel-combinadas-encabezado-fila-7` | Excel con celdas combinadas y encabezado de dos niveles en la fila 7 | Encuentra el encabezado en la fila 7 («Precio» combinado sobre Unitario y Total) y lee las 19 partidas. | sí |
| `excel-buena-en-tercera-hoja` | Excel de 3 hojas: la tabla está en la tercera | Ignora Portada y Resumen y lee la hoja Detalle. | sí |
| `excel-antiguo-xls` | Excel 97-2003 (.xls) | 400 en español que pida guardarlo como .xlsx. | sí |
| `csv-latin1` | CSV en latin-1 (Excel de Windows) | Se lee igual que en UTF-8: tildes bien, sin códigos dudosos. | sí |
| `csv-bom` | CSV UTF-8 con BOM | El BOM no rompe el encabezado. | sí |
| `csv-coma-decimal` | CSV con «;» y coma decimal (1.234,56) | Formato chileno: se lee entero. | sí |
| `csv-punto-decimal` | CSV con «,» y punto decimal (1234.56) | Formato de EE. UU.: «8970.00» son ocho mil novecientos setenta, no 897.000. | sí |
| `csv-filas-de-distinto-ancho` | CSV sin relleno: el membrete tiene 1 columna y la tabla 6 (como lo exportan otras herramientas) | Se detecta el «;» igual y se lee entero. | sí |
| `csv-solo-encabezado` | CSV con el encabezado y sin filas | 422: no hay tabla de precios. | sí |
| `archivo-vacio-xlsx` | Archivo .xlsx de 0 bytes | 400 «El archivo viene vacío». | sí |
| `archivo-vacio-csv` | Archivo .csv de 0 bytes | 400 «El archivo viene vacío». | sí |
| `pdf-renombrado-xlsx` | PDF renombrado a .xlsx | 400 que diga que el contenido no es Excel. | sí |
| `foto-jpg` | Foto JPG de una cotización | 400 «Formato no admitido (.jpg)». | sí |
| `zip` | ZIP con la cotización adentro | 400 «Formato no admitido (.zip)». | sí |
| `zip-renombrado-xlsx` | ZIP (con un xlsx adentro) renombrado a .xlsx | 400: es un zip pero no un Excel. | sí |

## Correo (webhook de ingesta)

| Caso | Qué trae | Qué debería pasar | Test |
|---|---|---|---|
| `correo-sin-adjuntos` | Correo sin adjuntos | Queda en la bandeja como sin_adjunto. | sí |
| `correo-adjunto-no-soportado` | Solo trae un .docx y una firma .png | sin_adjunto, con los dos adjuntos anotados como omitidos. | sí |
| `correo-codigo-inexistente` | Asunto con [NB:no-existe-999] | sin_licitacion, con un motivo que nombra el código. | sí |
| `correo-dos-codigos` | Asunto con dos códigos de licitación | Es ambiguo: debería quedar en la bandeja (sin_licitacion) para que una persona elija, no cargarse en la primera en silencio. | sí |
| `correo-asunto-emojis` | Asunto con emojis y tildes | Se rutea y procesa igual. | sí |
| `correo-remitente-mayusculas` | Remitente en MAYÚSCULAS y sin nombre | Calza con el invitado por su correo (sin importar mayúsculas). | sí |
| `correo-adjunto-nombre-raro` | Adjunto con nombre de 250 caracteres, emoji, barras y tildes | El nombre se sanea y el adjunto se carga. | sí |
| `correo-repetido` | El mismo correo (mismo Message-ID) llega dos veces | El segundo responde duplicado=true y no carga otra versión. | sí |
| `correo-base64-invalido` | Adjunto .xlsx con base64 roto | Queda como error con motivo; nunca 500 ni 503. | sí |
| `correo-cinco-adjuntos` | Una oferta partida en 5 adjuntos (uno por grupo de partidas) | Los 5 se cargan y la oferta queda con las 19 partidas (o al menos un aviso); no debería quedarse solo con el último archivo y marcar 15 omisiones. | sí |
| `correo-cloudmailin-codigo-en-direccion` | CloudMailin: código en la dirección (cotizaciones+<id>@) y `to` como lista | Se rutea por la dirección del sobre y se procesa. | sí |
| `correo-sobre-512kb` | Correo de ~600 KB (sobre el tope de CloudMailin gratis) | CloudMailin gratis lo rechaza antes de llegar (512 KB): este caso solo prueba que el backend, si le llega, lo procesa. Se arma en la corrida (no se versiona). | solo corredor |

## Licitación

| Caso | Qué trae | Qué debería pasar | Test |
|---|---|---|---|
| `itemizado-codigos-repetidos` | Itemizado con un código repetido | Se crea, pero el código repetido queda marcado como dudoso (o se rechaza con mensaje claro); nunca se pisa una partida con la otra en silencio. | sí |
| `itemizado-vacio` | Itemizado solo con encabezado | 422 en español: no trae partidas. | sí |
| `presupuesto-partidas-fuera` | Presupuesto con 2 partidas fuera del itemizado | Carga las 19 y lista las 2 ignoradas. | sí |
| `region-inexistente` | Región «17» | 400 «La región debe ser un código entre 01 y 16». | sí |
| `region-texto` | Región escrita «Región de Ñuble» | 400 con el mismo mensaje (o se acepta si se reconoce el nombre: 16). | sí |
| `nombre-licitacion-vacio` | Nombre de licitación de 1 carácter | 400 que pida entre 3 y 120 caracteres. | sí |

## Escala y topes

| Caso | Qué trae | Qué debería pasar | Test |
|---|---|---|---|
| `escala-200-partidas-15-oferentes` | Licitación de 200 partidas con 15 oferentes | Crea la licitación, carga las 15 ofertas (200 partidas cada una) y responde hallazgos, ranking, cuadro Excel e informe PDF en tiempos razonables. | solo corredor |
| `cotizacion-1000-filas` | Cotización de 1.000 filas (desglose por piso) | Lee las 1.000 filas en un tiempo razonable. Cada fila es una partida del itemizado con «· Piso NN» al final: debería reconocerse (sin 1.000 códigos dudosos) y, como las cantidades suman lo del itemizado, sin hallazgos de cantidad ni omisiones. | solo corredor |
| `tope-bajo-vercel` | CSV de 4,4 MB (bajo el tope de 4,5 MB de Vercel) | Se lee: 19 partidas (el resto son notas). | solo corredor |
| `tope-entre-vercel-y-backend` | CSV de 4,6 MB (sobre Vercel, bajo los 5 MB del backend) | En producción Vercel corta todo cuerpo sobre 4,5 MB con su propio 413 en inglés (FUNCTION_PAYLOAD_TOO_LARGE) antes de llegar al backend, que acepta hasta 5 MB: entre 4,5 y 5 MB el usuario ve el error de Vercel. Debería: el front avisar antes de subir y el backend alinear su tope bajo 4,5 MB. En memoria responde 200 (documenta la brecha). | solo corredor |
| `tope-sobre-backend` | CSV de 5 MB + 1 byte | 413 «El archivo pesa más de 5 MB». | sí |
